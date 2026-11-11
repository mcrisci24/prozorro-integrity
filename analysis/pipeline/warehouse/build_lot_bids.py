# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build MC_LOT_BIDS in PROZORRO.DEV: one row per bid on every lot, with the buyer attached.

Every question from the 5 November meeting needs the same thing: who bought, who bid, who
won, at what price. Answering each one from the 105 GB raw table would mean a 30-minute
scan per question, so this does the scan once and saves the result as a table in our DEV
schema. Everything downstream (buyer_favouritism.py, subcontract_links.py) is a cheap
query against it.

ONE ROW PER (tender, lot, bidder), with:

    tid, lot_id, event_date, method       which purchase, when, which procedure
    buyer_id, buyer_name, buyer_region,   the government body or state company running
    buyer_kind                            the purchase. An organisation, never a person:
                                          contact names are in the raw data and are
                                          deliberately not copied (project rule 8)
    cpv                                   product category of the tender's first item
    edrpou, bidder_name, amount           the bidder and its best price on this lot
    n_bidders, winner, award_amount       the lot's bidder count and its active award
    sub_details                           the bidder's own declaration about planned
                                          subcontractors, free text, often "не залучається"

Same procedures, currency and VARCHAR guard as cover_bidding.py. Window: tenders ending
after 2019-12-31, through the newest data, so the war years are in.

Read-only against BRONZE. Writes one new table, only in DEV, and refuses to overwrite it.

    py -3.12 analysis/pipeline/warehouse/build_lot_bids.py          ~40 minutes
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

import time

import snowflake.connector

TABLE = "PROZORRO.DEV.MC_LOT_BIDS_V20261105"
LO = "2019-12-31"
CREATED_MIN = "2019-01-01"

METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

# The stages are the same as cover_bidding.py up to "clean"; read that file for why each
# filter is there. What is new: the buyer fields on base, the bidder's name and
# subcontractor text on lb, the award amount on wins, and no pair self-join at the end,
# because here we want the bids themselves.
SQL = """
CREATE TABLE {table} AS
WITH base AS (
    SELECT d:id::STRING                                           AS tid,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           d:procurementMethodType::STRING                        AS method,
           d:value:currency::STRING                               AS currency,
           d:procuringEntity:identifier:id::STRING                AS buyer_id,
           d:procuringEntity:name::STRING                         AS buyer_name,
           d:procuringEntity:address:region::STRING               AS buyer_region,
           d:procuringEntity:kind::STRING                         AS buyer_kind,
           d:items[0]:classification:id::STRING                   AS cpv,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:bids                                                 AS bids,
           d:awards                                               AS awards
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{cmin}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT * FROM base
    WHERE (currency = 'UAH' OR currency IS NULL)
      AND event_date > '{lo}'::TIMESTAMP_NTZ
),
lb AS (
    SELECT s.tid,
           COALESCE(lv.value:relatedLot::STRING, '__single')   AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING        AS edrpou,
           bid.value:tenderers[0]:name::STRING                 AS bidder_name,
           bid.value:status::STRING                            AS bid_status,
           lv.value:status::STRING                             AS lot_value_status,
           TRY_TO_DOUBLE(lv.value:value:amount::STRING)        AS amount,
           NULLIF(TRIM(COALESCE(lv.value:subcontractingDetails::STRING,
                                bid.value:subcontractingDetails::STRING)), '') AS sub_details
    FROM scoped s,
         LATERAL FLATTEN(input => s.bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
clean AS (
    SELECT tid, lot_id, edrpou,
           MAX(bidder_name) AS bidder_name,
           MIN(amount)      AS amount,          -- a revised bid: keep the best price
           MAX(sub_details) AS sub_details
    FROM lb
    WHERE edrpou IS NOT NULL AND LENGTH(edrpou) >= 8
      AND COALESCE(bid_status, '')       NOT IN ('deleted', 'draft')
      AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')
    GROUP BY 1, 2, 3
),
wins AS (
    SELECT s.tid,
           COALESCE(aw.value:lotID::STRING, '__single')   AS lot_id,
           MAX(aw.value:suppliers[0]:identifier:id::STRING) AS winner,
           MAX(TRY_TO_DOUBLE(aw.value:value:amount::STRING)) AS award_amount
    FROM scoped s, LATERAL FLATTEN(input => s.awards, OUTER => TRUE) aw
    WHERE aw.value:status::STRING = 'active'
      AND aw.value:suppliers[0]:identifier:id IS NOT NULL
    GROUP BY 1, 2
)
SELECT c.tid, c.lot_id, s.event_date, s.method,
       s.buyer_id, s.buyer_name, s.buyer_region, s.buyer_kind, s.cpv,
       c.edrpou, c.bidder_name, c.amount, c.sub_details,
       COUNT(*) OVER (PARTITION BY c.tid, c.lot_id) AS n_bidders,
       w.winner, w.award_amount
FROM clean c
JOIN scoped s ON s.tid = c.tid
LEFT JOIN wins w ON w.tid = c.tid AND w.lot_id = c.lot_id
"""

