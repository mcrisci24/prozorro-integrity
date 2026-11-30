# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Point-in-time bid dataset, version 1 (fixed 30-day lag; superseded once the data audit sets real availability dates): one row per priced bid on a single-lot tender with a published budget, 2022 to April 2026.

Only what a bidder could know before submitting goes into the features:

    price      bid / published budget (the bidder chooses this; the budget is public)
    tender     log budget, CPV division, procedure, buyer region and kind, month
    firm       its earlier bids and wins: overall, in this CPV division, in this region, with this buyer,
               and days since it last bid to this buyer
    buyer      earlier lots, mean bidders per lot, share of lots awarded, share where the cheapest bid lost
    market     last calendar year's median winning bid / budget and mean bidders in this CPV division

History is point-in-time with a 30-day lag (Snowflake ASOF joins on date + 30 days), so a win only counts once its
award could have been public. The actual number of bidders, the price rank and the award are kept for evaluation
only (columns prefixed eval_) and never used as inputs.

Writes PROZORRO.DEV.MC_BIDWIN_PIT_V20261129 (versioned dev table) and a lot-clustered sample to data/gold/bid/.

    py -3.12 analysis/run.py build_bid_dataset            uses the table if it exists
    py -3.12 analysis/run.py build_bid_dataset --rebuild  drops and rebuilds our own dev table
"""
from __future__ import annotations

import json
import sys as _sys
import time
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import pandas as pd  # noqa: E402

TABLE = "PROZORRO.DEV.MC_BIDWIN_PIT_V20261129"
OUT = GOLD / "bid"
SAMPLE = OUT / "bidwin_sample.csv.gz"
LAG = 30   # days before a bid, win or lot outcome counts as known

BUILD = f"""
CREATE TABLE IF NOT EXISTS {TABLE} AS
WITH a AS (   -- every bid row, for history
  SELECT tid, COALESCE(lot_id, tid) AS lot, event_date::DATE AS d, buyer_id AS b, LEFT(cpv, 2) AS cpv2,
         buyer_region AS region, edrpou, amount, winner, IFF(winner = edrpou, 1, 0) AS won
  FROM PROZORRO.DEV.MC_LOT_BIDS_LIVE WHERE edrpou IS NOT NULL AND event_date IS NOT NULL),
fd AS (SELECT edrpou, d, COUNT(*) AS nb, SUM(won) AS nw FROM a GROUP BY 1, 2),
fdc AS (SELECT edrpou, DATEADD(day, {LAG}, d) AS d_s,
               SUM(nb) OVER (PARTITION BY edrpou ORDER BY d ROWS UNBOUNDED PRECEDING) AS f_bids,
               SUM(nw) OVER (PARTITION BY edrpou ORDER BY d ROWS UNBOUNDED PRECEDING) AS f_wins FROM fd),
fbd AS (SELECT edrpou, b, d, COUNT(*) AS nb, SUM(won) AS nw FROM a GROUP BY 1, 2, 3),
fbc AS (SELECT edrpou, b, DATEADD(day, {LAG}, d) AS d_s, d AS d_last,
               SUM(nb) OVER (PARTITION BY edrpou, b ORDER BY d ROWS UNBOUNDED PRECEDING) AS fb_bids,
               SUM(nw) OVER (PARTITION BY edrpou, b ORDER BY d ROWS UNBOUNDED PRECEDING) AS fb_wins FROM fbd),
fcd AS (SELECT edrpou, cpv2, d, COUNT(*) AS nb, SUM(won) AS nw FROM a GROUP BY 1, 2, 3),
fcc AS (SELECT edrpou, cpv2, DATEADD(day, {LAG}, d) AS d_s,
               SUM(nb) OVER (PARTITION BY edrpou, cpv2 ORDER BY d ROWS UNBOUNDED PRECEDING) AS fc_bids,
               SUM(nw) OVER (PARTITION BY edrpou, cpv2 ORDER BY d ROWS UNBOUNDED PRECEDING) AS fc_wins FROM fcd),
