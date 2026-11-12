# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Adjudicate the 287: replicate the paper's screening rule exactly, in-warehouse.

`C1_register_rebuild.md` section 11 found 287 AMCU-sanctioned firms that bid 3+ times before
the test origin yet never enter the 60,466-firm screened population, and listed three benign
explanations that could only be settled with the pipeline's own screening code. That code is
now in hand (`papers/cartel-screening`), so the rule can be applied rather than guessed:

  config/study.yaml   min_bids_in_window: 3   lookback_years: 3   currency: UAH
                      competitive_methods: 16 procurementMethodType values
  sql/00_base.sql     dateCreated in [2016-01-01, 2026-09-22), ARRAY_SIZE(bids) >= 1,
                      one row per d:id keeping the latest dateModified
  sql/01_lots.sql     one row per (tender, lot); event_date = COALESCE(tenderPeriod.endDate,
                      auctionPeriod.startDate, dateCreated)
  build.py  lots      WHERE currency = 'UAH' OR currency IS NULL
  build.py  b0        edrpou NOT NULL and length >= 8; bid_status and lot_value_status not in
                      ('deleted','draft'); one row per (tender, lot, firm), latest bid_date
  build.py  FIRM_SQL  w = bids with event_date in (T-3y, T];  WHERE n_bids >= 3
                      n_bids = count(*) over w, i.e. distinct (tender, lot) pairs per firm

So the screen counts LOT-level bids inside a three-year window, not distinct tenders at any
time before the origin. Section 11 counted the latter. This query computes the former.

Two results from one scan:
  1. distinct firms passing the exact screen at T = 2022-12-31, against the pipeline's own
     manifest value of 60,993 firms / 60,466 after seeds - an independent reproduction;
  2. each of the 1,315 absent sanctioned firms attributed to the filter that excludes it.

