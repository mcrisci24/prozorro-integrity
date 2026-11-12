# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""War-critical industries: where the warning signs concentrate (meeting notes 10 November).

Every lot is placed in an industry by its CPV code (first two digits, a few four-digit
codes for security services), grouped into the categories that matter in wartime. For each
category, pre-war and wartime:

  lots and value                 the size of the market
  masked share                   lots Prozorro hides under martial law (zeros in names and
                                 codes). Project rule 3: the most sensitive spending is
                                 disproportionately here, so every rate below is for what is
                                 visible, and this column says how much is not.
  single-bidder share            awarded lots with only one bidder
  linked-bidder lots             lots where two bidders tied by an owner (the 188 pairs) or a
                                 shared phone or email (C17) both bid, per 1,000 lots
  exclusion-window wins          lots won by an AMCU-sanctioned firm within 3 years of its own
                                 decision, per 1,000 lots

Outputs: data/gold/critical_industries.csv, data/gold/critical_industries.txt.

    py -3.12 analysis/run.py critical_industries      needs sole_traders (sole_trader_links.csv)
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import pandas as pd
import snowflake.connector

BASE = "PROZORRO.DEV.MC_LOT_BIDS_V20261105"            # includes masked tenders
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
INVASION = "2022-02-24"

CATEGORY = """CASE
  WHEN LEFT(cpv, 2) = '35' OR LEFT(cpv, 4) IN ('7971', '7972') THEN 'defence and security'
  WHEN LEFT(cpv, 2) IN ('09', '65') OR LEFT(cpv, 3) = '311' THEN 'fuel and energy'
  WHEN LEFT(cpv, 2) IN ('15', '03') THEN 'food and agriculture'
  WHEN LEFT(cpv, 2) IN ('33', '85') THEN 'medical'
  WHEN LEFT(cpv, 2) IN ('45', '44', '71') THEN 'construction and fortification'
  WHEN LEFT(cpv, 2) IN ('34', '50', '60', '63') THEN 'vehicles, repair and transport'
  WHEN LEFT(cpv, 2) IN ('32', '30', '48', '64', '72') THEN 'communications and IT'
  WHEN LEFT(cpv, 2) IN ('18', '39') THEN 'clothing, kit and supplies'
  ELSE 'other' END"""

MASKED = """(REGEXP_LIKE(COALESCE(buyer_id, ''), '^0+$') OR REGEXP_LIKE(COALESCE(buyer_name, ''), '^0+$')
            OR REGEXP_LIKE(edrpou, '^0+$') OR REGEXP_LIKE(COALESCE(winner, ''), '^0+$'))"""


