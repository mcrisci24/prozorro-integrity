# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Test for proxy competition: are commonly-owned firms staging the bidding?

The question is whether a group sets up a second company so a lot has two bidders on
paper and one real one. That pattern has a signature the data can see, and it is different
from ordinary co-bidding:

  1. ASYMMETRY. Over the lots the pair both bid on, one firm wins almost all of them and
     the other wins almost none. Genuine rivals of similar capability split the wins.
  2. THINNESS. Those lots have few bidders, often exactly the two of them, because the
     point of the second bid is to satisfy a minimum-bidder rule.
  3. PRICE COVER. The loser's bid sits above the winner's by a consistent margin rather
     than varying the way competitive bids do.

None of the three proves anything alone. A small firm that always loses to a big one is
ordinary. Two bidders on a lot is ordinary. What is not ordinary is all three together in
a pair that also shares an owner, and the point of this script is to measure how much more
often that combination occurs among commonly-owned pairs than among everyone else.

The query returns one row per pair of firms that bid on three or more of the same lots,
with the win split, the bidder counts on the shared lots, and the median bid-amount ratio
between the two. Scope and filters are identical to firm_entry_and_rings.py so the output
joins straight onto cobid_rings.csv.

Read-only. Aggregated in-warehouse; nothing bulk comes back.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402


import time
from pathlib import Path

import pandas as pd
import snowflake.connector

# Same window and same thresholds as firm_entry_and_rings.py, deliberately, so the
# two output tables join pair-for-pair. If you change one, change both or the merge
# in the model silently loses rows.
LO = "2019-12-31"
T = "2022-12-31"
CREATED_MIN = "2019-01-01"   # wider than the window on purpose; see firm_entry_and_rings
CREATED_MAX = "2023-07-01"
MIN_SHARED = 3

METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

# ---------------------------------------------------------------------------------
# WHAT THIS QUERY IS LOOKING FOR
#
# Cover bidding is when a firm enters a tender it has no intention of winning, to make
# the auction look contested so its partner's price stands up. You cannot observe
# intent, but you can observe its fingerprints, and this query computes them:
#
#   wins_a / wins_b         if one firm takes EVERY win across many shared lots and
#                           the other takes none, that is not two rivals competing
#   n_lots_just_two         how often these two were the ONLY bidders. A pair that is
#                           repeatedly alone together is choosing to meet
#   med_amount_ratio        the price gap. A cover bid is priced to lose, so a
#                           consistent large ratio is the signature
#   mean_bidders            how crowded their lots usually are, as context
#
# THE STAGES, read bottom up:
#   base    one row per tender, newest revision only, competitive methods, in window
#   scoped  narrowed to UAH and the exact date window
#   lb      exploded to one row per (tender, lot, bidder) with that bidder's price
#   clean   deduplicated, deleted/draft bids removed
#   wins    who actually won each lot, from the awards array
#   lot     per lot: how many bidders, and the winner
#   pairs   self-join of clean to itself: every pair of firms that met on a lot
#
# THE VARCHAR GUARD IS NOT OPTIONAL. 48.3% of BRONZE_RAW_TENDERS stores the payload as
# a JSON string, and a path expression against a VARCHAR returns NULL silently. A
# query written without the IFF below reads just over half the table and reports it
# as the whole thing, with no error anywhere.
# ---------------------------------------------------------------------------------
SQL = """
WITH base AS (
    SELECT d:id::STRING AS tid,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           d:value:currency::STRING                               AS currency,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:bids                                                 AS bids,
           d:awards                                               AS awards
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{cmin}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{cmax}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT tid, event_date, bids, awards FROM base
    WHERE (currency = 'UAH' OR currency IS NULL)
      AND event_date >  '{lo}'::TIMESTAMP_NTZ
      AND event_date <= '{T}'::TIMESTAMP_NTZ
),
lb AS (
    SELECT s.tid, s.event_date,
           COALESCE(lv.value:relatedLot::STRING, '__single')   AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING        AS edrpou,
           bid.value:status::STRING                            AS bid_status,
           lv.value:status::STRING                             AS lot_value_status,
           -- the price this firm bid for this lot, which is what makes the
           -- price-gap test possible later
           TRY_TO_DOUBLE(lv.value:value:amount::STRING)        AS amount
    FROM scoped s,
         LATERAL FLATTEN(input => s.bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
clean AS (
    -- MIN(amount) collapses the case where a firm revised its bid on one lot: we
    -- take its best (lowest) price, which is the one that competed.
    SELECT tid, lot_id, edrpou, event_date, MIN(amount) AS amount
    FROM lb
    WHERE edrpou IS NOT NULL AND LENGTH(edrpou) >= 8
      AND COALESCE(bid_status, '')       NOT IN ('deleted', 'draft')
      AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')
    GROUP BY 1, 2, 3, 4
),
wins AS (
    SELECT s.tid,
           COALESCE(aw.value:lotID::STRING, '__single')             AS lot_id,
           aw.value:suppliers[0]:identifier:id::STRING              AS winner
    FROM scoped s, LATERAL FLATTEN(input => s.awards, OUTER => TRUE) aw
    -- Only 'active' awards. Cancelled and pending awards are still in the payload
    -- and counting them would credit wins to firms that never got the contract.
    WHERE aw.value:status::STRING = 'active'
      AND aw.value:suppliers[0]:identifier:id IS NOT NULL
),
lot AS (
    SELECT c.tid, c.lot_id, COUNT(DISTINCT c.edrpou) AS n_bidders,
           MAX(w.winner) AS winner
    -- LEFT join: plenty of lots were cancelled and have no winner at all. We still
    -- want them counted as a meeting between the two firms, just with no win.
    FROM clean c LEFT JOIN wins w ON c.tid = w.tid AND c.lot_id = w.lot_id
    GROUP BY 1, 2
),
pairs AS (
    SELECT a.edrpou AS firm_a, b.edrpou AS firm_b,
           COUNT(*)                                             AS n_shared,
           COUNT_IF(l.winner = a.edrpou)                        AS wins_a,
           COUNT_IF(l.winner = b.edrpou)                        AS wins_b,
           COUNT_IF(l.winner IS NOT NULL
                    AND l.winner <> a.edrpou
                    AND l.winner <> b.edrpou)                   AS wins_other,
           -- the headline one. Commonly-owned pairs are the only two bidders on a
           -- median 60% of their shared lots, against 15.4% for ordinary pairs.
           COUNT_IF(l.n_bidders = 2)                            AS n_lots_just_two,
           AVG(l.n_bidders)                                     AS mean_bidders,
           -- Bigger over smaller, so the ratio is always >= 1 regardless of which
           -- firm bid higher. MEDIAN not AVG because a single absurd ratio would
           -- drag a mean to nonsense, and there are some: the raw max is 5.5 million.
           -- Null when either side has no price, which is about two thirds of pairs,
           -- and that missingness has to be handled explicitly downstream.
           MEDIAN(CASE WHEN a.amount > 0 AND b.amount > 0
                       THEN GREATEST(a.amount, b.amount) / LEAST(a.amount, b.amount)
                  END)                                          AS med_amount_ratio
    FROM clean a
    -- The self-join that turns bidders into pairs. a.edrpou < b.edrpou does two
    -- jobs: stops a firm pairing with itself, and yields each pair exactly once
    -- rather than twice in both orders.
    JOIN clean b ON a.tid = b.tid AND a.lot_id = b.lot_id AND a.edrpou < b.edrpou
    JOIN lot    l ON l.tid = a.tid AND l.lot_id = a.lot_id
    GROUP BY 1, 2
)
SELECT firm_a, firm_b, n_shared, wins_a, wins_b, wins_other,
       n_lots_just_two, mean_bidders, med_amount_ratio
FROM pairs
WHERE n_shared >= {min_shared}
"""

