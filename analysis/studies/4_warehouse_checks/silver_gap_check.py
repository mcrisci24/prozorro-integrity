# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Is the SILVER layer missing, or is its job already being done in GOLD?

A medallion warehouse normally goes raw -> cleaned and conformed -> business-level. The
middle layer is where the JSON gets parsed once, types get fixed, and everything
downstream stops having to know how the raw payload is stored.

PROZORRO.SILVER is empty. Two possibilities, with very different consequences:

  A. the layer was skipped and GOLD does both jobs, parsing straight off BRONZE. Then
     SILVER is not missing in any meaningful sense, it is just unused naming, and
     building one would duplicate work that already exists.

  B. the parse is genuinely absent and every consumer re-implements it. Then the VARCHAR
     trap is structural and a SILVER view would be worth building.

The tell is the row counts. GOLD_FEATURE_ENRICHED_TENDERS holds 28,753,062 rows against
BRONZE_RAW_TENDERS' 28,779,842, which is one row per tender minus a small loss. A layer
at 1:1 with raw is doing a parse, not an aggregation.

Read-only. Metadata and counts only.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DOCS  # noqa: E402

import snowflake.connector


def q(cur, sql, label=""):
    try:
        cur.execute(sql)
        return cur.fetchall()
    except Exception as e:
        print(f"  {label}: {type(e).__name__}: {str(e).splitlines()[0][:150]}")
        return None


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="silver_gap_check")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark silver gap check (read-only)'")

    print("=" * 78)
    print("WHAT GOLD ACTUALLY IS")
    print("=" * 78)
    rows = q(cur, """
        SELECT COLUMN_NAME, DATA_TYPE FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA='GOLD' AND TABLE_NAME='GOLD_FEATURE_ENRICHED_TENDERS'
        ORDER BY ORDINAL_POSITION""", "gold columns")
    if rows:
        print(f"  GOLD_FEATURE_ENRICHED_TENDERS has {len(rows)} columns")
        variants = [c for c, t in rows if t in ("VARIANT", "OBJECT", "ARRAY")]
        scalars = [c for c, t in rows if t not in ("VARIANT", "OBJECT", "ARRAY")]
        print(f"    scalar columns  : {len(scalars)}")
        print(f"    semi-structured : {len(variants)} {variants[:6]}")
        print(f"    first 24 scalars: {', '.join(scalars[:24])}")
        print("\n  A table that is 1:1 with raw and mostly scalar columns IS a silver")
        print("  layer, whatever it is named. The parse has already happened here.")

    print("\n" + "=" * 78)
    print("DOES GOLD STILL CARRY THE RAW PAYLOAD, OR IS IT FULLY PARSED?")
    print("=" * 78)
    rows = q(cur, """
        SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE
        FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
        WHERE DATA_TYPE IN ('VARIANT','OBJECT','ARRAY')
          AND TABLE_SCHEMA IN ('BRONZE','GOLD','PLATINUM','DOZORRO')
        ORDER BY TABLE_SCHEMA, TABLE_NAME""", "variant columns")
    if rows:
        print(f"  {len(rows)} semi-structured columns across the layers:")
        for s, t, c, d in rows[:20]:
            print(f"    {s}.{t}.{c}  {d}")

    print("\n" + "=" * 78)
    print("WHERE CAN THIS ROLE ACTUALLY WRITE?")
    print("=" * 78)
    for sch in ("SILVER", "DEV", "OPS", "PUBLIC"):
        rows = q(cur, f"SHOW GRANTS ON SCHEMA PROZORRO.{sch}", f"grants {sch}")
        if rows is None:
            continue
        mine = [r for r in rows if "READ_DEV" in str(r[4]).upper()]
        privs = sorted({r[1] for r in mine})
        print(f"  {sch:<9} our role holds: {privs or 'nothing'}")

    print("\n" + "=" * 78)
    print("IS THE BRONZE VARCHAR SPLIT STILL PRESENT DOWNSTREAM?")
    print("=" * 78)
    rows = q(cur, """
        SELECT TYPEOF(data) AS t, COUNT(*) n
        FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS
        GROUP BY 1 ORDER BY n DESC""", "bronze typeof")
    if rows:
        tot = sum(r[1] for r in rows)
        for t, n in rows:
            print(f"  BRONZE.data stored as {str(t):<10}{n:>14,}  {n / tot:.1%}")
        print("  This is the trap: a path expression against the VARCHAR half returns")
        print("  NULL with no error, so an unguarded query reads only the OBJECT half.")

    conn.close()
    print("\nNothing was created, altered or granted.")


if __name__ == "__main__":
    main()
