# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Two open questions in one warehouse scan: the decile-1 anomaly, and R9's economic outcome.

**Decile-1 anomaly** (`docs/cartel/C2_ownership_validation.md`, "what this does not establish").
Shared-owner pair density is elevated in the LOWEST score decile in every model, 192-278 per
1,000 against a bottom-five mean near 135. Two explanations were tested and rejected: dormant
shells (those firms are older at first award, median 10 won lots) and holding groups (their
shared-owner clusters are smaller than the top decile's). `M1c_cri`'s decile 1 exceeds its own
top decile, so it looks like a property of the low-score population rather than of any model.
The remaining candidates are sectoral and buyer-side: decile 1 may be concentrated in a few CPV
divisions, or bidding to a handful of buyers, either of which would raise owner overlap for
reasons unrelated to coordination.

**R9**: the paper ranks firms but never shows the ranking corresponds to anything the public
pays for. The natural outcome is the winning price relative to the buyer's own estimate. If
top-decile firms win closer to - or above - the estimate, the ranking is picking up something
with a price consequence. If they do not, that is a real limit on the paper's claim and belongs
in the text.

Both need the same firm-level aggregates over the same window, so they share one scan.

Grain and filters replicate the pipeline exactly (see `exact_screen_query.py` for the audit of
each one): competitive methods, dateCreated in [2016-01-01, 2026-09-22), UAH or null currency,
bid and lotValue status not deleted/draft, one row per (tender, lot, firm) keeping the last bid,
event_date in (2019-12-31, 2022-12-31], and the >= 3 lot-bid screen.

Aggregated in-warehouse to one row per firm. Explicit column list, statement timeout set, query
id and duration logged. Returns about 61,000 firm rows - the pipeline's own analysis grain, not
bid rows.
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
OUT = HERE / "firm_econ_window.csv"
T = "2022-12-31"
LO = "2019-12-31"
DATE_MIN = "2016-01-01"
DATE_MAX = "2026-09-22"
MIN_BIDS = 3

METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

SQL = """
WITH normalized AS (
    SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
    FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS
    WHERE data IS NOT NULL
),
base AS (
    SELECT d:id::STRING                                 AS tid,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING) AS date_modified,
           d
    FROM normalized
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{date_min}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{date_max}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
items AS (
    SELECT b.tid,
           COALESCE(i.value:relatedLot::STRING, '__any') AS related_lot,
           MIN(i.value:classification:id::STRING)        AS cpv
    FROM base b, LATERAL FLATTEN(input => b.d:items) i
    GROUP BY 1, 2
),
lots AS (
    SELECT b.tid,
           COALESCE(l.value:id::STRING, '__single')  AS lot_id,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(b.d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(l.value:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(b.d:dateCreated::STRING))  AS event_date,
           b.d:value:currency::STRING                AS currency,
           b.d:procuringEntity:identifier:id::STRING AS buyer,
           b.d:procurementMethodType::STRING         AS method,
           COALESCE(TRY_TO_DOUBLE(l.value:value:amount::STRING),
                    TRY_TO_DOUBLE(b.d:value:amount::STRING))        AS lot_value
    FROM base b, LATERAL FLATTEN(input => b.d:lots, OUTER => TRUE) l
),
lots_cpv AS (
    SELECT l.*, LEFT(COALESCE(il.cpv, ia.cpv), 2) AS cpv2
    FROM lots l
    LEFT JOIN items il ON il.tid = l.tid AND il.related_lot = l.lot_id
    LEFT JOIN items ia ON ia.tid = l.tid AND ia.related_lot = '__any'
),
raw_bids AS (
    SELECT b.tid,
           COALESCE(lv.value:relatedLot::STRING, '__single')   AS lot_id,
           bid.value:id::STRING                                AS bid_id,
           bid.value:tenderers[0]:identifier:id::STRING        AS edrpou,
           bid.value:status::STRING                            AS bid_status,
           lv.value:status::STRING                             AS lot_value_status,
           TRY_TO_TIMESTAMP_NTZ(bid.value:date::STRING)        AS bid_date,
           COALESCE(TRY_TO_DOUBLE(lv.value:value:amount::STRING),
                    TRY_TO_DOUBLE(bid.value:value:amount::STRING))      AS amount,
           COALESCE(lv.value:value:currency::STRING,
                    bid.value:value:currency::STRING)                   AS bid_currency
    FROM base b,
         LATERAL FLATTEN(input => b.d:bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
awards AS (
    SELECT b.tid,
           COALESCE(a.value:lotID::STRING, '__single') AS lot_id,
           a.value:bid_id::STRING                      AS bid_id,
           MAX(IFF(a.value:status::STRING = 'active', 1, 0))       AS won,
           MAX(IFF(a.value:status::STRING = 'unsuccessful', 1, 0)) AS disqualified
    FROM base b, LATERAL FLATTEN(input => b.d:awards) a
    WHERE a.value:bid_id IS NOT NULL
    GROUP BY 1, 2, 3
),
dedup AS (
    SELECT rb.*
    FROM raw_bids rb
    WHERE rb.edrpou IS NOT NULL AND LENGTH(rb.edrpou) >= 8
      AND COALESCE(rb.bid_status, '') NOT IN ('deleted', 'draft')
      AND COALESCE(rb.lot_value_status, '') NOT IN ('deleted', 'draft')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY rb.tid, rb.lot_id, rb.edrpou
                               ORDER BY rb.bid_date DESC NULLS LAST) = 1
),
j AS (
    SELECT d.edrpou, d.tid, d.lot_id, l.event_date, l.buyer, l.cpv2, l.method, l.lot_value,
           COALESCE(aw.won, 0) AS won,
           COALESCE(aw.disqualified, 0) AS disqualified,
           CASE WHEN d.amount > 0 AND COALESCE(d.bid_currency, 'UAH') = 'UAH'
                 AND (l.lot_value IS NULL OR l.lot_value <= 0
                      OR d.amount / l.lot_value BETWEEN 0.05 AND 3.0)
                THEN d.amount END AS amount
    FROM dedup d
    JOIN lots_cpv l ON l.tid = d.tid AND l.lot_id = d.lot_id
    WHERE l.currency = 'UAH' OR l.currency IS NULL
),
jn AS (
    SELECT j.*,
           COUNT(*) OVER (PARTITION BY tid, lot_id) AS n_bidders,
           amount / NULLIF(lot_value, 0)            AS rel_to_estimate
    FROM j
),
w AS (
    SELECT * FROM jn
    WHERE event_date > '{lo}'::TIMESTAMP_NTZ AND event_date <= '{T}'::TIMESTAMP_NTZ
),
per_buyer AS (
    SELECT edrpou, buyer, COUNT(*) AS n FROM w GROUP BY 1, 2
),
shares AS (
    SELECT edrpou, n / SUM(n) OVER (PARTITION BY edrpou) AS s FROM per_buyer
),
conc2 AS (
    SELECT edrpou, SUM(s * s) AS buyer_hhi, MAX(s) AS top_buyer_share
    FROM shares GROUP BY edrpou
),
agg AS (
    SELECT edrpou,
           COUNT(*)                                   AS n_bids,
           COUNT(DISTINCT tid)                        AS n_tenders,
           COUNT(DISTINCT buyer)                      AS n_buyers,
           COUNT(DISTINCT cpv2)                       AS n_cpv2,
           MODE(cpv2)                                 AS modal_cpv2,
           SUM(won)                                   AS n_wins,
           AVG(won)                                   AS win_rate,
           AVG(disqualified)                          AS dq_rate,
           AVG(n_bidders)                             AS mean_bidders,
           AVG(IFF(n_bidders = 1, 1, 0))              AS share_single_bid,
           MEDIAN(rel_to_estimate)                    AS med_rel_to_estimate,
           MEDIAN(IFF(won = 1, rel_to_estimate, NULL))     AS med_rel_to_estimate_won,
           AVG(IFF(won = 1, rel_to_estimate, NULL))        AS mean_rel_to_estimate_won,
           SUM(IFF(won = 1, amount, 0))               AS won_value,
           MEDIAN(lot_value)                          AS med_lot_value,
           DATEDIFF('day', MIN(event_date), '{T}'::TIMESTAMP_NTZ) / 365.25 AS years_active,
           DATEDIFF('day', MAX(event_date), '{T}'::TIMESTAMP_NTZ)          AS days_since_last
    FROM w GROUP BY edrpou
)
SELECT a.edrpou, a.n_bids, a.n_tenders, a.n_buyers, a.n_cpv2, a.modal_cpv2,
       a.n_wins, a.win_rate, a.dq_rate, a.mean_bidders, a.share_single_bid,
       a.med_rel_to_estimate, a.med_rel_to_estimate_won, a.mean_rel_to_estimate_won,
       a.won_value, a.med_lot_value, a.years_active, a.days_since_last,
       c.buyer_hhi, c.top_buyer_share
FROM agg a LEFT JOIN conc2 c ON c.edrpou = a.edrpou
WHERE a.n_bids >= {min_bids}
"""


def main() -> None:
    sql = SQL.format(methods=",".join("'" + m + "'" for m in METHODS),
                     date_min=DATE_MIN, date_max=DATE_MAX, lo=LO, T=T, min_bids=MIN_BIDS)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_firm_econ")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 5400")
        cur.execute("ALTER SESSION SET QUERY_TAG = "
                    "'mark cartel firm-level econ + concentration (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        cols = [c[0].lower() for c in cur.description]
        rows = cur.fetchall()
        dt = time.perf_counter() - t0
        print(f"[firm econ] qid={cur.sfqid}  {dt:.1f}s  rows={len(rows):,}  cols={len(cols)}")
    finally:
        conn.close()

    df = pd.DataFrame(rows, columns=cols)
    print(f"firms passing the >= {MIN_BIDS} lot-bid screen in ({LO}, {T}] : {len(df):,}")
    print("pipeline manifest, same origin                          : 60,993")
    df.to_csv(OUT, index=False)
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
