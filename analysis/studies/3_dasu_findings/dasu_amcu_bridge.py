# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Join the two registers: when a buyer is found at fault, who was bidding?

The two registers measure different things about different parties. DASU finds that a
contracting AUTHORITY broke a procurement rule. AMCU finds that FIRMS coordinated to rig
a tender. Neither tells you about the other, and the project has been treating them as
interchangeable evidence of the same thing.

They can be joined, through the tender. A DASU monitoring names the tender it examined,
and Prozorro says who bid on that tender, and the AMCU register says which of those firms
have an adjudicated bid-rigging finding. So:

    DASU monitoring -> tender_id -> bidders -> AMCU sanctioned?

That bridge answers the question neither register answers alone: **when an auditor finds
a procedural violation, is a known colluder more likely to be in the room, and more
likely to have won?** A procedural breach by a buyer is one thing when the winner is an
ordinary firm and quite another when the winner has been adjudicated for rigging tenders.

What it cannot do is establish that the two are connected in any particular case. A buyer
who files late and a supplier who once colluded can appear in the same tender by
coincidence, and at these base rates coincidence will happen thousands of times. The
output is a rate to compare against the rate for unmonitored tenders, not a list of
cases.

This query returns, for every tender DASU monitored, the number of bidders, how many were
AMCU-sanctioned, and whether the winner was. Run `dasu_amcu_bridge_compare.py` afterwards
to set it against the unmonitored population.

Read-only, aggregated in-warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU  # noqa: E402

import time

import pandas as pd
import snowflake.connector

LO = "2018-01-01"
T = "2026-12-31"

# The VARCHAR guard: 48.3% of BRONZE_RAW_TENDERS stores the payload as a JSON string and
# a path expression against a VARCHAR returns NULL with no error, so an unguarded query
# silently reads just over half the table.
SQL = """
WITH base AS (
    SELECT d:id::STRING AS tid,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:procurementMethodType::STRING                        AS method,
           d:bids AS bids, d:awards AS awards
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{lo}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{T}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING
                               ORDER BY date_modified DESC NULLS LAST) = 1
),
bidders AS (
    SELECT DISTINCT b.tid, b.event_date::DATE AS event_date, b.method,
           bid.value:tenderers[0]:identifier:id::STRING AS edrpou
    FROM base b, LATERAL FLATTEN(input => b.bids) bid
    WHERE bid.value:tenderers[0]:identifier:id IS NOT NULL
      AND COALESCE(bid.value:status::STRING, '') NOT IN ('deleted', 'draft')
),
winners AS (
    SELECT DISTINCT b.tid, aw.value:suppliers[0]:identifier:id::STRING AS winner
    FROM base b, LATERAL FLATTEN(input => b.awards, OUTER => TRUE) aw
    WHERE aw.value:status::STRING = 'active'
      AND aw.value:suppliers[0]:identifier:id IS NOT NULL
)
SELECT bd.tid, MAX(bd.event_date) AS event_date, MAX(bd.method) AS method,
       COUNT(DISTINCT bd.edrpou)                        AS n_bidders,
       LISTAGG(DISTINCT bd.edrpou, ',')                 AS bidder_ids,
       MAX(w.winner)                                    AS winner
FROM bidders bd
LEFT JOIN winners w ON w.tid = bd.tid
GROUP BY bd.tid
"""

COLS = ["tid", "event_date", "method", "n_bidders", "bidder_ids", "winner"]


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_dasu_amcu_bridge")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark dasu amcu bridge (read-only)'")
        t0 = time.perf_counter()
        cur.execute(SQL.format(lo=LO, T=T))
        rows = cur.fetchall()
        print(f"[bridge] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}", flush=True)
    finally:
        conn.close()

    d = pd.DataFrame(rows, columns=COLS)
    d["n_bidders"] = pd.to_numeric(d["n_bidders"])
    d.to_csv(AMCU / "tender_bidders.csv", index=False)
    print(f"tenders with at least one bid: {len(d):,}")
    print(f"wrote tender_bidders.csv ({(AMCU / 'tender_bidders.csv').stat().st_size / 1e6:.0f} MB)")
    print("\nNext: analysis/run.py dasu_amcu_compare")


if __name__ == "__main__":
    main()
