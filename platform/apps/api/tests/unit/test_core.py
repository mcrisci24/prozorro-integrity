"""Offline unit tests: security, the read-only guard, bound-parameter expansion, privacy, JSON encoding, report copy."""
from __future__ import annotations

import math

import numpy as np
import pytest

from app.core.jsonx import clean
from app.core.privacy import Viewer, person, pseudonym
from app.core.security import hash_api_key, hash_password, make_token, new_api_key, read_token, verify_password
from app.services.report import check_text, to_html
from app.warehouse.snowflake import Warehouse, WarehouseQueryError, in_list


def test_password_hash_roundtrip_and_salt():
    h1, h2 = hash_password("correct horse battery"), hash_password("correct horse battery")
    assert h1 != h2 and h1.startswith("scrypt$")
    assert verify_password("correct horse battery", h1)
    assert not verify_password("wrong", h1)
    assert not verify_password("x", "garbage")


def test_jwt_roundtrip_and_tamper():
    tok = make_token(7, 3)
    c = read_token(tok)
    assert c["sub"] == "7" and c["org"] == 3
    assert read_token(tok[:-2] + ("AA" if tok[-2:] != "AA" else "BB")) is None


def test_api_key_shape_and_hash():
    full, prefix, h = new_api_key()
    assert full.startswith(f"pip_{prefix}_") and len(h) == 64 and hash_api_key(full) == h


@pytest.mark.parametrize("sql", [
    "INSERT INTO t VALUES (1)", "CREATE OR REPLACE TABLE x AS SELECT 1", "DELETE FROM t", "SELECT 1; DROP TABLE t",
    "GRANT SELECT ON t TO ROLE r", "  update t set a = 1", "CALL p()", "WITH x AS (SELECT 1) DELETE FROM t ",
])
def test_read_only_guard_rejects_writes(sql):
    with pytest.raises(WarehouseQueryError):
        Warehouse().query(sql)


def test_in_list_binds_every_value():
    p: dict = {}
    s = in_list("c", ["1", "2", "2", "3"], p)
    assert s == "%(c0)s, %(c1)s, %(c2)s" and p == {"c0": "1", "c1": "2", "c2": "3"}
    p2: dict = {}
    assert in_list("e", [], p2) == "%(e_empty)s" and p2["e_empty"] == "\u0000"


def test_pseudonyms_are_stable_and_gated():
    assert pseudonym("Іваненко Іван") == pseudonym("  ІВАНЕНКО ІВАН ")
    assert person("Іваненко Іван", Viewer(personal_data=True)) == "Іваненко Іван"
    assert person("Іваненко Іван", Viewer(personal_data=False)).startswith("Person ")


def test_json_cleaning():
    out = clean({"a": np.int64(3), "b": np.float64("nan"), "c": [np.bool_(True), math.inf], "d": np.array([1, 2])})
    assert out == {"a": 3, "b": None, "c": [True, None], "d": [1, 2]}


@pytest.mark.parametrize("check,lang,expected", [
    ({"key": "cheapest_lost", "state": "raised", "n": 1, "of": 2, "amount": 1234.4}, "en", "1 of 2 lots; +1,234 ₴"),
    ({"key": "cheapest_lost", "state": "none"}, "uk", "немає лотів з цінами всіх учасників"),
    ({"key": "linked_bidders", "state": "clear", "n": 0}, "en", "no shared owner or contact"),
    ({"key": "review_priority", "state": "watch", "n": 1, "of": 4}, "uk", "найвищий: 1 з 4 зв'язків"),
    ({"key": "dasu_monitoring", "state": "raised", "date": "2026-01-02", "status": "complete", "codes": "x1"}, "en",
     "2026-01-02 · complete · x1"),
    ({"key": "officer_favoured", "state": "none", "n": 0, "officers": []}, "en", "none · no officer listed"),
])
def test_check_copy_matches_console_wording(check, lang, expected):
    assert check_text(check, lang)[2] == expected


def test_unaudited_is_not_clean():
    title, word, detail, ev = check_text({"key": "dasu_monitoring", "state": "none"}, "en")
    assert word == "no record" and ev == "unaudited is not the same as clean"


def test_report_html_escapes():
    h = to_html("# T\n| a | b |\n|---|---|\n| <script> | x |\n", "t")
    assert "<script>" not in h.split("<body>")[1] and "&lt;script&gt;" in h
