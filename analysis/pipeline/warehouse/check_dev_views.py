# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do the Snowflake views and the local pipeline give the same answers?

There are now two ways to get the joined data: the SQL views in PROZORRO.DEV, and the
original local pipeline that reads CSVs. The local one stays as the fallback, which is
only safe if the two agree. This compares them on the numbers that matter and says
plainly where they differ.

    py -3.12 analysis/pipeline/warehouse/check_dev_views.py        [Snowflake]
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD, require  # noqa: E402

import pandas as pd
import snowflake.connector


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro", schema="DEV")
    cur = conn.cursor()
    cur.execute("SELECT * FROM DEV.MC_V_HEADLINE")
    cols = [d[0].lower() for d in cur.description]
    wh = dict(zip(cols, cur.fetchone()))
    print(f"headline view qid {cur.sfqid}")
    cur.execute("SELECT firm_a, firm_b FROM DEV.MC_V_STRICT_PAIRS")
    wh_pairs = {tuple(r) for r in cur.fetchall()}
    conn.close()

    local = pd.read_csv(require(GOLD / "cobid_pairs_cap10_DETAIL.csv"), dtype=str,
                        encoding="utf-8-sig")
    lo_pairs = set(zip(local["edrpou_a"], local["edrpou_b"]))
    lo_both = int(((local.a_sanctioned == "True") & (local.b_sanctioned == "True")).sum())

    print()
    print(f"{'':<34}{'warehouse':>12}{'local':>10}")
    print(f"{'co-bidding pairs':<34}{wh['pairs']:>12,}{150994:>10,}")
    print(f"{'strict pairs (shared rare owner)':<34}{wh['strict_pairs']:>12,}{len(local):>10,}")
    print(f"{'both sanctioned, strict pairs':<34}"
          f"{round(wh['strict_both_rate'] * wh['strict_pairs']):>12}{lo_both:>10}")
    print(f"{'base rate, both sanctioned':<34}{100 * wh['base_both_rate']:>11.2f}%{'1.21%':>10}")
    print(f"{'lift':<34}{wh['lift']:>11.1f}x{'8.4x':>10}")

    only_wh, only_lo = wh_pairs - lo_pairs, lo_pairs - wh_pairs
    print(f"\nstrict pairs in both versions : {len(wh_pairs & lo_pairs)}")
    print(f"only in the warehouse         : {len(only_wh)}")
    print(f"only in the local file        : {len(only_lo)}")
    same = (wh["pairs"] == 150994 and not only_wh and not only_lo
            and round(wh["strict_both_rate"] * wh["strict_pairs"]) == lo_both)
    print("\nMATCH: warehouse and local pipeline agree pair for pair." if same else
          "\nMISMATCH: the two versions disagree. Do not quote either until fixed.")


if __name__ == "__main__":
    main()
