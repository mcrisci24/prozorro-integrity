# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Which of GOLD's 83 signal columns are actually populated? Twelve are not.

C8 inventoried GOLD by reading its column names and concluded that a lot of work in
this project had been redundant, because GOLD already held an AMCU sanction flag, a
document-metadata overlap signal, and other collusion features. C12 then recommended
SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP as the single most promising unused feature
in the warehouse.

Both were wrong, and for the same reason: a column name is not data. Twelve of the 83
signal columns are NULL in every one of the 28,753,062 rows. The schema was designed,
the computation was never run or never landed.

This is the check that should have been done the first time. It is cheap: one COUNT
per column in a single pass.

    py -3.12 analysis/run.py gold_signal_audit
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DOCS  # noqa: E402

import argparse
import time

import pandas as pd
import snowflake.connector

TABLE = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--all-columns", action="store_true",
                    help="audit all 103 columns, not just the signal ones")
    a = ap.parse_args()

    conn = snowflake.connector.connect(connection_name="prozorro")
    cur = conn.cursor()

    where = "" if a.all_columns else (
        " and (column_name like 'SIGNAL_%' or column_name like 'FLAG_%'"
        " or column_name like 'STAT_%' or column_name like 'COMPOSITE_%')")
    cur.execute(
        "select column_name from PROZORRO.INFORMATION_SCHEMA.COLUMNS "
        "where table_name = 'GOLD_FEATURE_ENRICHED_TENDERS'" + where + " order by 1")
    cols = [r[0] for r in cur]
    print(f"auditing {len(cols)} columns of {TABLE}")

    sel = ",\n ".join(f'count({c}) as "{c}"' for c in cols)
    t0 = time.time()
    cur.execute(f"select count(*) as TOTAL,\n {sel}\nfrom {TABLE}")
    names = [d[0] for d in cur.description]
    vals = cur.fetchone()
    print(f"query id {cur.sfqid}   {time.time() - t0:.1f}s")

    total = vals[0]
    rows = [{"column": n, "non_null": v, "pct": 100 * v / total}
            for n, v in zip(names[1:], vals[1:])]
    d = pd.DataFrame(rows).sort_values("pct")

    empty = d[d["non_null"] == 0]
    print(f"\nrows in GOLD: {total:,}")
    print(f"\n*** {len(empty)} COLUMNS ARE COMPLETELY EMPTY ***")
    for c in empty["column"]:
        print(f"    {c}")

    print(f"\npartially populated ({len(d[(d.pct > 0) & (d.pct <= 99)])}):")
    for _, r in d[(d["pct"] > 0) & (d["pct"] <= 99)].iterrows():
        print(f"    {r['pct']:6.1f}%  {r['column']}")
    print(f"\nfully populated: {len(d[d['pct'] > 99])}")

    out = DOCS.parent / "reference" / "gold_signal_population.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(out, index=False)
    print(f"\nwrote {out}")

    print("\nThe lesson, which cost this project two wrong recommendations: check that")
    print("a column has data before building on it or before concluding that someone")
    print("else's work made yours redundant.")
    conn.close()


if __name__ == "__main__":
    main()
