# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Why do 43% of AMCU-sanctioned firms never appear in the screened population?

Recomputing the paper's F1 fold against the rebuilt register found 3,079 firms sanctioned
after the 2022-12-31 origin, of which only 1,764 (57%) are in the 60,466-firm screened set.
The paper's precision is therefore measured against a little over half the firms AMCU
actually sanctioned in the window. Nobody has asked why.

Candidate explanations, in order of how much they would matter:
  (a) the firm never bid at all           -> outside the universe, benign
  (b) it bid, but under the 3-bid screen  -> a screening-threshold choice, reportable
  (c) it bid enough and was dropped anyway -> a pipeline defect

Read-only. Aggregates in-warehouse, returns counts only.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH  # noqa: E402


import time
from pathlib import Path

import pandas as pd
import snowflake.connector

AMCU = AMCU / "amcu_decisions_court.csv"
V34 = SCRATCH / "v34"
ORIGIN, LABEL_END = "2022-12-31", "2026-09-21"


def q(cur, sql, label):
    t = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    print(f"  [{label}] qid={cur.sfqid} {time.perf_counter()-t:.1f}s")
    return rows


def main() -> None:
    amcu = pd.read_csv(AMCU, dtype=str)
    amcu["decision_date"] = pd.to_datetime(amcu["decision_date"], errors="coerce")
    seeds = set(amcu.loc[amcu["decision_date"] <= ORIGIN, "code"].dropna())
    post = amcu[(amcu["decision_date"] > ORIGIN) & (amcu["decision_date"] <= LABEL_END)]
    positives = set(post["code"].dropna()) - seeds

    scored = set(pd.read_parquet(V34 / "M0_activity.parquet")["edrpou"].astype(str).str.strip())
    missing = sorted(positives - scored)
    present = positives & scored
    print(f"post-origin sanctioned firms (seeds excluded): {len(positives):,}")
    print(f"  in the screened population : {len(present):,} ({len(present)/len(positives):.1%})")
    print(f"  absent                     : {len(missing):,} ({len(missing)/len(positives):.1%})\n")

    by_len = pd.Series([len(c) for c in missing]).value_counts().sort_index()
    print("absent firms by identifier length (8=EDRPOU legal entity, 10=RNOKPP sole trader):")
    for L, n in by_len.items():
        print(f"  {L:>2} chars {n:>6,}  ({n/len(missing):5.1%})")

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_gap_check")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 600")
        cur.execute("SHOW TABLES LIKE 'BRONZE_RAW_TENDERS' IN DATABASE PROZORRO")
        print(f"\nBRONZE_RAW_TENDERS visible: {len(cur.fetchall()) > 0}")

        # chunk the codes into a temp-free IN list via VALUES
        vals = ",".join(f"('{c}')" for c in missing)
        sql = f"""
        WITH absent(code) AS (SELECT * FROM VALUES {vals}),
        bids AS (
          SELECT  t.DATA:tenderID::string                            AS tender_id,
                  b.value:tenderers[0]:identifier:id::string         AS code
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS t,
               LATERAL FLATTEN(input => t.DATA:bids) b
          WHERE b.value:tenderers[0]:identifier:id IS NOT NULL
        )
        SELECT a.code, COUNT(DISTINCT b.tender_id) AS n_tenders
        FROM absent a LEFT JOIN bids b ON b.code = a.code
        GROUP BY a.code
        """
        rows = q(cur, sql, "absent firms bid counts")
        df = pd.DataFrame(rows, columns=["code", "n_tenders"])
        df["n_tenders"] = df["n_tenders"].astype(int)
        never = (df["n_tenders"] == 0).sum()
        under = ((df["n_tenders"] > 0) & (df["n_tenders"] < 3)).sum()
        over = (df["n_tenders"] >= 3).sum()
        print(f"\n  never bid at all        : {never:>6,} ({never/len(df):5.1%})  benign")
        print(f"  bid 1-2 times           : {under:>6,} ({under/len(df):5.1%})  below the 3-bid screen")
        print(f"  bid 3+ times, still out : {over:>6,} ({over/len(df):5.1%})  <-- needs explaining")
        df.to_csv(Path(AMCU).parent / "absent_firm_bids.csv", index=False)
        print(f"\nwrote absent_firm_bids.csv")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
