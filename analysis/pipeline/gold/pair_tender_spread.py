# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""For each co-bidding pair: how many lots, and how many DIFFERENT tenders, did they meet on?

Why this exists. cobid_rings.csv counts a pair once it has met on 3+ LOTS. But a big
tender can be split into dozens of lots, so two firms with overlapping product lines can
rack up three "meetings" inside a single tender in one afternoon. That is one decision,
not three. Meeting on three SEPARATE tenders, months apart, is a repeated relationship.

This pulls, per pair:
  n_shared_lots        what cobid_rings already counts
  n_tenders            how many distinct tenders those lots came from
  max_lots_one_tender  the most lots they shared inside any single tender
  first_met, last_met  the date span of the relationship

Same window, same methods, same cleaning as firm_entry_and_rings.py: it reuses that
script's BASE query so the two cannot drift apart.

    py -3.12 analysis/pipeline/gold/pair_tender_spread.py      [Snowflake, ~30 min]
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import importlib.util
import time

import snowflake.connector

# borrow the exact cleaning query from the script that built cobid_rings
_spec = importlib.util.spec_from_file_location(
    "rings", _Path(__file__).resolve().parent / "firm_entry_and_rings.py")
rings = importlib.util.module_from_spec(_spec)
_sys.argv = [_sys.argv[0]]
_spec.loader.exec_module(rings)

OUT = GOLD / "pair_tender_spread.csv"

SQL = rings.BASE + """
, per_tender AS (
    -- one row per pair per tender: how many lots they shared in that tender
    SELECT a.edrpou AS firm_a, b.edrpou AS firm_b, a.tid,
           COUNT(*)          AS lots_in_tender,
           MIN(a.event_date) AS event_date
    FROM clean a
    JOIN clean b ON a.tid = b.tid AND a.lot_id = b.lot_id AND a.edrpou < b.edrpou
    GROUP BY 1, 2, 3
)
SELECT firm_a, firm_b,
       SUM(lots_in_tender)        AS n_shared_lots,
       COUNT(*)                   AS n_tenders,
       MAX(lots_in_tender)        AS max_lots_one_tender,
       MIN(event_date)::DATE      AS first_met,
       MAX(event_date)::DATE      AS last_met
FROM per_tender
GROUP BY 1, 2
HAVING SUM(lots_in_tender) >= {min_shared}
"""


def main() -> None:
    sql = SQL.format(methods=", ".join(f"'{m}'" for m in rings.METHODS),
                     cmin=rings.CREATED_MIN, cmax=rings.CREATED_MAX,
                     lo=rings.LO, T=rings.T, min_shared=rings.MIN_SHARED)
    conn = snowflake.connector.connect(connection_name="prozorro")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark pair tender spread (read-only)'")
        t0 = time.time()
        cur.execute(sql)
        df = cur.fetch_pandas_all()
        print(f"query id {cur.sfqid}   {time.time() - t0:.0f}s   {len(df):,} pairs")
    finally:
        conn.close()
    df.columns = [c.lower() for c in df.columns]
    df.to_csv(OUT, index=False)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