COLS = ["firm_a", "firm_b", "n_shared", "wins_a", "wins_b", "wins_other",
        "n_lots_just_two", "mean_bidders", "med_amount_ratio"]


def main() -> None:
    sql = SQL.format(methods=", ".join(f"'{m}'" for m in METHODS),
                     cmin=CREATED_MIN, cmax=CREATED_MAX, lo=LO, T=T,
                     min_shared=MIN_SHARED)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_cover_bidding")
    try:
        cur = conn.cursor()
        # Three hours. This scans the whole 105 GB raw table and took 1,803s last
        # time; the default timeout would kill it partway through.
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
        # Tagged so this query is identifiable in Snowflake's history. It is a
        # shared warehouse and somebody looking at a spike in credits should be able
        # to see whose query it was and that it only read.
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark cover bidding (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"[cover bidding] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}", flush=True)
    finally:
        conn.close()

    d = pd.DataFrame(rows, columns=COLS)
    for c in ("n_shared", "wins_a", "wins_b", "wins_other", "n_lots_just_two"):
        d[c] = pd.to_numeric(d[c])
    for c in ("mean_bidders", "med_amount_ratio"):
        d[c] = pd.to_numeric(d[c], errors="coerce")

    d["wins_pair"] = d["wins_a"] + d["wins_b"]
    # Asymmetry over the lots the pair actually won between them. 1.0 means one firm took
    # every one of them; 0.0 means they split evenly. Undefined when the pair never won.
    d["asymmetry"] = (d[["wins_a", "wins_b"]].max(axis=1)
                      - d[["wins_a", "wins_b"]].min(axis=1)) / d["wins_pair"].replace(0, pd.NA)
    d["share_just_two"] = d["n_lots_just_two"] / d["n_shared"]
    d.to_csv(GOLD / "cover_bidding_pairs.csv", index=False)

    print(f"\npairs: {len(d):,}")
    print(f"  pair won at least one shared lot : {int((d['wins_pair'] > 0).sum()):,}")
    w = d[d["wins_pair"] >= 3]
    print(f"  pair won 3+ shared lots          : {len(w):,}")
    print(f"    of those, fully one-sided      : {int((w['asymmetry'] == 1).sum()):,} "
          f"({(w['asymmetry'] == 1).mean() * 100:.1f}%)")
    print(f"  median share of shared lots with exactly two bidders: "
          f"{d['share_just_two'].median():.3f}")
    print(f"  median bid-amount ratio between the two: "
          f"{d['med_amount_ratio'].median():.3f}")
    print("\nwrote cover_bidding_pairs.csv")
    print("Join this onto cobid_rings.csv and the 188 shared-owner pairs to ask whether")
    print("commonly-owned pairs are more one-sided than everyone else.")


if __name__ == "__main__":
    main()