frd AS (SELECT edrpou, region, d, COUNT(*) AS nb FROM a GROUP BY 1, 2, 3),
frc AS (SELECT edrpou, region, DATEADD(day, {LAG}, d) AS d_s,
               SUM(nb) OVER (PARTITION BY edrpou, region ORDER BY d ROWS UNBOUNDED PRECEDING) AS fr_bids FROM frd),
lt AS (   -- one row per lot
  SELECT lot, ANY_VALUE(b) AS b, MIN(d) AS d, COUNT(*) AS n_bids, MAX(IFF(winner IS NOT NULL, 1, 0)) AS awarded,
         IFF(COUNT(amount) = COUNT(*) AND COUNT(*) >= 2 AND MAX(IFF(winner IS NOT NULL, 1, 0)) = 1, 1, 0) AS priced,
         IFF(MAX(IFF(won = 1, amount, NULL)) > MIN(amount), 1, 0) AS cheapest_lost
  FROM a GROUP BY 1),
bd AS (SELECT b, d, COUNT(*) AS nl, SUM(n_bids) AS sb, SUM(awarded) AS sa, SUM(priced) AS sp,
              SUM(IFF(priced = 1, cheapest_lost, 0)) AS scl FROM lt GROUP BY 1, 2),
bc AS (SELECT b, DATEADD(day, {LAG}, d) AS d_s,
              SUM(nl) OVER (PARTITION BY b ORDER BY d ROWS UNBOUNDED PRECEDING) AS b_lots,
              SUM(sb) OVER (PARTITION BY b ORDER BY d ROWS UNBOUNDED PRECEDING) AS b_bids,
              SUM(sa) OVER (PARTITION BY b ORDER BY d ROWS UNBOUNDED PRECEDING) AS b_awarded,
              SUM(sp) OVER (PARTITION BY b ORDER BY d ROWS UNBOUNDED PRECEDING) AS b_priced,
              SUM(scl) OVER (PARTITION BY b ORDER BY d ROWS UNBOUNDED PRECEDING) AS b_cheapest_lost FROM bd),
one AS (SELECT tid FROM a GROUP BY tid HAVING COUNT(DISTINCT lot) = 1),
bud AS (SELECT TENDER_HASH_ID AS tid, VALUE_AMOUNT AS budget, PROCUREMENT_METHOD_TYPE AS method
        FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS WHERE VALUE_AMOUNT > 0),
t AS (    -- the target bids
  SELECT a.tid, a.lot, a.d, YEAR(a.d) AS y, MONTH(a.d) AS m, a.b, a.cpv2, a.region, a.edrpou, a.amount, bud.budget,
         bud.method, a.amount / bud.budget AS ratio, a.won, a.winner
  FROM a JOIN one ON one.tid = a.tid JOIN bud ON bud.tid = a.tid
  WHERE a.amount IS NOT NULL AND a.amount / bud.budget BETWEEN 0.05 AND 1.2 AND a.d >= '2022-01-01'),
lotev AS (SELECT t.lot, COUNT(*) AS eval_n_bids, MIN(t.amount) AS mn, MAX(IFF(t.won = 1, t.ratio, NULL)) AS win_ratio,
                 MAX(IFF(t.winner IS NOT NULL, 1, 0)) AS eval_awarded
          FROM t GROUP BY 1),
mk AS (SELECT t.cpv2, t.y + 1 AS y_apply, MEDIAN(lotev.win_ratio) AS mk_win_ratio, AVG(lotev.eval_n_bids) AS mk_bidders,
              COUNT(DISTINCT t.lot) AS mk_lots
       FROM t JOIN lotev ON lotev.lot = t.lot GROUP BY 1, 2),
