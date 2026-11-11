# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 1 of the violation-relabelling pipeline: pull the DASU corpus out of Snowflake.

Context. In October 2024 Ukraine's State Audit Service stopped attaching violation codes to its
Prozorro monitoring conclusions. Measured here, the share of violation findings carrying any
specific code fell from 81.1% in 2024Q3 to 3.4% in Q4 and to zero after. The narrative text did
not stop; it got longer, from about 6,100 characters per finding in early 2023 to about 9,000 in
2026. So the conduct is still described, it is simply no longer categorised.

This pipeline recovers the categories. Stage 1 extracts three things:

  codes      the full official dictionary, 21 values, with counts and date ranges
  train      pre-break conclusions that carry a specific code, which are the supervised
             examples and the only way to measure whether a model's labels are any good
  target     post-break conclusions that found a violation and carry no specific code, which
             are what we are trying to label

Source: PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS, 76,000 rows, one JSON document per
monitoring. The text field is `conclusion.auditFinding`; `conclusion.violationType` is a
multi-label ARRAY; `conclusion.documents[0].url` and `decision.documents[0].url` point at the
published PDFs.

Read-only. Text is capped per record and the sample sizes are arguments, because the full target
set is roughly 10,800 documents of about 9,000 characters and there is no reason to move all of
it before the method is validated.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import argparse
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

HERE = DASU
BREAK = "2024-10-04"          # Vanishing Vocabulary dates the break here, 95% CI 3-7 Oct
MAX_CHARS = 24000             # p99 of finding length; avoids pulling a few huge outliers

SQL_BASE = """
WITH m AS (
    SELECT RAW_DATA d,
           RAW_DATA:id::string                                         AS monitoring_id,
           RAW_DATA:tender_id::string                                  AS tender_id,
           TRY_TO_DATE(LEFT(RAW_DATA:conclusion:date::string, 10))      AS conclusion_date,
           RAW_DATA:conclusion:violationOccurred::boolean               AS violation,
           COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()) AS codes,
           RAW_DATA:conclusion:otherViolationType::string               AS other_type,
           RAW_DATA:conclusion:auditFinding::string                     AS finding,
           RAW_DATA:conclusion:documents[0]:url::string                 AS conclusion_url,
           RAW_DATA:decision:documents[0]:url::string                   AS decision_url,
           RAW_DATA:parties[0]:name::string                             AS audit_office,
           RAW_DATA:parties[0]:address:locality::string                 AS office_locality,
           ARRAY_SIZE(ARRAY_EXCEPT(COALESCE(RAW_DATA:conclusion:violationType,
                                            ARRAY_CONSTRUCT()),
                                   ARRAY_CONSTRUCT('other')))           AS n_specific
    FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS
)
"""

SQL_CODES = SQL_BASE + """
SELECT v.value::string AS code, COUNT(*) AS n,
       MIN(conclusion_date) AS first_seen, MAX(conclusion_date) AS last_seen,
       COUNT_IF(conclusion_date >= '{brk}') AS n_after_break
FROM m, LATERAL FLATTEN(input => codes) v
GROUP BY 1 ORDER BY n DESC
"""

SQL_SERIES = SQL_BASE + """
SELECT DATE_TRUNC('quarter', conclusion_date) AS quarter,
       COUNT(*) AS monitorings,
       COUNT_IF(violation) AS with_violation,
       COUNT_IF(violation AND n_specific > 0) AS coded,
       ROUND(AVG(IFF(violation, LENGTH(finding), NULL))) AS mean_chars
FROM m WHERE conclusion_date IS NOT NULL
GROUP BY 1 ORDER BY 1
"""

# Pre-break, violation found, at least one specific code: the supervised examples.
SQL_TRAIN = SQL_BASE + """
SELECT monitoring_id, tender_id, conclusion_date,
       ARRAY_TO_STRING(ARRAY_EXCEPT(codes, ARRAY_CONSTRUCT('other')), '|') AS code_list,
       other_type, audit_office, office_locality, conclusion_url, decision_url,
       LENGTH(finding) AS finding_chars,
       LEFT(finding, {max_chars}) AS finding
FROM m
WHERE violation AND n_specific > 0 AND conclusion_date < '{brk}'
  AND finding IS NOT NULL AND LENGTH(finding) >= 200
QUALIFY ROW_NUMBER() OVER (PARTITION BY DATE_TRUNC('quarter', conclusion_date)
                           ORDER BY HASH(monitoring_id)) <= {per_q}
ORDER BY conclusion_date
"""

