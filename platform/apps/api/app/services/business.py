"""For business: counterparty check, bid or no bid, due-diligence report (study 13_money_outcome, C24).

Every check is about a company, never a person, and is a reason to look, not a credit rating or proof of wrongdoing.
Revenue-collapse scores and the back-test are read from data/gold/money (written by
analysis/studies/13_money_outcome/revenue_collapse.py); buyer and supplier facts are queried live with bound parameters.
"""
from __future__ import annotations

import json
import re
import threading

import pandas as pd

from app.config import settings
from app.data.sources import AMCU, AMT, ENT, GOLD_T, LB
from app.services.common import buyer_lens, buyer_spend
from app.warehouse.snowflake import wh

_lock = threading.Lock()
_cache: dict[str, tuple[float, object]] = {}
SIGNALS = {
    "amcu_known": ("AMCU bid-rigging decision", "next year's public revenue fell 80%+ for 55% of such firms vs 29%"),
    "owner_link": ("Shares an owner with a rival", "legal risk: both firms later sanctioned by AMCU 8.4x as often"),
    "contact_link": ("Shares a phone or email with a rival", "legal risk: both sanctioned 20.4% vs 1.1%"),
    "dasu_violation": ("DASU found a violation on a tender it won", "the contract can be changed or terminated"),
}

NEWCOMER_SQL = f"""
WITH l AS (SELECT buyer_id, lot_id, edrpou, amount, winner, event_date FROM {LB} {{where}}),
lots AS (SELECT lot_id, ANY_VALUE(buyer_id) AS b, MIN(amount) AS mn, COUNT(*) AS n, COUNT(amount) AS np,
                ANY_VALUE(winner) AS w, MIN(event_date) AS d
         FROM l GROUP BY 1 HAVING n >= 2 AND n = np AND ANY_VALUE(winner) IS NOT NULL),
ch AS (SELECT lots.lot_id, lots.b, l.edrpou AS c, lots.w, lots.d FROM l JOIN lots ON lots.lot_id = l.lot_id AND l.amount = lots.mn
       QUALIFY ROW_NUMBER() OVER (PARTITION BY lots.lot_id ORDER BY l.edrpou) = 1),
fw AS (SELECT buyer_id AS b, winner AS f, MIN(event_date) AS fw FROM {LB} {{where}} {{and_}} winner IS NOT NULL GROUP BY 1, 2)
SELECT IFF(fw.fw < ch.d, 'familiar', 'new') AS kind, COUNT(*) AS lots, AVG(IFF(ch.c <> ch.w, 1, 0)) AS lost
FROM ch LEFT JOIN fw ON fw.b = ch.b AND fw.f = ch.c GROUP BY 1
"""


def _money(name: str, reader):
    p = settings().gold / "money" / name
    if not p.exists():
        return None
    mt = p.stat().st_mtime
    with _lock:
        hit = _cache.get(name)
        if hit and hit[0] == mt:
            return hit[1]
    v = reader(p)
    with _lock:
        _cache[name] = (mt, v)
    return v


def scores() -> pd.DataFrame:
    df = _money("collapse_scores_2025.csv", lambda p: pd.read_csv(p, dtype={"firm": str}))
    return df.set_index("firm") if df is not None else pd.DataFrame()


def results() -> dict:
    return _money("revenue_collapse_results.json", lambda p: json.loads(p.read_text(encoding="utf-8"))) or {}


def revenue_history(code: str) -> list[dict]:
    df = _money("firm_year_panel.csv.gz", lambda p: pd.read_csv(p, dtype={"firm": str}, usecols=["firm", "y", "rev"]))
    if df is None:
        return []
    h = df[df["firm"] == code].sort_values("y")
    return [{"year": int(y), "revenue": float(r)} for y, r in zip(h["y"], h["rev"])]


def _company(code: str) -> bool:
    return bool(re.fullmatch(r"\d{8}", code or ""))


def _name(code: str) -> str | None:
    df = wh().cached(f"SELECT ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou = %(c)s", {"c": code}, tag="biz_name", ttl=24 * 3600)
    return df.iloc[0]["name"] if len(df) and df.iloc[0]["name"] else None


def backtest() -> dict | None:
    bt = results().get("backtest")
    if not bt:
        return None
    f = bt["full"]
    return {"train_years": bt.get("train_years"), "test_years": bt.get("test_years"), "test_rows": bt.get("test_rows"),
            "base_rate": bt.get("test_base_rate"), "roc_auc": f["roc_auc"], "top10": f["top10"],
            "signal_auc_gain": bt.get("auc_gain_full_vs_baseline")}


def counterparty(code: str) -> dict:
    """Could this company's public-contract revenue collapse (fall 80%+) next year? For lenders, guarantors, insurers."""
    if not _company(code):
        raise ValueError("companies only: an 8-digit EDRPOU (sole traders are people and are not scored)")
    sc = scores()
    out = {"edrpou": code, "name": _name(code), "history": revenue_history(code), "backtest": backtest(),
           "meaning": "a reason to look, not a credit rating or proof of wrongdoing"}
    if code not in sc.index:
        return dict(out, scored=False, reason="under 1M UAH of public contracts in 2025, or not in the data")
    r = sc.loc[code]
    band = str(r["band"])
    out.update(scored=True, band=band, percentile=float(r["percentile"]),
               band_collapse_rate=results().get("bands", {}).get(band, {}).get("collapse_rate"),
               revenue_2025=float(r["rev"]), revenue_2024=float(r["rev_prev"]), top_buyer_share=float(r["top_share"]),
               contracts_2025=int(r["n_contracts"]),
               signals=[{"key": k, "label": SIGNALS[k][0], "meaning": SIGNALS[k][1]} for k in SIGNALS if int(r[k]) == 1])
    return out


