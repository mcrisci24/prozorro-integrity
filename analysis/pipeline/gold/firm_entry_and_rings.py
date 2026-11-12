# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Two of the professor's shadow-bidding questions that need the warehouse.

From the 2026-09 meeting transcript, on shadow bidding:

  "I wonder if these other companies actually exist as legal entities ... if a company
   registered two months before the contract, or a month before, or a week before, we could
   see that, and that would indicate more likelihood of shadowing."

  "These shadow bidders are going to use the same companies over and over again ... if you've
   seen the same companies constantly, like the same ring of companies always submitting bids
   together ... now it could be because they're fierce competitors, but it could also be
   because they're colluding."

The registry side of both is already on disk (`edr_entities.csv`, 2.02M firms with a
registration date; `edr_owners.csv`, 6.26M owner records). What is missing is two things only
the warehouse has:

  1. **first_bid**, the earliest in-scope lot-bid date per firm, so registration date can be
     compared against market entry rather than against a fixed window boundary;
  2. **recurring co-bidding pairs**, so "the same ring over and over" can be joined to the
     ownership data locally and tested for shared owners.

Scope and filters replicate the pipeline exactly, as audited in `exact_screen_cheap.py`:
competitive methods, UAH or null currency, bid and lotValue status not deleted/draft, one row
per (tender, lot, firm) keeping the last bid, event_date in (2019-12-31, 2022-12-31].

Output is capped. Pairs are returned only at >= {MIN_SHARED} shared lots, which is the
pipeline's own "recurrent partner" threshold, and the row count at lower thresholds is returned
as an aggregate so the exclusion is visible rather than silent.

Read-only. Aggregates in-warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD, SILVER  # noqa: E402


import time
from pathlib import Path

import pandas as pd
import snowflake.connector

# This script writes into two different layers, which is worth being explicit about.
#
# firm_entry_dates is SILVER: one row per firm, first and last bid, derived from one
# source with no join and no analytical judgement. It is a conformed description of
# an entity, which is exactly what silver means.
#
# cobid_rings is GOLD: one row per PAIR of firms, which only exists because we
# decided that meeting three or more times constitutes a relationship. That is a
# research decision baked into the data, so it belongs in gold.
OUT_FIRMS = SILVER / "firm_entry_dates.csv"
OUT_PAIRS = GOLD / "cobid_rings.csv"

# THE OBSERVATION WINDOW, and why these exact dates.
#
# LO and T bracket the tenders we count. December 2019 to December 2022 is the window
# where Prozorro coverage is complete and consistent, and crucially it ENDS before the
# AMCU decisions we later try to predict (2023 onward). That separation is what makes
# the forecasting model in studies/6_models/ honest: when these firms were bidding, the
# decision we are predicting did not exist yet.
T = "2022-12-31"        # last tender we look at
LO = "2019-12-31"       # first tender we look at

# CREATED_MIN/MAX is a WIDER net on dateCreated, deliberately. A tender created in
# mid-2019 can still have its bidding period end inside our window, and one created
# in late 2022 can run into 2023. Filtering dateCreated tightly would silently drop
# those. We cast wide here and then filter precisely on event_date in `scoped`.
CREATED_MIN = "2019-01-01"
CREATED_MAX = "2023-07-01"

# How many times two firms must meet before we call it a pattern. Two firms bidding
# on the same lot once is a coincidence; three times starts to be a relationship.
# This is the threshold the original pipeline used (n_partners_3plus) and keeping it
# means our pair counts are comparable to Matt's.
MIN_SHARED = 3

# Procurement methods we count. This is every competitive method in Prozorro. We are
# explicit rather than using "not in (...)" because the platform adds new method types
# over time and we would rather a new one be missing and noticed than silently
# included and quietly change the numbers.
METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