def sql(values: str) -> str:
    return f"""
WITH b AS (SELECT *, {CATEGORY} AS cat, IFF(event_date < '{INVASION}', 'prewar', 'war') AS period
           FROM {BASE}),
masked_t AS (SELECT DISTINCT tid FROM b WHERE {MASKED}),
lots AS (SELECT tid, lot_id, ANY_VALUE(cat) AS cat, ANY_VALUE(period) AS period,
                ANY_VALUE(n_bidders) AS n_bidders, ANY_VALUE(winner) AS winner,
                ANY_VALUE(award_amount) AS award, ANY_VALUE(event_date)::DATE AS ed,
                MAX(IFF(tid IN (SELECT tid FROM masked_t), 1, 0)) AS masked
         FROM b GROUP BY 1, 2),
cp AS (SELECT column1 AS a, column2 AS b FROM VALUES {values}
       UNION SELECT column2, column1 FROM VALUES {values}
       UNION SELECT firm_a, firm_b FROM {PAIRS} UNION SELECT firm_b, firm_a FROM {PAIRS}),
linked AS (SELECT DISTINCT x.tid, x.lot_id FROM b x
           JOIN b y ON y.tid = x.tid AND y.lot_id = x.lot_id AND x.edrpou < y.edrpou
           JOIN cp ON cp.a = x.edrpou AND cp.b = y.edrpou),
d AS (SELECT DISTINCT code, decision_date::DATE AS dd FROM {DEC}),
excl AS (SELECT DISTINCT l.tid, l.lot_id FROM lots l JOIN d ON d.code = l.winner
         AND l.ed BETWEEN d.dd AND DATEADD('year', 3, d.dd))
SELECT l.cat, l.period, COUNT(*) AS lots, SUM(IFF(l.masked = 0, l.award, 0)) AS value,
       SUM(l.masked) AS masked,
       COUNT_IF(l.masked = 0 AND l.winner IS NOT NULL) AS awarded,
       COUNT_IF(l.masked = 0 AND l.winner IS NOT NULL AND l.n_bidders = 1) AS single,
       COUNT_IF(l.masked = 0 AND k.tid IS NOT NULL) AS linked,
       COUNT_IF(l.masked = 0 AND e.tid IS NOT NULL) AS excl
FROM lots l
LEFT JOIN linked k ON k.tid = l.tid AND k.lot_id = l.lot_id
LEFT JOIN excl e ON e.tid = l.tid AND e.lot_id = l.lot_id
GROUP BY 1, 2
"""


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    lk = pd.read_csv(GOLD / "sole_trader_links.csv", dtype=str)
    values = ", ".join(f"('{a}', '{b}')" for a, b in zip(lk["ea"], lk["eb"]))
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_critical_industries")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark critical industries (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql(values))
        df = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        print(f"[industries] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(df):,}")
    finally:
        conn.close()
    for c in df.columns[2:]:
        df[c] = pd.to_numeric(df[c])
    df.to_csv(GOLD / "critical_industries.csv", index=False)

    tot = df.groupby("period")[["lots", "masked", "awarded", "single", "linked", "excl"]].sum()
    say("=" * 78)
    say("WAR-CRITICAL INDUSTRIES: WHERE THE WARNING SIGNS CONCENTRATE")
    say("=" * 78)
    say("rates are for visible (unmasked) lots; 'masked' is the share Prozorro hides under martial law")
    for per in ("prewar", "war"):
        g = df[df["period"] == per].copy()
        vis = g["lots"] - g["masked"]
        g["masked_pct"] = g["masked"] / g["lots"]
        g["single_pct"] = g["single"] / g["awarded"].clip(lower=1)
        g["linked_k"] = 1000 * g["linked"] / vis.clip(lower=1)
        g["excl_k"] = 1000 * g["excl"] / vis.clip(lower=1)
        t_vis = tot.loc[per, "lots"] - tot.loc[per, "masked"]
        base_l = 1000 * tot.loc[per, "linked"] / t_vis
        base_e = 1000 * tot.loc[per, "excl"] / t_vis
        say(f"\n{per.upper()}  (all industries: masked {tot.loc[per, 'masked'] / tot.loc[per, 'lots']:.1%}, "
            f"single-bidder {tot.loc[per, 'single'] / tot.loc[per, 'awarded']:.1%}, linked {base_l:.1f} and "
            f"exclusion-window {base_e:.1f} per 1,000 lots)")
        say(f"  {'industry':<33}{'lots':>9}{'masked':>8}{'single':>8}{'linked/1k':>11}{'vs all':>8}{'excl/1k':>9}{'vs all':>8}")
        for _, r in g.sort_values("linked_k", ascending=False).iterrows():
            say(f"  {r['cat']:<33}{int(r['lots']):>9,}{r['masked_pct']:>8.1%}{r['single_pct']:>8.1%}"
                f"{r['linked_k']:>11.1f}{r['linked_k'] / base_l:>7.1f}x{r['excl_k']:>9.1f}{r['excl_k'] / max(base_e, 1e-9):>7.1f}x")
    (GOLD / "critical_industries.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote critical_industries.csv, critical_industries.txt in {GOLD}")


if __name__ == "__main__":
    main()
