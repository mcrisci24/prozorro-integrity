# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Where to draw the line: calibrated "look into it" rules (meeting notes 10 November).

"Any dot bigger than this, look into it" needs a number behind it. For every pair of firms
that met on 3+ lots (MC_COVER_BIDDING, 150,994 pairs), the rules below are scored by how
often the pairs they select already have AMCU decisions against BOTH firms, against the
base rate for all pairs. AMCU never saw these rules, so this is an outside check.

The rules combine what the quiet-markets screen plots:
  shared lots          how often the two met (the dot size)
  only-the-two share   how often they were the only two bidders (x axis)
  asymmetry            how lopsided the wins between them are (y axis)
  tie                  a shared owner (188 pairs) or a shared phone or email (C17)

The aggregation happens in Snowflake (one row per band combination); the rule table is
cumulative over bands. Tiers: lift 10x or more on 20+ pairs = investigate first; 5x =
investigate; 2x = watch.

Outputs: data/gold/triage_thresholds.csv (every rule), data/gold/triage_thresholds.txt.

    py -3.12 analysis/run.py triage_thresholds        needs sole_traders (sole_trader_links.csv)
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import itertools
import time

import pandas as pd
import snowflake.connector

COVER = "PROZORRO.DEV.MC_COVER_BIDDING_V20261029"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
AMCU = "PROZORRO.DEV.MC_V_AMCU_FIRMS"


