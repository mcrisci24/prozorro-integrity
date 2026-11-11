# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build MC_TENDER_OFFICERS in PROZORRO.DEV: the contact person who ran each tender.

Every Prozorro tender publishes the buyer's contact point, usually the authorized
procurement officer (уповноважена особа): name, email, phone. The professor's original idea
was a contracting officer who favours the same company over and over; until now the work
could only measure the buyer organisation. This table makes the officer the unit.

One row per tender in MC_LOT_BIDS_V20261105 (same scope as every other bid analysis),
latest version, VARCHAR half guarded. officer_key is the name in upper case with
everything but letters removed, so spacing and apostrophes cannot split one person in two.
is_person marks names that look like a person (three words, no "відділ", "комітет",
"служба" and the like); a contact point that is a department is kept but not treated as an
officer.

    py -3.12 analysis/run.py build_tender_officers     about 25 minutes, reads BRONZE once
"""
from __future__ import annotations

import time

import snowflake.connector

LB = "PROZORRO.DEV.MC_LOT_BIDS_V20261105"
TABLE = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
SOURCE = "PROZORRO.BRONZE.BRONZE_RAW_TENDERS"

NOT_PERSON = ("ВІДДІЛ|КОМІТЕТ|СЛУЖБА|УПРАВЛІННЯ|СЕКТОР|ТЕНДЕР|ЗАКУПІВ|БУХГАЛТ|ДИРЕКТОР|"
              "КОМІСІЯ|ГРУПА|ОТДЕЛ|ОФІС|ДЕПАРТАМЕНТ")

SQL = f"""
CREATE TABLE {TABLE} AS
WITH base AS (
    SELECT d:id::STRING AS tid,
           d:procuringEntity:identifier:id::STRING AS buyer_id,
           TRY_TO_TIMESTAMP_NTZ(d:date::STRING) AS tender_date,
           d:procuringEntity:contactPoint AS cp
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM {SOURCE} WHERE data IS NOT NULL)
    WHERE d:id::STRING IN (SELECT DISTINCT tid FROM {LB})
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING
        ORDER BY TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING) DESC NULLS LAST) = 1
),
n AS (
    SELECT tid, buyer_id, tender_date,
           TRIM(REGEXP_REPLACE(UPPER(cp:name::STRING), '[^A-ZА-ЯІЇЄҐ'']+', ' ')) AS officer_name,
           LOWER(TRIM(cp:email::STRING)) AS officer_email,
           REGEXP_REPLACE(cp:telephone::STRING, '[^0-9]', '') AS digits
    FROM base
)
SELECT tid, buyer_id, tender_date, officer_name,
       REGEXP_REPLACE(officer_name, '[^A-ZА-ЯІЇЄҐ]', '') AS officer_key,
       officer_email,
       IFF(LENGTH(digits) >= 9, RIGHT(digits, 9), NULL) AS officer_phone9,
       (ARRAY_SIZE(SPLIT(officer_name, ' ')) = 3
        AND NOT REGEXP_LIKE(officer_name, '.*({NOT_PERSON}).*')) AS is_person
FROM n
"""

CHECK = f"""
SELECT COUNT(*), COUNT(DISTINCT buyer_id), COUNT_IF(is_person),
       COUNT(DISTINCT IFF(is_person, officer_key, NULL)), COUNT(officer_email)
FROM {TABLE}
"""


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_tender_officers")
    try:
        cur = conn.cursor()
        cur.execute(f"SHOW TABLES LIKE '{TABLE.split('.')[-1]}' IN SCHEMA PROZORRO.DEV")
        if cur.fetchall():
            print(f"{TABLE} exists; not rebuilding (versioned table, never overwritten)")
        else:
            cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
            cur.execute("ALTER SESSION SET QUERY_TAG = 'mark tender officers to DEV (reads BRONZE)'")
            t0 = time.perf_counter()
            cur.execute(SQL)
            print(f"[build] qid={cur.sfqid}  {time.perf_counter() - t0:.0f}s", flush=True)
        cur.execute(CHECK)
        r = cur.fetchone()
        print(f"[check] qid={cur.sfqid}  tenders={r[0]:,} buyers={r[1]:,} "
              f"named-person tenders={r[2]:,} distinct officers={r[3]:,} with email={r[4]:,}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