Read-only. Aggregates in-warehouse; returns 1 summary row plus at most 1,315 small rows.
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
ABSENT = HERE / "absent_firm_bids.csv"
T = "2022-12-31"
LO = "2019-12-31"          # T minus lookback_years (3)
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
normalized AS (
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
lots AS (
    SELECT b.tid,
           COALESCE(l.value:id::STRING, '__single')  AS lot_id,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(b.d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(l.value:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(b.d:dateCreated::STRING))  AS event_date,
           b.d:value:currency::STRING                AS currency
    FROM base b, LATERAL FLATTEN(input => b.d:lots, OUTER => TRUE) l
),
bids AS (
    SELECT b.tid,
           COALESCE(lv.value:relatedLot::STRING, '__single')   AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING        AS edrpou,
           bid.value:status::STRING                            AS bid_status,
           lv.value:status::STRING                             AS lot_value_status,
           TRY_TO_TIMESTAMP_NTZ(bid.value:date::STRING)        AS bid_date
    FROM base b,
         LATERAL FLATTEN(input => b.d:bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
j AS (
    -- build.py b0: a firm occasionally submits twice on a lot; keep its last bid
    SELECT bd.edrpou, bd.tid, bd.lot_id, l.event_date,
           bd.bid_status, bd.lot_value_status, l.currency
    FROM bids bd JOIN lots l ON l.tid = bd.tid AND l.lot_id = bd.lot_id
    WHERE bd.edrpou IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY bd.tid, bd.lot_id, bd.edrpou
                               ORDER BY bd.bid_date DESC NULLS LAST) = 1
),
flags AS (
    SELECT edrpou, tid, lot_id, event_date,
           (LENGTH(edrpou) >= 8)                                            AS ok_len,
           (COALESCE(bid_status, '') NOT IN ('deleted', 'draft')
            AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')) AS ok_status,
           (currency = 'UAH' OR currency IS NULL)                           AS ok_ccy,
           (event_date >  '{lo}'::TIMESTAMP_NTZ
            AND event_date <= '{T}'::TIMESTAMP_NTZ)                         AS in_window
    FROM j
),
firm AS (
    SELECT edrpou,
           COUNT_IF(in_window AND ok_len AND ok_status AND ok_ccy)  AS n_screen,
           COUNT_IF(in_window)                                      AS n_window_raw,
           COUNT_IF(ok_len AND ok_status AND ok_ccy)                AS n_alltime,
           COUNT(DISTINCT CASE WHEN in_window AND ok_len AND ok_status AND ok_ccy
                               THEN tid END)                        AS n_tenders_screen
    FROM flags GROUP BY edrpou
)
SELECT '__SUMMARY__'                            AS edrpou,
       COUNT_IF(n_screen >= {min_bids})         AS n_screen,
       COUNT_IF(n_window_raw >= {min_bids})     AS n_window_raw,
       COUNT_IF(n_alltime >= {min_bids})        AS n_alltime,
       COUNT_IF(n_tenders_screen >= {min_bids}) AS n_tenders_screen
FROM firm
UNION ALL
SELECT f.edrpou, f.n_screen, f.n_window_raw, f.n_alltime, f.n_tenders_screen
FROM firm f JOIN absent a ON a.code = f.edrpou
"""


def main() -> None:
    absent = pd.read_csv(ABSENT, dtype=str)
    codes = sorted(absent["code"].dropna().unique())
    print(f"absent sanctioned firms to adjudicate: {len(codes):,}")

    vals = ",".join("('" + c + "')" for c in codes)
    sql = ("WITH absent(code) AS (SELECT * FROM VALUES " + vals + "),"
           + SQL.format(methods=",".join("'" + m + "'" for m in METHODS),
                        date_min=DATE_MIN, date_max=DATE_MAX, lo=LO, T=T, min_bids=MIN_BIDS))

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_exact_screen")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark cartel exact-screen adjudication (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"[exact screen] qid={cur.sfqid} {time.perf_counter() - t0:.1f}s  rows={len(rows):,}")
    finally:
        conn.close()

    df = pd.DataFrame(rows, columns=["edrpou", "n_screen", "n_window_raw",
                                     "n_alltime", "n_tenders_screen"])
    summ = df[df["edrpou"] == "__SUMMARY__"].iloc[0]
    print("\n=== independent reproduction of the screened population at T = 2022-12-31 ===")
    print(f"  firms with >= {MIN_BIDS} lot-bids in ({LO}, {T}]   : {int(summ['n_screen']):,}")
    print("  pipeline manifest, same origin                   : 60,993 firms (60,466 after seeds)")
    print(f"  same rule but counting DISTINCT TENDERS not lots : {int(summ['n_tenders_screen']):,}")
    print(f"  same window, before currency/status filters      : {int(summ['n_window_raw']):,}")
    print(f"  all-time (no window), filters applied            : {int(summ['n_alltime']):,}")

    f = df[df["edrpou"] != "__SUMMARY__"].copy()
    for c in ("n_screen", "n_window_raw", "n_alltime", "n_tenders_screen"):
        f[c] = f[c].astype(int)
    seen = set(f["edrpou"])
    no_rows = [c for c in codes if c not in seen]

    def bucket(r: pd.Series) -> str:
        if r["n_screen"] >= MIN_BIDS:
            return "passes the exact screen -- UNEXPLAINED"
        if r["n_window_raw"] >= MIN_BIDS:
            return "dropped by currency / bid-status filters"
        if r["n_alltime"] >= MIN_BIDS:
            return "bid enough, but outside the 3-year window"
        if r["n_alltime"] > 0:
            return "below the 3-bid screen in any window"
        return "no in-scope lot-bid at all"

    f["bucket"] = f.apply(bucket, axis=1)
    counts = f["bucket"].value_counts()
    if no_rows:
        counts["no in-scope lot-bid at all"] = (counts.get("no in-scope lot-bid at all", 0)
                                                + len(no_rows))

    print(f"\n=== why each of the {len(codes):,} absent sanctioned firms is absent ===")
    order = ["no in-scope lot-bid at all",
             "below the 3-bid screen in any window",
             "bid enough, but outside the 3-year window",
             "dropped by currency / bid-status filters",
             "passes the exact screen -- UNEXPLAINED"]
    for b in order:
        n = int(counts.get(b, 0))
        print(f"  {b:<45} {n:>6,}  ({n / len(codes):5.1%})")

    out = HERE / "exact_screen_absent.csv"
    f.sort_values("n_screen", ascending=False).to_csv(out, index=False)
    print(f"\nwrote {out.name}")

    unex = f[f["n_screen"] >= MIN_BIDS]
    if len(unex):
        print(f"\nstill unexplained: {len(unex):,} firms, median {unex['n_screen'].median():.0f} "
              f"lot-bids in window, max {unex['n_screen'].max():,}")


if __name__ == "__main__":
    main()
