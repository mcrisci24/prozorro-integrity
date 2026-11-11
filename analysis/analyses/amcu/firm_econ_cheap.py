# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""R9, the economic outcome, restricted to single-lot tenders so it fits an X-Small warehouse.

The paper ranks firms but never shows the ranking has a price consequence. The direct test is
whether high-scoring firms win at prices closer to - or above - the buyer's own estimate.

`firm_econ_query.py` does this faithfully: it flattens `d:lots` for the per-lot estimate and
`d:items` for the CPV, and joins both to the flattened bids. That is the shape that ran 80 minutes
without finishing on this warehouse (see `C1` section 13 for why every bronze scan is expensive).

This version buys tractability with one stated restriction: **single-lot tenders only**, where
`ARRAY_SIZE(d:lots) <= 1`. For those, the tender-level `d:value:amount` *is* the lot estimate and
the bid's own `value:amount` is the bid, so no lots flatten and no lotValues flatten are needed -
one flatten of `d:bids` and nothing else.

What the restriction costs:
  * multi-lot tenders are dropped, and they are systematically larger and more likely to be
    aboveThreshold, so the result speaks to the small-and-medium end of the market;
  * `n_bids` here counts single-lot tenders, not lot-bids, so it is NOT the paper's screen. Firms
    are therefore selected on >= 3 single-lot bids in the window, a different population from the
    60,993. Stated as such, not presented as a replication.
  * CPV is dropped, so the decile-1 sector question is not answered here.

What it preserves: the price measure itself. `rel_to_estimate = bid amount / buyer estimate` with
the pipeline's own plausibility filter (UAH, ratio in [0.05, 3.0]), the winner taken from
`d:awards` by `bid_id`, and the same event-date window.

Read-only. Aggregates in-warehouse to one row per firm; explicit column list; timeout set; query
id and duration logged.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import time
from pathlib import Path

import pandas as pd
import snowflake.connector

HERE = AMCU
OUT = HERE / "firm_econ_single_lot.csv"
T = "2022-12-31"
LO = "2019-12-31"
CREATED_MIN = "2019-01-01"
CREATED_MAX = "2023-07-01"
MIN_BIDS = 3

METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