def sql(values: str) -> str:
    return f"""
WITH k AS (SELECT column1 AS a, column2 AS b, 'contact' AS why FROM VALUES {values}
           UNION ALL SELECT column2, column1, 'contact' FROM VALUES {values}
           UNION ALL SELECT firm_a, firm_b, 'owner' FROM {PAIRS} UNION ALL SELECT firm_b, firm_a, 'owner' FROM {PAIRS}),
kk AS (SELECT a, b, MAX(IFF(why = 'owner', 2, 1)) AS tie FROM k GROUP BY 1, 2),
c AS (SELECT c.*, COALESCE(kk.tie, 0) AS tie,
             IFF(fa.edrpou IS NOT NULL AND fb.edrpou IS NOT NULL, 1, 0) AS both_amcu
      FROM {COVER} c LEFT JOIN kk ON kk.a = c.firm_a AND kk.b = c.firm_b
      LEFT JOIN {AMCU} fa ON fa.edrpou = c.firm_a LEFT JOIN {AMCU} fb ON fb.edrpou = c.firm_b)
SELECT CASE WHEN n_shared >= 20 THEN 20 WHEN n_shared >= 10 THEN 10 WHEN n_shared >= 5 THEN 5 ELSE 3 END AS n_band,
       CASE WHEN share_just_two >= .8 THEN .8 WHEN share_just_two >= .6 THEN .6 WHEN share_just_two >= .4 THEN .4 ELSE 0 END AS s_band,
       CASE WHEN asymmetry >= .95 THEN .95 WHEN asymmetry >= .8 THEN .8 WHEN asymmetry >= .5 THEN .5 ELSE 0 END AS a_band,
       tie, COUNT(*) AS pairs, SUM(both_amcu) AS both_amcu
FROM c GROUP BY 1, 2, 3, 4
"""


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    lk = pd.read_csv(GOLD / "sole_trader_links.csv", dtype=str)
    values = ", ".join(f"('{a}', '{b}')" for a, b in zip(lk["ea"], lk["eb"]))
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_triage_thresholds")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark triage thresholds (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql(values))
        g = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        print(f"[grid] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(g):,}")
    finally:
        conn.close()
    g = g.apply(pd.to_numeric)
    base = g["both_amcu"].sum() / g["pairs"].sum()

    rules = []
    for n, s, a, tie in itertools.product((3, 5, 10, 20), (0, .4, .6, .8), (0, .5, .8, .95), ("any", "tied", "owner")):
        m = (g["n_band"] >= n) & (g["s_band"] >= s) & (g["a_band"] >= a)
        m &= {"any": g["tie"] >= 0, "tied": g["tie"] >= 1, "owner": g["tie"] == 2}[tie]
        p, k = int(g.loc[m, "pairs"].sum()), int(g.loc[m, "both_amcu"].sum())
        if p:
            rules.append({"min_shared_lots": n, "min_only_two": s, "min_asymmetry": a, "tie": tie,
                          "pairs": p, "both_sanctioned": k, "rate": k / p, "lift": k / p / base})
    r = pd.DataFrame(rules)
    r.to_csv(GOLD / "triage_thresholds.csv", index=False)

    say("=" * 78)
    say("WHERE TO DRAW THE LINE: CALIBRATED LOOK-INTO-IT RULES")
    say("=" * 78)
    say(f"all pairs that met on 3+ lots: {int(g['pairs'].sum()):,}; both firms sanctioned by AMCU: {base:.2%}")
    say("\nhow each signal alone moves the rate (all other bands open):")
    for col, vals, lab in (("min_shared_lots", (3, 5, 10, 20), "shared lots at least"),
                           ("min_only_two", (0, .4, .6, .8), "only-the-two share at least"),
                           ("min_asymmetry", (0, .5, .8, .95), "asymmetry at least")):
        for v in vals:
            q = r[(r[col] == v) & (r["tie"] == "any")]
            q = q[[c for c in ("min_shared_lots", "min_only_two", "min_asymmetry") if c != col]].eq(
                [3 if c == "min_shared_lots" else 0 for c in ("min_shared_lots", "min_only_two", "min_asymmetry") if c != col]).all(axis=1).pipe(lambda m: q[m])
            if len(q):
                x = q.iloc[0]
                say(f"  {lab} {v:<6} {int(x['pairs']):>8,} pairs  {x['rate']:>6.1%}  {x['lift']:>5.1f}x")
    for tie, lab in (("tied", "with a shared owner, phone or email"), ("owner", "with a shared owner")):
        x = r[(r["tie"] == tie) & (r["min_shared_lots"] == 3) & (r["min_only_two"] == 0) & (r["min_asymmetry"] == 0)].iloc[0]
        say(f"  {lab:<36} {int(x['pairs']):>8,} pairs  {x['rate']:>6.1%}  {x['lift']:>5.1f}x")

    say("\nrecommended tiers (the simplest rule reaching each lift on 20+ pairs, then the most pairs):")
    for name, lo, hi in (("INVESTIGATE FIRST", 10, 1e9), ("INVESTIGATE", 5, 10), ("WATCH", 2, 5)):
        q = r[(r["lift"] >= lo) & (r["lift"] < hi) & (r["pairs"] >= 20)].copy()
        if not len(q):
            say(f"  {name}: no rule reaches {lo}x on 20+ pairs")
            continue
        q["complexity"] = (q["min_shared_lots"] > 3).astype(int) + (q["min_only_two"] > 0) + (q["min_asymmetry"] > 0) + (q["tie"] != "any")
        x = q.sort_values(["complexity", "pairs"], ascending=[True, False]).iloc[0]
        cond = [f"met on {int(x['min_shared_lots'])}+ lots"]
        if x["min_only_two"] > 0:
            cond.append(f"alone together on {x['min_only_two']:.0%}+ of them")
        if x["min_asymmetry"] > 0:
            cond.append(f"win asymmetry {x['min_asymmetry']:.2f}+")
        if x["tie"] != "any":
            cond.append({"tied": "a shared owner, phone or email", "owner": "a shared owner"}[x["tie"]])
        say(f"  {name:<18} {', '.join(cond)}: {int(x['pairs']):,} pairs, {x['rate']:.1%} both sanctioned "
            f"({x['lift']:.1f}x the base rate)")

    (GOLD / "triage_thresholds.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote triage_thresholds.csv, triage_thresholds.txt in {GOLD}")


if __name__ == "__main__":
    main()
