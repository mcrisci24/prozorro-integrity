# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""What is actually in the Prozorro warehouse, and how big is each piece.

Written because "Matt's data" gets used as if it were one thing. It is not: it is a
multi-layer warehouse where the DASU monitorings are one small table and the bulk is
raw tender records plus the modelling tables built on top of them.

Reads the information schema only. No table data is scanned, so this is effectively free
and safe to run any time.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DOCS  # noqa: E402

import time

import pandas as pd
import snowflake.connector

SQL = """
SELECT t.TABLE_SCHEMA, t.TABLE_NAME, t.TABLE_TYPE, t.ROW_COUNT, t.BYTES,
       t.CREATED, t.LAST_ALTERED
FROM PROZORRO.INFORMATION_SCHEMA.TABLES t
WHERE t.TABLE_SCHEMA <> 'INFORMATION_SCHEMA'
ORDER BY t.TABLE_SCHEMA, t.ROW_COUNT DESC NULLS LAST
"""


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="warehouse_inventory")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark warehouse inventory (read-only)'")
        t0 = time.perf_counter()
        cur.execute(SQL)
        rows = cur.fetchall()
        print(f"[inventory] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}")
    finally:
        conn.close()

    d = pd.DataFrame(rows, columns=["schema", "table", "type", "n_rows", "bytes",
                                    "created", "altered"])
    d["n_rows"] = pd.to_numeric(d["n_rows"], errors="coerce")
    d["bytes"] = pd.to_numeric(d["bytes"], errors="coerce")
    d["gb"] = d["bytes"] / 1e9
    d.to_csv(DOCS.parent / "reference" / "warehouse_inventory.csv", index=False) \
        if (DOCS.parent / "reference").exists() else None

    tot_rows = d["n_rows"].sum()
    tot_gb = d["gb"].sum()
    print(f"\n{len(d)} objects across {d['schema'].nunique()} schemas, "
          f"{tot_rows:,.0f} rows, {tot_gb:,.1f} GB\n")

    print(f"{'schema':<22}{'objects':>9}{'rows':>16}{'GB':>10}")
    g = d.groupby("schema").agg(objects=("table", "size"), rows=("n_rows", "sum"),
                                gb=("gb", "sum")).sort_values("rows", ascending=False)
    for k, r in g.iterrows():
        print(f"{k:<22}{r['objects']:>9,}{r['rows']:>16,.0f}{r['gb']:>10,.1f}")

    print(f"\nthe 18 biggest objects:")
    print(f"  {'schema.table':<58}{'rows':>15}{'GB':>9}")
    for _, r in d.nlargest(18, "n_rows").iterrows():
        print(f"  {(r['schema'] + '.' + r['table'])[:56]:<58}"
              f"{r['n_rows']:>15,.0f}{r['gb']:>9,.1f}")

    dasu = d[d["table"].str.contains("DOZORRO|MONITOR", case=False, na=False)]
    if len(dasu):
        share_rows = dasu["n_rows"].sum() / tot_rows
        share_gb = dasu["gb"].sum() / tot_gb
        print(f"\nthe DASU monitoring tables specifically:")
        for _, r in dasu.iterrows():
            print(f"  {r['schema']}.{r['table']}  {r['n_rows']:,.0f} rows, "
                  f"{r['gb']:,.2f} GB")
        print(f"  that is {share_rows:.3%} of all rows and {share_gb:.3%} of all bytes")
        print("  So the DASU corpus is a small corner of the warehouse, not the bulk of it.")


if __name__ == "__main__":
    main()
