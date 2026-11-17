"""The X-ray's check logic on a synthetic FIXTURE tender (tests/fixtures is never real data).

Covers the console's rules: the cheapest-bid comparison only on fully priced lots, owner keys shared by more
than 25 firms ignored, contacts used by more than 5 firms (agents) ignored, review ties = round(score / 25),
and the personal-data gate on officers, owners and contacts."""
from __future__ import annotations

import pandas as pd
import pytest

from app.core.privacy import Viewer
from app.services import xray as xr

TID = "a" * 32
OWNER = "ІВАНЕНКОІВАНІВАНОВИЧ"          # a fixture key, > 12 letters
COMMON = "КОВАЛЕНКООЛЕНАПЕТРІВНА"        # shared by 40 firms in the fixture: must be ignored


def frames() -> dict[str, pd.DataFrame]:
    bids = pd.DataFrame([
        # lot L1: three priced bids, B wins at 120 while A bid 100
        ("L1", "2026-03-01", "aboveThreshold", "11111111", "FIXTURE BUYER", "м. Київ", "45000000-7", "10000001", "FIXTURE A", 100.0, 3, "10000002", 120.0),
        ("L1", "2026-03-01", "aboveThreshold", "11111111", "FIXTURE BUYER", "м. Київ", "45000000-7", "10000003", "FIXTURE C", 110.0, 3, "10000002", 120.0),
        ("L1", "2026-03-01", "aboveThreshold", "11111111", "FIXTURE BUYER", "м. Київ", "45000000-7", "10000002", "FIXTURE B", 120.0, 3, "10000002", 120.0),
        # lot L2: a single bid
        ("L2", "2026-03-01", "aboveThreshold", "11111111", "FIXTURE BUYER", "м. Київ", "45000000-7", "1000000004", "FIXTURE D", 50.0, 1, "1000000004", 50.0),
    ], columns=["lot_id", "d", "method", "buyer_id", "buyer_name", "buyer_region", "cpv", "edrpou", "bidder_name", "amount",
                "n_bidders", "winner", "award_amount"])
    return {
        "xray_bids": bids,
        "xray_amcu": pd.DataFrame([("10000001", 1, "2024-05-01")], columns=["edrpou", "n", "last"]),
        "xray_owners": pd.DataFrame([("10000001", "ІВАНЕНКО ІВАН ІВАНОВИЧ", OWNER), ("10000003", "ІВАНЕНКО ІВАН ІВАНОВИЧ", OWNER),
                                     ("10000001", "КОВАЛЕНКО ОЛЕНА ПЕТРІВНА", COMMON), ("10000002", "КОВАЛЕНКО ОЛЕНА ПЕТРІВНА", COMMON)],
                                    columns=["edrpou", "party_norm", "k"]),
        "xray_owner_counts": pd.DataFrame([(OWNER, 2), (COMMON, 40)], columns=["k", "n"]),
        "xray_contacts": pd.DataFrame([("10000002", "111", None), ("10000003", "111", None), ("10000002", None, "x@y.test"),
                                       ("1000000004", None, "x@y.test")], columns=["edrpou", "phone9", "email"]),
        "xray_contact_counts": pd.DataFrame([("111", 9), ("x@y.test", 2)], columns=["v", "n"]),
        "xray_pairs": pd.DataFrame(columns=["firm_a", "firm_b"]),
        "xray_officers": pd.DataFrame([("ПЕТРЕНКО ПЕТРО ПЕТРОВИЧ", "k")], columns=["officer_name", "officer_key"]),
        "xray_monitoring": pd.DataFrame(columns=["status", "d", "codes"]),
        "buyer_spend": pd.DataFrame(columns=["sup", "v", "d", "n"]),
    }


class FakeWH:
    def __init__(self):
        self.f = frames()

    def cached(self, sql, params=None, tag="", ttl=None):
        return self.f[tag].copy()


@pytest.fixture
def patched(monkeypatch):
    fake = FakeWH()
    monkeypatch.setattr(xr, "wh", lambda: fake)
    monkeypatch.setattr("app.services.common.wh", lambda: fake)
    g = xr.gold
    monkeypatch.setattr(g, "sole_trader_links", lambda: pd.DataFrame(columns=["ea", "eb"]))
    monkeypatch.setattr(g, "successors", lambda: pd.DataFrame([("99999999", "10000003", "True")], columns=["edrpou", "successors", "has_succ"]))
    monkeypatch.setattr(g, "review_scores", lambda: pd.DataFrame({"score": [50.0]}, index=pd.Index(["10000002"], name="edrpou")))
    monkeypatch.setattr(g, "buyer_supplier_favouritism", lambda: pd.DataFrame(
        [("11111111", "10000002", "True", 9, 2.0)], columns=["buyer_id", "edrpou", "favoured", "wins", "expected"]))
    monkeypatch.setattr(g, "officer_favoured", lambda: pd.DataFrame(
        [("ПЕТРЕНКО ПЕТРО ПЕТРОВИЧ", "10000002", 8, 2.0, 4.0, 0.001)], columns=["officer_name", "edrpou", "wins", "expected", "ratio", "q"]))
    return fake


def states(x):
    return {c["key"]: c["state"] for c in x["checks"]}


def test_every_check_on_the_fixture(patched):
    x = xr.xray(TID, Viewer(personal_data=True))
    assert states(x) == {"cheapest_lost": "raised", "linked_bidders": "raised", "amcu_history": "raised", "successor": "raised",
                         "buyer_favoured": "raised", "officer_favoured": "raised", "review_priority": "raised",
                         "dasu_monitoring": "none"}
    assert x["n_raised"] == 7 == sum(c["state"] == "raised" for c in x["checks"])
    lost = next(c for c in x["checks"] if c["key"] == "cheapest_lost")
    assert (lost["n"], lost["of"], lost["amount"]) == (1, 1, 20.0)       # L2 is single-bid, not comparable
    assert x["single_bid_lots"] == 1


def test_link_rules_drop_common_names_and_agents(patched):
    x = xr.xray(TID, Viewer(personal_data=True))
    pairs = {(frozenset((lk["a"], lk["b"])), lk["kind"]) for lk in x["links"]}
    assert (frozenset(("10000001", "10000003")), "owner") in pairs       # owner key shared by 2 firms: kept
    assert (frozenset(("10000001", "10000002")), "owner") not in pairs   # 40 firms: dropped
    assert (frozenset(("10000002", "1000000004")), "contact") in pairs   # e-mail used by 2 firms: kept
    assert not any(v["via"] == "111" for v in x["links"])      # phone used by 9 firms (an agent): dropped
    assert next(c for c in x["checks"] if c["key"] == "linked_bidders")["n"] == 2


def test_personal_data_gate(patched):
    x = xr.xray(TID, Viewer(personal_data=False))
    officers = next(c for c in x["checks"] if c["key"] == "officer_favoured")["officers"]
    assert officers and all(o.startswith("Person ") for o in officers)
    vias = [lk["via"] for lk in x["links"]]
    assert all(not v or v.startswith("Person ") or v in ("shared contact", "C17", "") for v in vias)
    sole = next(b for b in x["bids"] if b["edrpou"] == "1000000004")   # 10-digit code = a natural person
    assert sole["name"].startswith("Person ") and "sole_trader" in sole["tags"]


def test_bad_id_is_rejected():
    with pytest.raises(ValueError):
        xr.xray("not-an-id", Viewer())
