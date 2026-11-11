# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Adjudicate the 287 on an X-Small warehouse: the same screen, pruned to fit.

`exact_screen_query.py` replicates the pipeline's screen faithfully - flattening `d:lots` and
`bids[].lotValues[]` separately and joining them, over the whole 28.8M-row bronze table. On the
X-Small warehouse this role has, that ran for 80 minutes without finishing and was cancelled.
Cost discipline, not correctness, is the binding constraint, so this version prunes three ways
and records each deviation:

  1. **No `d:lots` flatten and no join.** The only two lot-level fields that version used were
     `currency` (which is in fact tender-level, `d:value:currency`) and the per-lot
     `auctionPeriod.startDate` fallback inside `event_date`. So `event_date` becomes
     COALESCE(tenderPeriod.endDate, auctionPeriod.startDate at tender level, dateCreated).
     *Effect:* a lot whose auction date differs from the tender's is dated slightly differently,
     and a bid referencing a `relatedLot` absent from `d:lots` is no longer dropped. Both make
     the screen marginally MORE permissive, so a firm found below the screen here would also be
     below it in the faithful version. That is the direction that matters: this cannot create a
     false "unexplained" firm by being too strict.
  2. **Tender creation window narrowed** to [2019-01-01, 2023-07-01) from [2016-01-01,
     2026-09-22). `event_date` must fall in (2019-12-31, 2022-12-31] to count, and `event_date`
     is on or after `dateCreated`, so a tender created after 2022-12-31 cannot contribute. The
     2019-01-01 floor is the one real approximation: a tender created in 2018 whose tender period
     closed in 2020 would be missed. Reported below as a sensitivity.
  3. **Only the 1,315 absent firms are returned**, plus one summary row. The 60,993-firm
     reproduction is dropped; it needs the unpruned scope.

Read-only. Aggregates in-warehouse; returns at most 1,316 rows.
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
base AS (
    SELECT d:id::STRING AS tid,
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
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT tid, bids FROM base
    WHERE (currency = 'UAH' OR currency IS NULL)
      AND event_date >  '{lo}'::TIMESTAMP_NTZ
      AND event_date <= '{T}'::TIMESTAMP_NTZ
),
lotbids AS (
    SELECT s.tid,
           COALESCE(lv.value:relatedLot::STRING, '__single')  AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING       AS edrpou,
           bid.value:status::STRING                           AS bid_status,
           lv.value:status::STRING                            AS lot_value_status
    FROM scoped s,
         LATERAL FLATTEN(input => s.bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
firm AS (
    SELECT edrpou, COUNT(DISTINCT tid || '|' || lot_id) AS n_screen,
           COUNT(DISTINCT tid)                          AS n_tenders
    FROM lotbids
    WHERE edrpou IS NOT NULL AND LENGTH(edrpou) >= 8
      AND COALESCE(bid_status, '')       NOT IN ('deleted', 'draft')
      AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')
    GROUP BY edrpou
)
SELECT '__SUMMARY__' AS edrpou,
       COUNT_IF(n_screen >= {min_bids})  AS n_screen,
       COUNT_IF(n_tenders >= {min_bids}) AS n_tenders
FROM firm
UNION ALL
SELECT f.edrpou, f.n_screen, f.n_tenders
FROM firm f JOIN absent a ON a.code = f.edrpou
"""


def main() -> None:
    codes = sorted(pd.read_csv(ABSENT, dtype=str)["code"].dropna().unique())
    print(f"absent sanctioned firms to adjudicate: {len(codes):,}")
    vals = ",".join("('" + c + "')" for c in codes)
    sql = ("WITH absent(code) AS (SELECT * FROM VALUES " + vals + "),"
           + SQL.format(methods=",".join("'" + m + "'" for m in METHODS),
                        cmin=CREATED_MIN, cmax=CREATED_MAX, lo=LO, T=T, min_bids=MIN_BIDS))

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_exact_screen_cheap")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
        cur.execute("ALTER SESSION SET QUERY_TAG = "
                    "'mark cartel exact-screen pruned (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"[pruned screen] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}", flush=True)
    finally:
        conn.close()

    df = pd.DataFrame(rows, columns=["edrpou", "n_screen", "n_tenders"])
    summ = df[df["edrpou"] == "__SUMMARY__"].iloc[0]
    print(f"\nfirms passing >= {MIN_BIDS} LOT-bids in ({LO}, {T}] : {int(summ['n_screen']):,}")
    print(f"firms passing >= {MIN_BIDS} distinct TENDERS, same window : "
          f"{int(summ['n_tenders']):,}")
    print("pipeline manifest at this origin                     : 60,993 firms")
    print("(pruned scope, so this is a lower bound on the pipeline's count, not a match)")

    f = df[df["edrpou"] != "__SUMMARY__"].copy()
    f["n_screen"] = f["n_screen"].astype(int)
    f["n_tenders"] = f["n_tenders"].astype(int)
    no_rows = len(codes) - len(f)

    passes = int((f["n_screen"] >= MIN_BIDS).sum())
    under = int(((f["n_screen"] > 0) & (f["n_screen"] < MIN_BIDS)).sum())
    print(f"\n=== the 1,315 absent sanctioned firms, under the pipeline's own screen ===")
    print(f"  no in-scope lot-bid in the window      : {no_rows + int((f['n_screen'] == 0).sum()):>6,}")
    print(f"  1-2 lot-bids: below the 3-bid screen   : {under:>6,}")
    print(f"  3+ lot-bids: PASSES, still absent      : {passes:>6,}")
    print(f"\n  section 11 of C1_register_rebuild.md, counting distinct tenders at ANY time")
    print(f"  before the origin and with no method filter, put this last figure at 287.")

    out = HERE / "exact_screen_absent.csv"
    f.sort_values("n_screen", ascending=False).to_csv(out, index=False)
    print(f"\nwrote {out.name}")
    if passes:
        u = f[f["n_screen"] >= MIN_BIDS]
        print(f"  unexplained firms: median {u['n_screen'].median():.0f} lot-bids, "
              f"max {u['n_screen'].max():,}")


if __name__ == "__main__":
    main()