# Post-break, violation found, no specific code: what we are trying to label.
SQL_TARGET = SQL_BASE + """
SELECT monitoring_id, tender_id, conclusion_date, other_type,
       audit_office, office_locality, conclusion_url, decision_url,
       LENGTH(finding) AS finding_chars,
       LEFT(finding, {max_chars}) AS finding
FROM m
WHERE violation AND n_specific = 0 AND conclusion_date >= '{brk}'
  AND finding IS NOT NULL AND LENGTH(finding) >= 200
QUALIFY ROW_NUMBER() OVER (PARTITION BY DATE_TRUNC('quarter', conclusion_date)
                           ORDER BY HASH(monitoring_id)) <= {per_q}
ORDER BY conclusion_date
"""

SQL_TARGET_COUNT = SQL_BASE + """
SELECT COUNT(*) AS n, SUM(LENGTH(finding)) AS total_chars
FROM m WHERE violation AND n_specific = 0 AND conclusion_date >= '{brk}'
  AND finding IS NOT NULL AND LENGTH(finding) >= 200
"""


def run(cur, sql: str, label: str) -> pd.DataFrame:
    t0 = time.perf_counter()
    cur.execute(sql)
    cols = [c[0].lower() for c in cur.description]
    rows = cur.fetchall()
    print(f"  [{label}] qid={cur.sfqid} {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    return pd.DataFrame(rows, columns=cols)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-per-quarter", type=int, default=60,
                    help="supervised examples sampled per quarter before the break")
    ap.add_argument("--target-per-quarter", type=int, default=120,
                    help="unlabelled conclusions sampled per quarter after the break")
    a = ap.parse_args()

    HERE.mkdir(parents=True, exist_ok=True)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="dasu_relabel_extract")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark dasu violation relabel (read-only)'")

        codes = run(cur, SQL_CODES.format(brk=BREAK), "code dictionary")
        codes.to_csv(HERE / "codes.csv", index=False, encoding="utf-8")

        series = run(cur, SQL_SERIES, "quarterly series")
        series.to_csv(HERE / "quarterly_series.csv", index=False)

        cnt = run(cur, SQL_TARGET_COUNT.format(brk=BREAK), "target population size")
        n_target = int(cnt["n"].iloc[0])
        total_chars = int(cnt["total_chars"].iloc[0])

        train = run(cur, SQL_TRAIN.format(brk=BREAK, max_chars=MAX_CHARS,
                                          per_q=a.train_per_quarter), "train sample")
        train.to_csv(HERE / "train_sample.csv", index=False, encoding="utf-8")

        target = run(cur, SQL_TARGET.format(brk=BREAK, max_chars=MAX_CHARS,
                                            per_q=a.target_per_quarter), "target sample")
        target.to_csv(HERE / "target_sample.csv", index=False, encoding="utf-8")
    finally:
        conn.close()

    print("\n=== the official dictionary ===")
    print(f"  {len(codes)} codes, {int(codes['n'].sum()):,} assignments")
    spec = codes[codes["code"] != "other"]
    print(f"  {len(spec)} specific codes, {int(spec['n'].sum()):,} assignments")
    print(f"  still used after {BREAK}: "
          f"{int((codes['n_after_break'] > 0).sum())} codes, "
          f"{int(codes['n_after_break'].sum()):,} assignments")

    print("\n=== the population we are trying to label ===")
    print(f"  post-break conclusions with a violation and no specific code : {n_target:,}")
    print(f"  total narrative text                                          : "
          f"{total_chars / 1e6:.1f}M characters")
    print(f"  rough token count at 3 chars/token                            : "
          f"{total_chars / 3 / 1e6:.1f}M tokens")

    print("\n=== samples written ===")
    print(f"  train_sample.csv  {len(train):,} rows, "
          f"{train['finding'].str.len().mean():,.0f} mean chars, "
          f"{train['conclusion_date'].min()} to {train['conclusion_date'].max()}")
    print(f"  target_sample.csv {len(target):,} rows, "
          f"{target['finding'].str.len().mean():,.0f} mean chars, "
          f"{target['conclusion_date'].min()} to {target['conclusion_date'].max()}")

    lab = train["code_list"].str.split("|").explode().value_counts()
    print(f"\n  codes represented in the train sample: {len(lab)}")
    for c, n in lab.items():
        print(f"    {c:<42}{n:>6,}")


if __name__ == "__main__":
    main()
