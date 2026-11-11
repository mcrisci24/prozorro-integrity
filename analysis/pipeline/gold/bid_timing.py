# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do co-bidding pairs submit their bids together? Timing is the one signal size cannot fake.

Every behavioural feature in the model so far turned out to be either a size proxy or
to point the wrong way (C12). Submission timing is different: when two firms file their
bids within minutes of each other, repeatedly, across unrelated tenders, that is joint
preparation. It does not scale with firm size and a firm cannot produce it by accident.

This was supposed to come free. GOLD carries SIGNAL_SHORTEST_INITIAL_BID_GAP and
SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP, which are exactly the right idea. Both are
100% NULL across all 28,753,062 rows: the columns were defined and never populated
(C13). So it has to be computed from BRONZE.

WHAT IS COMPUTED, per pair of firms that bid on the same lot:

  median_gap_s        median absolute gap between their two submission times
  share_within_1h     share of shared lots where they filed within an hour
  share_within_10m    share within ten minutes
  share_within_1m     share within one minute, which is hard to do by chance
  median_lead_s       median time before the deadline that they file
  n_shared            lots they both bid on

COST. One pass over BRONZE, which is 105.6 GB and took cover_bidding.py 1,803s. The
VARCHAR guard is mandatory: 48.3% of rows store the payload as a JSON string and an
unguarded path expression returns NULL silently. Pair expansion happens in-warehouse
and only pair-level aggregates come back, per the never-pull-bulk-rows rule.

    py -3.12 analysis/run.py bid_timing
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import argparse
import time

import snowflake.connector

# ---------------------------------------------------------------------------------
# THE QUERY, read bottom up.
#
#   raw     every tender payload, with the VARCHAR guard (see below)
#   t       tender id, bidding deadline, the bids array
#   b       exploded to one row per (tender, bidder) with that bidder's timestamp
#   clean   one timestamp per firm per tender, earliest if they filed more than once
#   pairs   every PAIR of firms on the same tender, with the gap between their filings
#
# The pair expansion is a self-join of `clean` on tender_id with x.edrpou < y.edrpou.
# That inequality does two jobs: it stops a firm pairing with itself, and it gives
# each pair exactly once rather than twice in both orders. With about 4.6 bidders per
# tender that is roughly 10 pairs per tender, which is why this runs in-warehouse and
# only the aggregates come back.
#
# AND AGAIN, the VARCHAR guard on the first line of `raw`. 48.3% of BRONZE rows store
# the payload as a JSON string and a path expression against one returns NULL with no
# error. Leave it out and you silently query half the data.
# ---------------------------------------------------------------------------------
SQL = """
with raw as (
  select IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) d
  from PROZORRO.BRONZE.BRONZE_RAW_TENDERS
  where data is not null
),
t as (
  select d:id::string                              tender_id,
         try_to_timestamp_ntz(d:tenderPeriod.endDate::string) deadline,
         d:bids                                    bids
  from raw
  where d:bids is not null
),
b as (
  select t.tender_id,
         t.deadline,
         f.value:tenderers[0]:identifier.id::string          edrpou,
         try_to_timestamp_ntz(f.value:date::string)          bid_ts
  from t, lateral flatten(input => t.bids) f
  where f.value:tenderers[0]:identifier.id::string is not null
    and f.value:date::string is not null
),
clean as (
  select tender_id, deadline, edrpou, min(bid_ts) bid_ts
  from b
  -- 8 digits is a company, 10 is a sole trader. Grouping by firm and taking MIN
  -- collapses the case where one firm filed several bids on one tender: we want
  -- when they FIRST filed, not a row per revision.
  where length(edrpou) between 8 and 10
  group by 1, 2, 3
),
pairs as (
  select case when x.edrpou < y.edrpou then x.edrpou else y.edrpou end firm_a,
         case when x.edrpou < y.edrpou then y.edrpou else x.edrpou end firm_b,
         x.tender_id,
         abs(timestampdiff('second', x.bid_ts, y.bid_ts))            gap_s,
         timestampdiff('second', greatest(x.bid_ts, y.bid_ts), x.deadline) lead_s
  from clean x
  join clean y
    on x.tender_id = y.tender_id
   and x.edrpou < y.edrpou
)
select firm_a, firm_b,
       count(*)                                        n_shared,
       median(gap_s)                                   median_gap_s,
       -- Three windows, widening. One minute is essentially impossible by chance;
       -- ten minutes is the one worth looking at; an hour is loose enough that
       -- ordinary deadline clustering will produce it. Reporting all three lets a
       -- reader see where the signal stops being meaningful, and it does: see C14.
       avg(iff(gap_s <= 3600, 1, 0))                   share_within_1h,
       avg(iff(gap_s <= 600, 1, 0))                    share_within_10m,
       avg(iff(gap_s <= 60, 1, 0))                     share_within_1m,
       median(lead_s)                                  median_lead_s
from pairs
group by 1, 2
-- Same 3-lot floor as cobid_rings, so the two tables line up pair for pair.
-- NOTE, and this matters: at exactly 3 shared lots "always within ten minutes" is
-- cheap to achieve by chance. 69% of the pairs that clear that bar have only three
-- lots. Condition on n_shared before quoting any number from this file.
having count(*) >= 3
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--timeout", type=int, default=7200)
    a = ap.parse_args()

    out = GOLD / "bid_timing_pairs.csv"
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       network_timeout=a.timeout)
    cur = conn.cursor()
    cur.execute(f"alter session set statement_timeout_in_seconds = {a.timeout}")
    print("running the BRONZE pass; cover_bidding.py took 1,803s for a similar scan")
    t0 = time.time()
    cur.execute(SQL)
    df = cur.fetch_pandas_all()
    dt = time.time() - t0
    print(f"query id {cur.sfqid}   {dt:.0f}s   {len(df):,} pairs")

    df.columns = [c.lower() for c in df.columns]
    df.to_csv(out, index=False)
    print(f"wrote {out}")

    print("\nhow close together do co-bidders file?")
    for c, lab in [("share_within_1h", "within an hour"),
                   ("share_within_10m", "within ten minutes"),
                   ("share_within_1m", "within one minute")]:
        print(f"   {lab:<22}mean {df[c].mean():.4f}   "
              f"pairs always doing it: {int((df[c] == 1).sum()):,}")
    print(f"   median gap, seconds   {df['median_gap_s'].median():,.0f}")
    conn.close()


if __name__ == "__main__":
    main()
