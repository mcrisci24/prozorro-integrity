"""Every analytical endpoint against the live warehouse: status, response shape, and internal invariants."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.warehouse


def test_meta_and_ready(live):
    m = live.get("/api/v1/meta").json()
    assert len(m["anchor"]) == 10 and m["warehouse_mode"] == "live"
    assert live.get("/api/v1/ready").json()["ok"] is True


def test_overview_shape_and_ratios(live):
    d = live.get("/api/v1/overview").json()
    assert set(d) >= {"kpis", "regions", "arcs", "monthly", "heatmap", "industries"}
    assert 20 <= len(d["regions"]) <= 27
    # the regional ratio is the region's share of linked lots over its share of all lots: weighted mean = 1
    tl = sum(r["linked_lots"] for r in d["regions"])
    ta = sum(r["all_lots"] for r in d["regions"])
    wmean = sum(r["ratio"] * r["all_lots"] / ta for r in d["regions"])
    assert abs(wmean - 1) < 1e-6 and tl <= d["kpis"]["linked_lots"]
    for row in d["heatmap"]["rows"]:
        assert all(v is None or 0 <= v <= 1 for v in row["values"])


@pytest.mark.parametrize("days,industry", [(30, "all"), (180, "medical"), (365, "defence and security")])
def test_linked_bidders_invariants(live, days, industry):
    d = live.get("/api/v1/linked-bidders", params={"days": days, "industry": industry}).json()
    rows = d["rows"]
    assert d["kpis"]["lots"] == len({(r["tid"], r["lot_id"]) for r in rows})
    assert all(r["code_a"] < r["code_b"] for r in rows)
    assert all(r["why"] in ("owner", "phone", "email") for r in rows)
    ids = {nd["id"] for nd in d["graph"]["nodes"]}
    assert all(e["a"] in ids and e["b"] in ids for e in d["graph"]["edges"])


def test_xray_invariants_over_the_queue(live):
    q = live.get("/api/v1/xray/queue", params={"days": 30}).json()
    assert q["totals"]["lost"] <= q["totals"]["lots"]
    assert all(r["gap"] > 0 for r in q["rows"])
    for r in q["rows"][:3]:
        x = live.get(f"/api/v1/xray/{r['tid']}").json()
        assert x["n_raised"] == sum(c["state"] == "raised" for c in x["checks"])
        assert next(c for c in x["checks"] if c["key"] == "cheapest_lost")["state"] == "raised"   # the queue is lots where it lost
        assert x["tender"]["prozorro_url"].endswith(r["tid"])


def test_xray_english_data(live):
    tid = live.get("/api/v1/xray/queue", params={"days": 60}).json()["rows"][0]["tid"]
    uk = live.get(f"/api/v1/xray/{tid}").json()
    en = live.get(f"/api/v1/xray/{tid}", params={"en": "true"}).json()
    assert [c["state"] for c in uk["checks"]] == [c["state"] for c in en["checks"]]
    assert uk["tender"]["buyer_region"] != en["tender"]["buyer_region"] or not any(ch.isalpha() and ord(ch) > 1000 for ch in uk["tender"]["buyer_region"])


def test_xray_export_formats(live):
    tid = live.get("/api/v1/xray/queue", params={"days": 60}).json()["rows"][0]["tid"]
    h = live.get(f"/api/v1/xray/{tid}/report", params={"fmt": "html", "lang": "en"})
    assert h.status_code == 200 and "Limitations" in h.text and "not a probability of corruption" in h.text
    md = live.get(f"/api/v1/xray/{tid}/report", params={"fmt": "md", "lang": "uk"})
    assert md.status_code == 200 and md.text.startswith("# Рентген тендера")


@pytest.mark.parametrize("path,keys", [
    ("/api/v1/amcu/check", {"firms", "wins", "decisions"}),
    ("/api/v1/amcu/sanction-effect", {"bars", "successor_comparison"}),
    ("/api/v1/quiet-markets?min_shared=10", {"density", "points", "zone", "kpis"}),
    ("/api/v1/dasu/coding-series", {"series", "sample"}),
    ("/api/v1/favouritism?level=buyer", {"top", "all", "n"}),
    ("/api/v1/favouritism/buyer-side", {"kpis", "channels"}),
    ("/api/v1/subcontracting", {"nodes", "links", "kpis"}),
    ("/api/v1/review-priority?min_ties=3", {"distribution", "rows", "total"}),
    ("/api/v1/models", {"models", "comparison", "dasu_codes"}),
    ("/api/v1/company/13577250", {"name", "badges", "recent_tenders", "amcu_decisions"}),
    ("/api/v1/buyer/02142359", {"name", "lens", "suppliers", "officers"}),
    ("/api/v1/pair/13577250/36427918", {"cover", "lots", "met"}),
    ("/api/v1/search?q=02142359", {"results"}),
])
def test_endpoint_shapes(live, path, keys):
    r = live.get(path)
    assert r.status_code == 200, r.text[:300]
    assert set(r.json()) >= keys


def test_buyer_spend_case_a(live):
    """The console's own check (17 Nov 2026): buyer 02142359 -> 419.58M, 84.7% direct, top supplier 55.6%."""
    lens = live.get("/api/v1/buyer/02142359").json()["lens"]
    assert round(lens["total"] / 1e6, 2) == 419.58
    assert round(lens["direct"] * 100, 1) == 84.7
    assert round(lens["top1"] * 100, 1) == 55.6


def test_quiet_density_counts_untied_pairs(live):
    d = live.get("/api/v1/quiet-markets", params={"min_shared": 5}).json()
    # pairs with a missing share or asymmetry cannot be placed on the grid, so the grid holds at most n
    assert 0 < sum(map(sum, d["density"]["counts"])) <= d["density"]["n"]
    assert all(p["share_just_two"] >= 0.6 and p["asymmetry"] >= 0.8 for p in d["zone"])