SQL = """
WITH base AS (
    SELECT d:id::STRING AS tid,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           TRY_TO_DOUBLE(d:value:amount::STRING)                  AS lot_value,
           d:procuringEntity:identifier:id::STRING                AS buyer,
           d:procurementMethodType::STRING                        AS method,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:bids                                                 AS bids,
           d:awards                                               AS awards
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND COALESCE(ARRAY_SIZE(d:lots), 0) <= 1
      AND (d:value:currency::STRING = 'UAH' OR d:value:currency IS NULL)
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{cmin}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{cmax}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT * FROM base
    WHERE event_date > '{lo}'::TIMESTAMP_NTZ AND event_date <= '{T}'::TIMESTAMP_NTZ
),
aw AS (
    SELECT s.tid, a.value:bid_id::STRING AS bid_id,
           MAX(IFF(a.value:status::STRING = 'active', 1, 0))       AS won,
           MAX(IFF(a.value:status::STRING = 'unsuccessful', 1, 0)) AS disqualified
    FROM scoped s, LATERAL FLATTEN(input => s.awards) a
    WHERE a.value:bid_id IS NOT NULL
    GROUP BY 1, 2
),
b AS (
    SELECT s.tid, s.lot_value, s.buyer, s.method, s.event_date,
           bid.value:id::STRING                           AS bid_id,
           bid.value:tenderers[0]:identifier:id::STRING   AS edrpou,
           TRY_TO_DOUBLE(bid.value:value:amount::STRING)  AS amount_raw,
           COALESCE(bid.value:value:currency::STRING, 'UAH') AS ccy,
           bid.value:status::STRING                       AS bid_status
    FROM scoped s, LATERAL FLATTEN(input => s.bids) bid
    WHERE bid.value:tenderers[0]:identifier:id IS NOT NULL
      AND COALESCE(bid.value:status::STRING, '') NOT IN ('deleted', 'draft')
),
j AS (
    SELECT b.tid, b.edrpou, b.buyer, b.method, b.event_date, b.lot_value,
           CASE WHEN b.amount_raw > 0 AND b.ccy = 'UAH'
                 AND (b.lot_value IS NULL OR b.lot_value <= 0
                      OR b.amount_raw / b.lot_value BETWEEN 0.05 AND 3.0)
                THEN b.amount_raw END                       AS amount,
           COALESCE(aw.won, 0)          AS won,
           COALESCE(aw.disqualified, 0) AS disqualified
    FROM b LEFT JOIN aw ON aw.tid = b.tid AND aw.bid_id = b.bid_id
    QUALIFY ROW_NUMBER() OVER (PARTITION BY b.tid, b.edrpou
                               ORDER BY b.amount_raw DESC NULLS LAST) = 1
),
jn AS (
    SELECT j.*,
           COUNT(*) OVER (PARTITION BY tid)       AS n_bidders,
           amount / NULLIF(lot_value, 0)          AS rel_to_estimate
    FROM j
),
per_buyer AS (SELECT edrpou, buyer, COUNT(*) AS n FROM jn GROUP BY 1, 2),
shares    AS (SELECT edrpou, n / SUM(n) OVER (PARTITION BY edrpou) AS s FROM per_buyer),
conc      AS (SELECT edrpou, SUM(s * s) AS buyer_hhi, MAX(s) AS top_buyer_share
              FROM shares GROUP BY edrpou),
agg AS (
    SELECT edrpou,
           COUNT(*)                                        AS n_bids,
           COUNT(DISTINCT buyer)                           AS n_buyers,
           SUM(won)                                        AS n_wins,
           AVG(won)                                        AS win_rate,
           AVG(disqualified)                               AS dq_rate,
           AVG(n_bidders)                                  AS mean_bidders,
           AVG(IFF(n_bidders = 1, 1, 0))                   AS share_single_bid,
           MEDIAN(rel_to_estimate)                         AS med_rel_all,
           MEDIAN(IFF(won = 1, rel_to_estimate, NULL))     AS med_rel_won,
           AVG(IFF(won = 1, rel_to_estimate, NULL))        AS mean_rel_won,
           COUNT(IFF(won = 1, rel_to_estimate, NULL))      AS n_won_priced,
           MEDIAN(lot_value)                               AS med_lot_value,
           SUM(IFF(won = 1, amount, 0))                    AS won_value
    FROM jn GROUP BY edrpou
)
SELECT a.edrpou, a.n_bids, a.n_buyers, a.n_wins, a.win_rate, a.dq_rate,
       a.mean_bidders, a.share_single_bid, a.med_rel_all, a.med_rel_won,
       a.mean_rel_won, a.n_won_priced, a.med_lot_value, a.won_value,
       c.buyer_hhi, c.top_buyer_share
FROM agg a LEFT JOIN conc c ON c.edrpou = a.edrpou
WHERE a.n_bids >= {min_bids}
"""


def main() -> None:
    sql = SQL.format(methods=",".join("'" + m + "'" for m in METHODS),
                     cmin=CREATED_MIN, cmax=CREATED_MAX, lo=LO, T=T, min_bids=MIN_BIDS)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_econ_single_lot")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
        cur.execute("ALTER SESSION SET QUERY_TAG = "
                    "'mark cartel R9 single-lot price outcome (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        cols = [c[0].lower() for c in cur.description]
        rows = cur.fetchall()
        print(f"[R9 single-lot] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}", flush=True)
    finally:
        conn.close()

    df = pd.DataFrame(rows, columns=cols)
    df.to_csv(OUT, index=False)
    print(f"firms with >= {MIN_BIDS} single-lot bids in ({LO}, {T}] : {len(df):,}")
    print("(not the paper's 60,993 - that screen counts lot-bids on all tenders)")
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
