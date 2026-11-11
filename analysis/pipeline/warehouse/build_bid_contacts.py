# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build MC_BID_CONTACTS in PROZORRO.DEV: each bidder's phone, email, address and contact person.

Why. Sole traders (ФОП) bid under a 10-digit personal tax number, so no company register
links them to anyone. Their bids do carry contact details, though: in a raw sample 97.5%
of bids have a phone and 98% an email. Two "competing" bidders that file the same phone
or email are the classic sign of one hand behind both, and it works for sole traders and
companies alike. It also lets a sole trader be linked to a company when the sole trader is
the contact person on the company's bid.

One row per (tender, bidder) for every tender in MC_LOT_BIDS_V20261105, so the scope is
exactly the bid table's. Latest version of each tender, VARCHAR half guarded as everywhere.
Phones are reduced to their last 9 digits (+380 44 123 45 67 and 0441234567 match);
emails lower-cased; addresses upper-cased with punctuation collapsed.

    py -3.12 analysis/run.py build_bid_contacts       about 45 minutes, reads BRONZE once
"""
from __future__ import annotations

import time

import snowflake.connector

LB = "PROZORRO.DEV.MC_LOT_BIDS_V20261105"
TABLE = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"

SQL = f"""
CREATE TABLE {TABLE} AS
WITH base AS (
    SELECT d:id::STRING AS tid, d:bids AS bids
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id::STRING IN (SELECT DISTINCT tid FROM {LB})
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING
        ORDER BY TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING) DESC NULLS LAST) = 1
),
raw AS (
    SELECT b.tid,
           t.value:tenderers[0]:identifier:id::STRING                          AS edrpou,
           REGEXP_REPLACE(t.value:tenderers[0]:contactPoint:telephone::STRING, '[^0-9]', '') AS digits,
           LOWER(TRIM(t.value:tenderers[0]:contactPoint:email::STRING))          AS email,
           TRIM(REGEXP_REPLACE(UPPER(t.value:tenderers[0]:address:streetAddress::STRING),
                               '[^0-9A-ZА-ЯІЇЄҐ]+', ' '))                        AS street,
           UPPER(TRIM(t.value:tenderers[0]:address:locality::STRING))            AS locality,
           TRIM(REGEXP_REPLACE(UPPER(t.value:tenderers[0]:contactPoint:name::STRING),
                               '[^A-ZА-ЯІЇЄҐ'']+', ' '))                         AS contact_name
    FROM base b, LATERAL FLATTEN(input => b.bids) t
    WHERE t.value:tenderers[0]:identifier:id IS NOT NULL
)
SELECT tid, edrpou,
       ANY_VALUE(IFF(LENGTH(digits) >= 9, RIGHT(digits, 9), NULL)) AS phone9,
       ANY_VALUE(NULLIF(email, ''))                                 AS email,
       ANY_VALUE(NULLIF(street, ''))                                AS street,
       ANY_VALUE(NULLIF(locality, ''))                              AS locality,
       ANY_VALUE(NULLIF(contact_name, ''))                          AS contact_name
FROM raw GROUP BY 1, 2
"""

CHECK = f"""
SELECT COUNT(*), COUNT(DISTINCT tid), COUNT(DISTINCT edrpou), COUNT(phone9), COUNT(email),
       COUNT(street), COUNT(contact_name)
FROM {TABLE}
"""


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_bid_contacts")
    try:
        cur = conn.cursor()
        cur.execute("SHOW TABLES LIKE 'MC_BID_CONTACTS_V20261106' IN SCHEMA PROZORRO.DEV")
        if cur.fetchall():
            print(f"{TABLE} exists; not rebuilding (versioned table, never overwritten)")
        else:
            cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
            cur.execute("ALTER SESSION SET QUERY_TAG = 'mark bid contacts to DEV (reads BRONZE)'")
            t0 = time.perf_counter()
            cur.execute(SQL)
            print(f"[build] qid={cur.sfqid}  {time.perf_counter() - t0:.0f}s", flush=True)
        cur.execute(CHECK)
        r = cur.fetchone()
        print(f"[check] qid={cur.sfqid}  rows={r[0]:,} tenders={r[1]:,} bidders={r[2]:,} "
              f"phone={r[3]:,} email={r[4]:,} street={r[5]:,} contact={r[6]:,}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