# ---------------------------------------------------------------------------------
# THE QUERY. Read it from the bottom up: `clean` is what we actually want, and
# everything above it is getting there safely.
#
#   base    one row per tender, newest version only, competitive methods, in window
#   scoped  narrowed to UAH and to the exact date window
#   lb      exploded to one row per (tender, lot, bidder)
#   clean   deduplicated and stripped of deleted/draft junk
#
# THE SINGLE MOST IMPORTANT LINE is the IFF(TYPEOF(data) = 'VARCHAR', ...) in `base`.
# 48.3% of BRONZE_RAW_TENDERS stores its payload as a JSON STRING rather than a
# VARIANT. A path expression like d:id against a VARCHAR returns NULL. It does not
# error, it does not warn, it just returns nothing. Without that guard this query
# silently reads 56.8% of the data and every number downstream is wrong in a way
# nothing would catch. If you write a new query against BRONZE, copy that line first.
# ---------------------------------------------------------------------------------
BASE = """
WITH base AS (
    SELECT d:id::STRING AS tid,
           -- When did this tender actually happen? Prefer the bidding deadline,
           -- fall back to the auction start, then to creation. Roughly 1 in 20
           -- tenders is missing the first of these.
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           d:value:currency::STRING                               AS currency,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:bids                                                 AS bids
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{cmin}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{cmax}'::TIMESTAMP_NTZ
    -- BRONZE keeps every REVISION of a tender, so the same tender id appears many
    -- times as it is amended. Without this we would count the same bid repeatedly.
    -- Keep only the most recently modified version of each tender id.
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT tid, event_date, bids FROM base
    -- Hryvnia only. A handful of tenders are denominated in EUR or USD and mixing
    -- currencies would make every value comparison meaningless. NULL is kept because
    -- it overwhelmingly means UAH rather than a missing foreign currency.
    WHERE (currency = 'UAH' OR currency IS NULL)
      AND event_date >  '{lo}'::TIMESTAMP_NTZ
      AND event_date <= '{T}'::TIMESTAMP_NTZ
),
lb AS (
    SELECT s.tid, s.event_date,
           -- A tender is split into lots and firms bid per lot, so the lot is the
           -- real unit of competition, not the tender. Small tenders have no lots
           -- at all, hence the '__single' placeholder so they still get counted.
           COALESCE(lv.value:relatedLot::STRING, '__single')  AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING       AS edrpou,
           bid.value:status::STRING                           AS bid_status,
           lv.value:status::STRING                            AS lot_value_status
    FROM scoped s,
         LATERAL FLATTEN(input => s.bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
clean AS (
    SELECT DISTINCT tid, lot_id, edrpou, event_date
    FROM lb
    -- 8 digits is an EDRPOU (a company), 10 is an RNOKPP (a sole trader). Both are
    -- kept; anything shorter is malformed and there is a small amount of it.
    WHERE edrpou IS NOT NULL AND LENGTH(edrpou) >= 8
      -- Withdrawn and never-submitted bids are still in the payload. Counting them
      -- would manufacture co-bidding relationships that never happened.
      AND COALESCE(bid_status, '')       NOT IN ('deleted', 'draft')
      AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')
)
"""

SQL_FIRMS = BASE + """
SELECT edrpou,
       MIN(event_date)::DATE  AS first_bid,
       MAX(event_date)::DATE  AS last_bid,
       COUNT(*)               AS n_lotbids,
       COUNT(DISTINCT tid)    AS n_tenders
FROM clean GROUP BY edrpou HAVING COUNT(*) >= 3
"""

SQL_PAIRS = BASE + """
, pairs AS (
    SELECT a.edrpou AS firm_a, b.edrpou AS firm_b,
           COUNT(*) AS n_shared_lots,
           MIN(a.event_date)::DATE AS first_together
    FROM clean a JOIN clean b
      ON a.tid = b.tid AND a.lot_id = b.lot_id AND a.edrpou < b.edrpou
    GROUP BY 1, 2
)
SELECT 'PAIR' AS kind, firm_a, firm_b, n_shared_lots, first_together
FROM pairs WHERE n_shared_lots >= {min_shared}
UNION ALL
SELECT 'SUMMARY', TO_CHAR(COUNT(*)), TO_CHAR(COUNT_IF(n_shared_lots >= 2)),
       COUNT_IF(n_shared_lots >= {min_shared}), NULL
FROM pairs
"""


def run(sql: str, tag: str, cols: list[str]) -> pd.DataFrame:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_entry_rings")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
        cur.execute(f"ALTER SESSION SET QUERY_TAG = '{tag}'")
        t0 = time.perf_counter()
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"[{tag}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
              flush=True)
    finally:
        conn.close()
    return pd.DataFrame(rows, columns=cols)


def main() -> None:
    fmt = dict(methods=",".join("'" + m + "'" for m in METHODS),
               cmin=CREATED_MIN, cmax=CREATED_MAX, lo=LO, T=T, min_shared=MIN_SHARED)

    df = run(SQL_FIRMS.format(**fmt), "mark firm entry dates (read-only)",
             ["edrpou", "first_bid", "last_bid", "n_lotbids", "n_tenders"])
    df.to_csv(OUT_FIRMS, index=False)
    print(f"firms with >= 3 lot-bids in the window : {len(df):,}")
    print(f"wrote {OUT_FIRMS.name}", flush=True)

    dp = run(SQL_PAIRS.format(**fmt), "mark recurring co-bid rings (read-only)",
             ["kind", "firm_a", "firm_b", "n_shared_lots", "first_together"])
    summ = dp[dp["kind"] == "SUMMARY"]
    if len(summ):
        s = summ.iloc[0]
        print(f"\nco-bidding pairs, any shared lot : {int(s['firm_a']):,}")
        print(f"  sharing 2+ lots                : {int(s['firm_b']):,}")
        print(f"  sharing {MIN_SHARED}+ lots (returned)      : {int(s['n_shared_lots']):,}")
    pairs = dp[dp["kind"] == "PAIR"].drop(columns=["kind"])
    pairs.to_csv(OUT_PAIRS, index=False)
    print(f"wrote {OUT_PAIRS.name}  ({len(pairs):,} rings)")


if __name__ == "__main__":
    main()
