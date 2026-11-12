# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""What is in DOZORRO.VIOLATION_TRAINING_SET, and why is SILVER empty?

Two questions raised by the warehouse inventory.

**The training set.** There are two tables, `VIOLATION_TRAINING_SET` and `_V2`, 75,210
rows each. That is close to the 76,000 DASU monitorings, so someone has already built a
labelled violation dataset. Before building anything else on the DASU side we need to
know whether it duplicates the pipeline in `analysis/dasu/`, supersedes it, or is
something different that happens to be the same size.

**The SILVER layer.** `PROZORRO.SILVER` returns no objects to our role, which has been
noted twice as a blocker. The useful distinction is between a schema that is genuinely
empty and one whose contents we simply cannot see, because the remedy is completely
different: the first needs someone to build it, the second needs a grant.

Read-only throughout. Column metadata and a small sample only; no table is scanned in
full and nothing is created, altered or granted.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DOCS  # noqa: E402

import pandas as pd
import snowflake.connector

pd.set_option("display.width", 200)


def q(cur, sql, label=""):
    try:
        cur.execute(sql)
        return cur.fetchall(), [c[0] for c in cur.description]
    except Exception as e:
        print(f"  {label}: {type(e).__name__}: {str(e).splitlines()[0][:140]}")
        return None, None


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="inspect_vts")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark inspect vts + silver (read-only)'")

    # ------------------------------------------------ who are we, what can we see
    rows, _ = q(cur, "SELECT CURRENT_ROLE(), CURRENT_USER(), CURRENT_WAREHOUSE()")
    print(f"role / user / warehouse: {rows[0] if rows else 'unknown'}\n")

    # ---------------------------------------------------- the training set tables
    for tbl in ("VIOLATION_TRAINING_SET", "VIOLATION_TRAINING_SET_V2"):
        print("=" * 78)
        print(f"DOZORRO.{tbl}")
        print("=" * 78)
        rows, _ = q(cur, f"""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
            FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='DOZORRO' AND TABLE_NAME='{tbl}'
            ORDER BY ORDINAL_POSITION""", "columns")
        if not rows:
            continue
        print(f"  {len(rows)} columns")
        for name, dt, nul in rows:
            print(f"    {name:<42}{dt:<18}{'null ok' if nul == 'YES' else 'not null'}")

        cols = [r[0] for r in rows]
        # a label-ish column tells us whether this is supervised data and what the target is
        cand = [c for c in cols if any(k in c.upper() for k in
                                       ("VIOLAT", "LABEL", "TARGET", "CODE", "TYPE", "Y_"))]
        print(f"  label-like columns: {cand or 'none obvious'}")

        samp, hdr = q(cur, f"SELECT * FROM PROZORRO.DOZORRO.{tbl} LIMIT 3", "sample")
        if samp:
            d = pd.DataFrame(samp, columns=hdr)
            print("\n  first 3 rows, first 8 columns:")
            print("   ", d.iloc[:, :8].to_string(index=False).replace("\n", "\n    ")[:900])

        for c in cand[:3]:
            dist, _ = q(cur, f"""
                SELECT {c} AS v, COUNT(*) n FROM PROZORRO.DOZORRO.{tbl}
                GROUP BY 1 ORDER BY n DESC LIMIT 8""", f"dist {c}")
            if dist:
                print(f"\n  {c} distribution:")
                for v, n in dist:
                    print(f"    {str(v)[:60]:<62}{n:>9,}")
        print()

    # -------------------------------------------------------------- SILVER layer
    print("=" * 78)
    print("PROZORRO.SILVER")
    print("=" * 78)
    for label, sql in (
        ("schema exists in INFORMATION_SCHEMA.SCHEMATA",
         "SELECT SCHEMA_NAME, CREATED FROM PROZORRO.INFORMATION_SCHEMA.SCHEMATA "
         "WHERE SCHEMA_NAME='SILVER'"),
        ("tables visible via INFORMATION_SCHEMA",
         "SELECT TABLE_NAME, TABLE_TYPE, ROW_COUNT FROM PROZORRO.INFORMATION_SCHEMA.TABLES "
         "WHERE TABLE_SCHEMA='SILVER'"),
        ("views visible via INFORMATION_SCHEMA",
         "SELECT TABLE_NAME FROM PROZORRO.INFORMATION_SCHEMA.VIEWS "
         "WHERE TABLE_SCHEMA='SILVER'"),
    ):
        rows, _ = q(cur, sql, label)
        print(f"  {label}: {len(rows) if rows is not None else 'error'}")
        for r in (rows or [])[:10]:
            print(f"    {r}")

    # SHOW goes through a different metadata path from INFORMATION_SCHEMA and can
    # reveal objects the latter hides, so the two together separate "empty" from
    # "invisible to this role".
    rows, _ = q(cur, "SHOW TERSE OBJECTS IN SCHEMA PROZORRO.SILVER", "SHOW OBJECTS")
    print(f"  SHOW OBJECTS: {len(rows) if rows is not None else 'error'}")
    for r in (rows or [])[:10]:
        print(f"    {r}")

    rows, _ = q(cur, "SHOW GRANTS ON SCHEMA PROZORRO.SILVER", "SHOW GRANTS")
    if rows:
        print(f"  grants on the schema: {len(rows)}")
        for r in rows[:12]:
            print(f"    {r[1]:<22} to {r[4]:<16} {r[5]}")

    rows, _ = q(cur, "SHOW SCHEMAS IN DATABASE PROZORRO", "SHOW SCHEMAS")
    if rows:
        print(f"\n  all schemas visible to this role: {len(rows)}")
        print("   ", ", ".join(sorted({r[1] for r in rows})))

    conn.close()
    print("\nNothing was created, altered or granted. This script only reads metadata.")


if __name__ == "__main__":
    main()