kind AS (SELECT buyer_id AS b, ANY_VALUE(buyer_kind) AS buyer_kind FROM PROZORRO.DEV.MC_LOT_BIDS_LIVE GROUP BY 1)
SELECT t.tid, t.lot, t.d, t.y, t.m, t.b, t.cpv2, t.region, kind.buyer_kind, t.method, t.edrpou, t.amount, t.budget, t.ratio,
       t.won,
       COALESCE(fdc.f_bids, 0) AS f_bids, COALESCE(fdc.f_wins, 0) AS f_wins,
       COALESCE(fbc.fb_bids, 0) AS fb_bids, COALESCE(fbc.fb_wins, 0) AS fb_wins,
       DATEDIFF(day, fbc.d_last, t.d) AS fb_days_since,
       COALESCE(fcc.fc_bids, 0) AS fc_bids, COALESCE(fcc.fc_wins, 0) AS fc_wins,
       COALESCE(frc.fr_bids, 0) AS fr_bids,
       COALESCE(bc.b_lots, 0) AS b_lots, bc.b_bids / NULLIF(bc.b_lots, 0) AS b_mean_bidders,
       bc.b_awarded / NULLIF(bc.b_lots, 0) AS b_award_rate, bc.b_cheapest_lost / NULLIF(bc.b_priced, 0) AS b_cheapest_lost_rate,
       mk.mk_win_ratio, mk.mk_bidders, mk.mk_lots,
       lotev.eval_n_bids, lotev.eval_awarded, IFF(t.amount = lotev.mn, 1, 0) AS eval_cheapest
FROM t
JOIN lotev ON lotev.lot = t.lot
LEFT JOIN kind ON kind.b = t.b
LEFT JOIN mk ON mk.cpv2 = t.cpv2 AND mk.y_apply = t.y
ASOF JOIN fdc MATCH_CONDITION (t.d >= fdc.d_s) ON t.edrpou = fdc.edrpou
ASOF JOIN fbc MATCH_CONDITION (t.d >= fbc.d_s) ON t.edrpou = fbc.edrpou AND t.b = fbc.b
ASOF JOIN fcc MATCH_CONDITION (t.d >= fcc.d_s) ON t.edrpou = fcc.edrpou AND t.cpv2 = fcc.cpv2
ASOF JOIN frc MATCH_CONDITION (t.d >= frc.d_s) ON t.edrpou = frc.edrpou AND t.region = frc.region
ASOF JOIN bc MATCH_CONDITION (t.d >= bc.d_s) ON t.b = bc.b
"""

COLS = ("tid, lot, d, y, m, b, cpv2, region, buyer_kind, method, edrpou, amount, budget, ratio, won, f_bids, f_wins, fb_bids, "
        "fb_wins, fb_days_since, fc_bids, fc_wins, fr_bids, b_lots, b_mean_bidders, b_award_rate, b_cheapest_lost_rate, "
        "mk_win_ratio, mk_bidders, mk_lots, eval_n_bids, eval_awarded, eval_cheapest")


def main() -> None:
    import snowflake.connector
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 2400")
    log = []

    def run(step, q):
        t0 = time.time(); cur.execute(q)
        log.append({"step": step, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1)}); print(json.dumps(log[-1]))

    if "--rebuild" in _sys.argv:
        run("drop own table", f"DROP TABLE IF EXISTS {TABLE}")
    run("build", BUILD)
    run("counts", f"SELECT y, COUNT(*), COUNT(DISTINCT lot), AVG(won) FROM {TABLE} GROUP BY 1 ORDER BY 1")
    counts = cur.fetchall()
    for r in counts:
        print(f"  {r[0]}: {r[1]:,} bids, {r[2]:,} lots, win share {float(r[3]):.3f}")
    # lot-clustered sample: 40% of lots in 2022-2025, every lot in 2026 (the extra out-of-time check)
    t0 = time.time()
    cur.execute(f"SELECT {COLS} FROM {TABLE} WHERE y = 2026 OR MOD(ABS(HASH(lot)), 100) < 40")
    df = pd.concat(list(cur.fetch_pandas_batches()), ignore_index=True)
    df.columns = [c.lower() for c in df.columns]
    log.append({"step": "sample", "qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(df)})
    print(json.dumps(log[-1]))
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(SAMPLE, index=False, compression="gzip")
    with (OUT / "build_log.jsonl").open("a", encoding="utf-8") as f:
        for r in log:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {SAMPLE} ({len(df):,} rows)")


if __name__ == "__main__":
    main()
