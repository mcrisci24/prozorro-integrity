# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Load the registers and pair tables into PROZORRO.DEV so the whole team queries one copy.

Until now the three-way join only existed on whoever had last run the pipeline. Prozorro
lived in Snowflake, but the company register and the AMCU register lived on Mark's
laptop, so anybody else had to download 772 MB and rebuild the join themselves. This
puts the missing pieces next to the tenders, in the one schema our role can write to.

WHAT GOES IN, all prefixed MC_ and versioned by the date of the underlying data, so a
later refresh creates a new table rather than silently changing numbers under somebody:

  silver, one row per real-world thing
    MC_EDR_OWNERS_V20260929        6.26M rows: company, role, person (name normalised)
    MC_EDR_ENTITIES_V20260929      one row per company: registration date, status
    MC_AMCU_DECISIONS_V20261029    one row per decision x firm, rebuilt from ~300 snapshots

  gold, pair-level tables computed from BRONZE by the queries in pipeline/gold/
    MC_COBID_RINGS_V20261029       150,994 pairs that met on the same lot 3+ times
    MC_COVER_BIDDING_V20261029     per pair: win split, only-two-bidders, price gap
    MC_BID_TIMING_V20261029        per pair: how close together they submitted
    MC_TENDER_SPREAD_V20261029     per pair: lots shared vs distinct tenders

The joins on top of these are SQL views, defined in dev_views.sql next to this file, so
changing a rule means editing a view, not re-uploading data.

Only ever writes inside PROZORRO.DEV, and only to MC_ tables. Rerunning replaces those
MC_ tables (they are ours) and touches nothing else.

    py -3.12 analysis/pipeline/warehouse/load_to_dev.py            [Snowflake]
    py -3.12 analysis/pipeline/warehouse/load_to_dev.py --views    views only
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD, SILVER, require  # noqa: E402

import argparse
import re
import time

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

SCHEMA = "DEV"
HERE = _Path(__file__).resolve().parent

# The same person-name cleaning the local scripts use, done once here so the SQL views
# can join on a ready-made `person` column instead of re-implementing regex in SQL.
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|"
                     r"ГРУПА|КОНЦЕРН|АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING)\b")


def owners() -> pd.DataFrame:
    d = pd.read_csv(require(SILVER / "edr_owners.csv"), dtype=str)
    d["party_norm"] = d["party_norm"].fillna("").str.strip()
    d = d[d["party_norm"].str.len() > 2].copy()
    d["person"] = d["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    d["is_corporate"] = d["person"].map(lambda s: bool(RE_CORP.search(s)))
    return d[["edrpou", "role", "party_norm", "person", "is_corporate"]]


def csv(path, keep=None, dtypes=None):
    d = pd.read_csv(require(path), dtype=dtypes or str, encoding="utf-8-sig")
    return d[keep] if keep else d


TABLES = [
    ("MC_EDR_OWNERS_V20260929", owners),
    ("MC_EDR_ENTITIES_V20260929", lambda: csv(SILVER / "edr_entities.csv")),
    ("MC_AMCU_DECISIONS_V20261029", lambda: csv(SILVER / "amcu_decisions_court.csv")),
    ("MC_COBID_RINGS_V20261029",
     lambda: csv(GOLD / "cobid_rings.csv", dtypes={"firm_a": str, "firm_b": str})),
    ("MC_COVER_BIDDING_V20261029",
     lambda: csv(GOLD / "cover_bidding_pairs.csv", dtypes={"firm_a": str, "firm_b": str})),
    ("MC_BID_TIMING_V20261029",
     lambda: csv(GOLD / "bid_timing_pairs.csv", dtypes={"firm_a": str, "firm_b": str})),
    ("MC_TENDER_SPREAD_V20261029",
     lambda: csv(GOLD / "pair_tender_spread.csv", dtypes={"firm_a": str, "firm_b": str})),
]


def run_sql_file(cur, path: _Path) -> None:
    """Execute dev_views.sql statement by statement, logging each query id."""
    text = path.read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        cur.execute(stmt)
        name = re.search(r"VIEW\s+(\S+)", stmt, re.I)
        print(f"   view {name.group(1) if name else '?':<36} qid {cur.sfqid}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--views", action="store_true", help="only (re)create the views")
    a = ap.parse_args()

    conn = snowflake.connector.connect(connection_name="prozorro", schema=SCHEMA)
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark load to DEV'")
    try:
        if not a.views:
            for name, build in TABLES:
                t0 = time.time()
                df = build()
                df.columns = [c.upper() for c in df.columns]
                ok, _, nrows, _ = write_pandas(conn, df, name, schema=SCHEMA,
                                               auto_create_table=True, overwrite=True,
                                               quote_identifiers=False)
                cur.execute(f"COMMENT ON TABLE {SCHEMA}.{name} IS "
                            f"'Mark Crisci, cartel-screening-audit. Loaded "
                            f"{time.strftime('%Y-%m-%d')}. See prozorro-research-master/"
                            f"cartel-screening-audit/analysis/pipeline/warehouse.'")
                print(f"   table {name:<34}{nrows:>11,} rows  {time.time() - t0:5.0f}s")
        print("\nviews:")
        run_sql_file(cur, HERE / "dev_views.sql")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
