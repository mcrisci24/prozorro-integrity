# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do firms AMCU found guilty keep winning contracts inside their three-year exclusion window?

Article 17 of the public procurement law makes an AMCU finding of anti-competitive concerted
action in the previous three years a ground for refusing a bidder. This counts the lots a
sanctioned firm won within three years after one of its own decisions, using the bid table
that now runs to April 2026 (build_lot_bids.py). It is the direct test for recommendation 2.

A win inside the window is NOT automatically a breach. Since 2020 a firm can show it has
"self-cleaned" (taken measures to restore its reliability), and simplified below-threshold
purchases do not apply the full Article 17 grounds. So the output is split by procedure, and
the result is a list of wins to check, not a list of violations.

    py -3.12 analysis/run.py exclusion_window        needs build_lot_bids first
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import pandas as pd
import snowflake.connector

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"

SQL = f"""
WITH dec AS (
    SELECT DISTINCT TRIM(code) AS edrpou, TRY_TO_DATE(decision_date) AS d
    FROM {DEC}
    WHERE REGEXP_LIKE(TRIM(code), '^[0-9]{{8}}$') AND TRY_TO_DATE(decision_date) IS NOT NULL
),
won AS (                                  -- one row per lot a sanctioned firm won
    SELECT DISTINCT l.tid, l.lot_id, l.winner, l.event_date::DATE AS day, l.method,
           l.award_amount
    FROM {LB} l JOIN (SELECT DISTINCT edrpou FROM dec) s ON s.edrpou = l.winner
    WHERE l.winner = l.edrpou
),
tagged AS (
    SELECT w.*,
           MAX(IFF(w.day > d.d AND w.day <= DATEADD(year, 3, d.d), 1, 0)) AS inside
    FROM won w JOIN dec d ON d.edrpou = w.winner
    GROUP BY w.tid, w.lot_id, w.winner, w.day, w.method, w.award_amount
)
SELECT IFF(method = 'belowThreshold', 'simplified (below threshold)', 'open and other')
           AS procedure_kind,
       IFF(day < '2022-02-24', 'prewar', 'war') AS period,
       COUNT(*) AS lots_won_by_sanctioned,
       COUNT_IF(inside = 1) AS lots_inside_window,
       COUNT(DISTINCT IFF(inside = 1, winner, NULL)) AS firms_inside_window,
       MEDIAN(IFF(inside = 1, award_amount, NULL)) AS median_award_inside
FROM tagged
GROUP BY 1, 2 ORDER BY 1, 2
"""


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_exclusion_window")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark exclusion window (read-only)'")
        t0 = time.perf_counter()
        cur.execute(SQL)
        rows = cur.fetchall()
        print(f"[exclusion window] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s")
        d = pd.DataFrame(rows, columns=[c[0].lower() for c in cur.description])
    finally:
        conn.close()
    d.to_csv(GOLD / "exclusion_window.csv", index=False)
    lines = ["LOTS WON BY AMCU-SANCTIONED FIRMS WITHIN 3 YEARS AFTER THEIR OWN DECISION", ""]
    for _, r in d.iterrows():
        share = r["lots_inside_window"] / max(r["lots_won_by_sanctioned"], 1)
        lines.append(f"{r['procedure_kind']:<30}{r['period']:<8}"
                     f"{int(r['lots_inside_window']):>7,} of {int(r['lots_won_by_sanctioned']):>7,} "
                     f"lots ({share:.0%}), {int(r['firms_inside_window']):,} firms, "
                     f"median award {float(r['median_award_inside'] or 0):,.0f} UAH")
    tot_in = int(d["lots_inside_window"].sum())
    lines.append(f"\ntotal inside the window: {tot_in:,} lots")
    (GOLD / "exclusion_window.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