# Under martial law Prozorro hides sensitive tenders by overwriting names and codes with
# zeros: 43,497 pre-invasion tenders (4.6%) and 451 since. Zeros match zeros, so a masked
# tender would pass as one giant firm or a fake subcontract link. Every analysis reads
# this view, which drops any tender with a masked buyer, bidder or winner.
VIEW = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
VIEW_SQL = f"""
CREATE VIEW IF NOT EXISTS {VIEW} AS
SELECT * FROM {TABLE}
WHERE tid NOT IN (
    SELECT tid FROM {TABLE}
    WHERE REGEXP_LIKE(COALESCE(buyer_id, ''), '^0+$')
       OR REGEXP_LIKE(COALESCE(buyer_name, ''), '^0+$')
       OR REGEXP_LIKE(edrpou, '^0+$')
       OR REGEXP_LIKE(COALESCE(winner, ''), '^0+$'))
"""

CHECK = f"""
SELECT COUNT(*), COUNT(DISTINCT tid), COUNT(DISTINCT buyer_id), COUNT(DISTINCT edrpou),
       MIN(event_date), MAX(event_date),
       COUNT_IF(winner IS NOT NULL), COUNT_IF(sub_details IS NOT NULL),
       COUNT_IF(buyer_id IS NULL)
FROM {TABLE}
"""


def main() -> None:
    sql = SQL.format(table=TABLE, methods=", ".join(f"'{m}'" for m in METHODS),
                     cmin=CREATED_MIN, lo=LO)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_lot_bids")
    try:
        cur = conn.cursor()
        # refuse to overwrite: a rerun should be a new version, not a silent replace
        cur.execute("SHOW TABLES LIKE 'MC_LOT_BIDS_V20261105' IN SCHEMA PROZORRO.DEV")
        if cur.fetchall():
            print(f"{TABLE} already exists; reusing it")
        else:
            cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
            cur.execute("ALTER SESSION SET QUERY_TAG = 'mark lot bids to DEV (reads BRONZE)'")
            t0 = time.perf_counter()
            cur.execute(sql)
            print(f"[build] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s", flush=True)
            cur.execute(f"COMMENT ON TABLE {TABLE} IS 'Mark: one row per bid per lot with "
                        f"buyer, from BRONZE_RAW_TENDERS, tenders ending after {LO}. "
                        f"See analysis/pipeline/warehouse/build_lot_bids.py'")
        cur.execute(VIEW_SQL)
        t0 = time.perf_counter()
        cur.execute(CHECK)
        r = cur.fetchone()
        print(f"[check] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s")
        labels = ["bid rows", "tenders", "buyers", "bidders", "first date", "last date",
                  "rows on a lot with a winner", "rows with subcontractor text",
                  "rows with no buyer id"]
        for lab, v in zip(labels, r):
            print(f"  {lab:<32}{v:,}" if isinstance(v, int) else f"  {lab:<32}{v}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
