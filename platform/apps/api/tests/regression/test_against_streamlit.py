"""The API against the numbers the ORIGINAL Streamlit console rendered (platform/baseline/streamlit_baseline.json,
captured by baseline/capture_streamlit_baseline.py from analysis/dashboard/app.py with the same warehouse).

Every comparison is exact: counts as integers, rates to the precision the console displays. A failure here
means the platform no longer reproduces the dashboard; re-capture the baseline only when the data has moved
(anchor date or gold files changed), never to make a test pass."""
from __future__ import annotations

import json
import re

import pytest

from app.config import PLATFORM_DIR
from app.services.report import check_text, copy

pytestmark = [pytest.mark.regression, pytest.mark.warehouse]
B = json.loads((PLATFORM_DIR / "baseline" / "streamlit_baseline.json").read_text(encoding="utf-8"))
S = B["sections"]
STATE_UK = {v["uk"]: k for k, v in copy()["states"].items()}


def n(s: str) -> float:
    """'1,080' -> 1080; '395.7 млн ₴' -> 395.7; '10%' -> 10."""
    return float(re.sub(r"[^\d.\-]", "", s.split("/")[0].replace("−", "-")))


def kv(section: str) -> list[str]:
    return [k["value"] for k in S[section]["kpis"]]


def test_hero_linked_lots(live):
    assert live.get("/api/v1/overview").json()["kpis"]["linked_lots"] == n(B["hero_kpis"][0]["value"])


def test_linked_bidders_default_window(live):
    d = live.get("/api/v1/linked-bidders", params={"days": 180, "industry": "all"}).json()
    lots, owner, contact, both = (n(v) for v in kv("linked")[:4])
    assert (d["kpis"]["lots"], d["kpis"]["shared_owner"], d["kpis"]["shared_contact"], d["kpis"]["both_amcu"]) == (lots, owner, contact, both)
    assert len(d["rows"]) == S["linked"]["frames"][0]["rows"]


def test_amcu_example_and_successors(live):
    d = live.get("/api/v1/amcu/check").json()
    assert d["example"] is True
    assert len(d["decisions"]) == S["amcu"]["frames"][0]["rows"]
    assert live.get("/api/v1/amcu/successors").json()["total"] == S["amcu"]["frames"][1]["rows"]


def test_amcu_given_codes(live):
    d = live.get("/api/v1/amcu/check", params={"codes": B["inputs"]["codes"]}).json()
    # the console shows the decisions table only when there are decisions, and the people table only when there are links
    frames = [f["rows"] for f in S["amcu_codes"]["frames"]]
    expected = ([len(d["decisions"])] if d["decisions"] else []) + ([len(d["people"]["rows"])] if d["people"]["rows"] else [])
    assert frames[: len(expected)] == expected


def test_quiet_markets_default(live):
    d = live.get("/api/v1/quiet-markets", params={"min_shared": 5}).json()
    zone, tied_pct, other_pct = kv("quiet")[:3]
    assert d["kpis"]["tied_in_zone"] == n(zone)
    assert round(d["kpis"]["tied_in_zone_both_amcu"] * 100) == n(tied_pct)
    assert round(d["kpis"]["other_in_zone_both_amcu"] * 100) == n(other_pct)
    assert len(d["zone"]) == S["quiet"]["frames"][0]["rows"]


def test_dasu_top_code_for_the_sample(live):
    sample = live.get("/api/v1/dasu/coding-series").json()["sample"]
    assert live.post("/api/v1/dasu/suggest", json={"text": sample}).json()["top"] == S["dasu"]["top_code"]


def test_favouritism_officer_level(live):
    assert live.get("/api/v1/favouritism", params={"level": "officer"}).json()["n"] == S["favouritism"]["frames"][0]["rows"]


def test_subcontracting_kpis(live):
    k = live.get("/api/v1/subcontracting").json()["kpis"]
    assert [k["links"], k["sole_trader_subs"], k["middle_firms"], k["named_rival"]] == [n(v) for v in kv("subcontracting")[:4]]


def test_review_priority_two_ties(live):
    d = live.get("/api/v1/review-priority", params={"min_ties": 2, "limit": 1000}).json()
    assert len(d["rows"]) == S["priority"]["frames"][0]["rows"]


def test_model_cards(live):
    d = live.get("/api/v1/models").json()
    assert len(d["models"]) == S["models"]["frames"][0]["rows"]
    assert len(d["dasu_codes"]["dasu_dashboard"]) == S["models"]["frames"][1]["rows"]


def test_xray_queue_totals(live):
    d = live.get("/api/v1/xray/queue", params={"days": 60, "industry": "all"}).json()["totals"]
    lost_lots, gap = kv("xray")[:2]
    lost, lots = (int(x.replace(",", "")) for x in lost_lots.split(" / "))
    assert (d["lost"], d["lots"]) == (lost, lots)
    assert round(d["gap"] / 1e6) == n(gap)


def test_xray_one_tender_every_tile(live):
    x = live.get(f"/api/v1/xray/{B['inputs']['tid']}").json()
    tiles = S["xray_tender"]["tiles"]
    assert len(tiles) == len(x["checks"]) == 8
    for tile, c in zip(tiles, x["checks"]):
        title, word, detail, _ = check_text(c, "uk")
        assert title == tile["title"]
        assert STATE_UK[tile["state"]] == c["state"], title
        if c["key"] == "officer_favoured":
            assert detail.split(" · ")[0] == tile["detail"], title   # names are not stored in the baseline
        else:
            assert detail == tile["detail"], title
    assert copy()["summary"]["uk"].format(n=x["n_raised"], of=8) in S["xray_tender"]["summary"][-1]
    assert len(x["bids"]) == S["xray_tender"]["frames"][0]["rows"]


def test_registers_entity_kpis(live):
    d = live.get("/api/v1/registers/lookup", params={"q": B["inputs"]["entity"]}).json()
    bids, wins, won, buyers = kv("registers_entity")[:4]
    assert (d["kpis"]["bids"], d["kpis"]["wins"], d["kpis"]["buyers"]) == (n(bids), n(wins), n(buyers))
    assert round(d["kpis"]["won"] / 1e6, 1) == n(won)