def _penalty(buyer: str | None) -> dict:
    if buyer:
        df = wh().cached(NEWCOMER_SQL.format(where="WHERE buyer_id = %(b)s", and_="AND"), {"b": buyer}, tag="biz_newcomer", ttl=24 * 3600)
    else:
        df = wh().cached(NEWCOMER_SQL.format(where="", and_="WHERE"), None, tag="biz_newcomer_nat", ttl=24 * 3600)
    return {str(k): {"lots": int(n), "cheapest_lost": float(x)} for k, n, x in zip(df["kind"], df["lots"], df["lost"])}


def newcomer(buyer: str) -> dict:
    """How often the cheapest bid lost at this buyer and nationally, by whether the cheapest firm had won there before."""
    if not _company(buyer):
        raise ValueError("a buyer is an 8-digit EDRPOU")
    here, nat = _penalty(buyer), _penalty(None)
    out = {"buyer": buyer, "name": _name(buyer), "buyer_rates": here, "national_rates": nat, "lens": buyer_lens(buyer_spend(buyer))}
    if "new" in here and "familiar" in here and "new" in nat and "familiar" in nat:
        gap_here = here["new"]["cheapest_lost"] - here["familiar"]["cheapest_lost"]
        gap_nat = nat["new"]["cheapest_lost"] - nat["familiar"]["cheapest_lost"]
        out["verdict"] = ("penalizes newcomers more than average" if gap_here > gap_nat + 0.05 else
                          "about average" if gap_here > gap_nat - 0.05 else "penalizes newcomers less than average")
        out["few_lots"] = min(here["new"]["lots"], here["familiar"]["lots"]) < 20
    return out


def due_diligence(code: str) -> dict:
    """What does this company's public-contract revenue rest on? For investors. Also as Markdown."""
    if not _company(code):
        raise ValueError("companies only: an 8-digit EDRPOU")
    W = wh()
    fb = W.cached(f"""SELECT PROCURER_EDRPOU AS b, SUM({AMT}) AS v,
                             SUM(IFF(PROCUREMENT_METHOD_TYPE IN ('reporting', 'negotiation', 'negotiation.quick'), {AMT}, 0)) AS d,
                             COUNT(*) AS n
                      FROM {GOLD_T}
                      WHERE WINNING_SUPPLIER_EDRPOU = %(c)s AND STATUS NOT IN ('cancelled', 'unsuccessful')
                        AND YEAR(DATE_CREATED) BETWEEN 2023 AND 2025
                      GROUP BY 1 ORDER BY v DESC LIMIT 10""", {"c": code}, tag="biz_dd_buyers", ttl=24 * 3600)
    buyers = []
    if len(fb):
        for c_ in ("v", "d"):
            fb[c_] = pd.to_numeric(fb[c_]).fillna(0.0)
        prm = {f"b{i}": str(x) for i, x in enumerate(fb["b"])}
        nm = W.cached(f"SELECT edrpou, ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou IN ({', '.join(f'%({k})s' for k in prm)}) GROUP BY 1",
                      prm, tag="biz_dd_names", ttl=24 * 3600)
        names = dict(zip(nm["edrpou"].astype(str), nm["name"])) if len(nm) else {}
        tot = float(fb["v"].sum())
        buyers = [{"edrpou": str(b), "name": names.get(str(b)), "value": float(v), "share": float(v) / tot if tot else 0.0,
                   "direct_share": float(d) / float(v) if v else 0.0, "awards": int(n)}
                  for b, v, d, n in zip(fb["b"], fb["v"], fb["d"], fb["n"])]
    am = W.cached(f"SELECT COUNT(*) AS n, MAX(decision_date)::STRING AS last FROM {AMCU} WHERE code = %(c)s", {"c": code},
                  tag="biz_dd_amcu", ttl=24 * 3600).iloc[0]
    cp = counterparty(code)
    name = cp.get("name") or code
    lines = [f"# Due-diligence summary: {name} ({code})", "",
             "A reason to look, not a credit rating or proof of wrongdoing. Public Prozorro, EDR, AMCU and DASU data.", ""]
    if buyers:
        lines += ["## Largest buyers, 2023-2025", "", "| Buyer | EDRPOU | M UAH | share % | direct % |", "|---|---|---|---|---|"]
        lines += [f"| {b['name'] or b['edrpou']} | {b['edrpou']} | {b['value'] / 1e6:,.1f} | {b['share'] * 100:.1f} | {b['direct_share'] * 100:.0f} |"
                  for b in buyers] + [""]
    if cp["history"]:
        lines += ["## Public-contract revenue by year (M UAH)", ""] + [f"- {h['year']}: {h['revenue'] / 1e6:,.1f}" for h in cp["history"]] + [""]
    lines += ["## Checks", "", f"- AMCU decisions naming the company: {int(am['n'])}" + (f" (latest {am['last']})" if int(am["n"]) else "")]
    if cp.get("scored"):
        lines += [f"- Revenue-collapse risk band for 2026: {cp['band']} (percentile {cp['percentile']:.0%})"]
        flagged = {s["key"] for s in cp["signals"]}
        lines += [f"- {SIGNALS[k][0]}: {'yes' if k in flagged else 'no'}" for k in SIGNALS]
    else:
        lines += ["- Under 1M UAH of public contracts in 2025: no risk band."]
    return {"edrpou": code, "name": cp.get("name"), "buyers": buyers, "amcu_decisions": int(am["n"]), "amcu_latest": am["last"],
            "counterparty": cp, "markdown": "\n".join(lines)}
