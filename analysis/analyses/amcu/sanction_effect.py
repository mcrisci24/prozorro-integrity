# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does an AMCU bid-rigging sanction change a firm's chance of winning? (meeting notes 10 November)

Every competitive bid where all bidders gave a price, labelled by the bidder's AMCU status
on the day of the bid:

  never sanctioned        the firm has no AMCU decision at all
  before its decision     a firm AMCU later sanctions, bidding before its first decision
  within 3 years after    inside the Article 17 window after one of its decisions
  over 3 years after      the window has closed

A winner model (weighted logistic regression on cells) holds fixed what already drives
winning: lowest price, how crowded the lot was, the firm's size (earlier wins anywhere),
and pre-war vs wartime. The status odds ratios then answer the question: compared with
the same kind of bid, does a sanctioned firm win more or less, and does that change after
the decision? "Before its decision" vs "within 3 years after" is the within-firm contrast.

A second check: the share of sanctioned firms still bidding in the year after their first
decision, against the year before.

Outputs: data/gold/sanction_effect_cells.csv, data/gold/sanction_effect.txt.

    py -3.12 analysis/run.py sanction_effect
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import numpy as np
import pandas as pd
import snowflake.connector
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
INVASION = "2022-02-24"

SQL_CELLS = f"""
WITH d AS (SELECT DISTINCT code AS edrpou, decision_date::DATE AS dd FROM {DEC}
           WHERE REGEXP_LIKE(code, '^[0-9]{{8}}([0-9]{{2}})?$') AND decision_date IS NOT NULL),
first AS (SELECT edrpou, MIN(dd) AS first_d FROM d GROUP BY 1),
priced AS (SELECT tid, lot_id, edrpou, event_date, n_bidders, winner, amount FROM {LB}
           WHERE n_bidders >= 2 AND winner IS NOT NULL
           QUALIFY COUNT(amount) OVER (PARTITION BY tid, lot_id) = n_bidders),
b AS (SELECT tid, lot_id, edrpou, event_date::DATE AS ed, n_bidders,
             IFF(winner = edrpou, 1, 0) AS won,
             IFF(amount = MIN(amount) OVER (PARTITION BY tid, lot_id), 1, 0) AS lowest,
             COALESCE(SUM(IFF(winner = edrpou, 1, 0)) OVER (PARTITION BY edrpou ORDER BY event_date
                      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_all
      FROM priced),
st AS (SELECT b.tid, b.lot_id, b.edrpou, ANY_VALUE(b.ed) AS ed, ANY_VALUE(b.n_bidders) AS n_bidders,
              ANY_VALUE(b.won) AS won, ANY_VALUE(b.lowest) AS lowest, ANY_VALUE(b.prior_all) AS prior_all,
              MAX(d.dd) AS last_d
       FROM b LEFT JOIN d ON d.edrpou = b.edrpou AND d.dd <= b.ed
       GROUP BY 1, 2, 3)
SELECT CASE WHEN f.first_d IS NULL THEN 'never sanctioned'
            WHEN st.last_d IS NULL THEN 'before its decision'
            WHEN DATEDIFF('day', st.last_d, st.ed) <= 1095 THEN 'within 3 years after'
            ELSE 'over 3 years after' END AS status,
       IFF(st.ed < '{INVASION}', 'prewar', 'war') AS period,
       st.lowest,
       CASE WHEN st.n_bidders = 2 THEN '2' WHEN st.n_bidders = 3 THEN '3'
            WHEN st.n_bidders <= 5 THEN '4-5' ELSE '6+' END AS bidders,
       CASE WHEN st.prior_all = 0 THEN '0' WHEN st.prior_all <= 9 THEN '1-9'
            WHEN st.prior_all <= 99 THEN '10-99' ELSE '100+' END AS size,
       COUNT(*) AS bids, SUM(st.won) AS wins
FROM st LEFT JOIN first f ON f.edrpou = st.edrpou
GROUP BY 1, 2, 3, 4, 5
"""

SQL_ACTIVITY = f"""
WITH first AS (SELECT code AS edrpou, MIN(decision_date)::DATE AS first_d FROM {DEC}
               WHERE REGEXP_LIKE(code, '^[0-9]{{8}}([0-9]{{2}})?$') GROUP BY 1
               HAVING MIN(decision_date) BETWEEN '2021-01-01' AND '2025-04-17'),
a AS (SELECT f.edrpou,
             COUNT_IF(l.event_date >= DATEADD('year', -1, f.first_d) AND l.event_date < f.first_d) AS bids_before,
             COUNT_IF(l.event_date >= f.first_d AND l.event_date < DATEADD('year', 1, f.first_d)) AS bids_after,
             COUNT_IF(l.winner = l.edrpou AND l.event_date >= DATEADD('year', -1, f.first_d) AND l.event_date < f.first_d) AS wins_before,
             COUNT_IF(l.winner = l.edrpou AND l.event_date >= f.first_d AND l.event_date < DATEADD('year', 1, f.first_d)) AS wins_after
      FROM first f JOIN {LB} l ON l.edrpou = f.edrpou GROUP BY 1)
SELECT COUNT_IF(bids_before > 0) AS active_before,
       COUNT_IF(bids_before > 0 AND bids_after > 0) AS still_bidding,
       COUNT_IF(bids_before > 0 AND wins_after > 0) AS still_winning,
       SUM(IFF(bids_before > 0, wins_before, 0)) AS wins_before, SUM(IFF(bids_before > 0, wins_after, 0)) AS wins_after
FROM a
"""


def run(cur, name, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}", flush=True)
    return pd.DataFrame(rows, columns=[c[0].lower() for c in cur.description])


def expand(d):
    won = d.assign(y=1, w=d["wins"])
    lost = d.assign(y=0, w=d["bids"] - d["wins"])
    return pd.concat([won, lost])[lambda x: x["w"] > 0]


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_effect")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark sanction effect (read-only)'")
        c = run(cur, "cells", SQL_CELLS)
        act = run(cur, "activity", SQL_ACTIVITY)
    finally:
        conn.close()
    for col in ("bids", "wins", "lowest"):
        c[col] = pd.to_numeric(c[col])
    c.to_csv(GOLD / "sanction_effect_cells.csv", index=False)
    order = ["never sanctioned", "before its decision", "within 3 years after", "over 3 years after"]

    say("=" * 78)
    say("DOES AN AMCU SANCTION CHANGE A FIRM'S CHANCE OF WINNING?")
    say("=" * 78)
    say("competitive bids where every bidder gave a price; masked tenders excluded\n")
    say(f"  {'status':<24}{'bids':>11}{'win rate':>10}{'cheapest':>10}{'not cheapest':>14}")
    for s in order:
        g = c[c["status"] == s]
        if not len(g):
            continue
        lo, hi = g[g["lowest"] == 1], g[g["lowest"] == 0]
        say(f"  {s:<24}{int(g['bids'].sum()):>11,}{g['wins'].sum() / g['bids'].sum():>10.1%}"
            f"{lo['wins'].sum() / max(lo['bids'].sum(), 1):>10.1%}{hi['wins'].sum() / max(hi['bids'].sum(), 1):>14.1%}")

    # the model: status plus everything that already drives winning
    e = expand(c).reset_index(drop=True)
    feats = ["status", "period", "lowest", "bidders", "size"]
    X = pd.get_dummies(e[feats].astype(str), drop_first=False).astype(float)
    X = X.drop(columns=["status_never sanctioned", "period_prewar", "lowest_0", "bidders_2", "size_0"])
    m = LogisticRegression(max_iter=2000, C=1e6).fit(X, e["y"], sample_weight=e["w"])
    coef = dict(zip(X.columns, m.coef_[0]))
    say("\n  winner model: odds of winning against a never-sanctioned firm in the same situation")
    say("  (same price position, crowding, firm size and period)")
    for s in order[1:]:
        k = f"status_{s}"
        if k in coef:
            say(f"    {s:<24} odds ratio {np.exp(coef[k]):.2f}")
    if "status_before its decision" in coef and "status_within 3 years after" in coef:
        r = np.exp(coef["status_within 3 years after"] - coef["status_before its decision"])
        say(f"    within 3 years after vs before its decision (the same kind of firm): {r:.2f}")

    # does knowing sanction status help predict winners? trained pre-war, tested in wartime
    pre = (e["period"] == "prewar").to_numpy()
    base = [k for k in X.columns if not k.startswith("status_") and k != "period_war"]
    full = [k for k in X.columns if k != "period_war"]
    for lab, cols in (("without sanction status", base), ("with sanction status", full)):
        mm = LogisticRegression(max_iter=2000).fit(X.loc[pre, cols], e.loc[pre, "y"], sample_weight=e.loc[pre, "w"])
        auc = roc_auc_score(e.loc[~pre, "y"], mm.predict_proba(X.loc[~pre, cols])[:, 1], sample_weight=e.loc[~pre, "w"])
        say(f"  winner model AUC on wartime bids, {lab:<24}: {auc:.3f}")

    a = act.apply(pd.to_numeric).iloc[0]
    say(f"\n  firms first sanctioned 2021 to April 2025 that were bidding the year before: {int(a['active_before']):,}")
    say(f"    still bidding the year after: {int(a['still_bidding']):,} ({a['still_bidding'] / max(a['active_before'], 1):.0%}); "
        f"still winning: {int(a['still_winning']):,} ({a['still_winning'] / max(a['active_before'], 1):.0%})")
    say(f"    their wins, year before vs year after: {int(a['wins_before']):,} vs {int(a['wins_after']):,} "
        f"({a['wins_after'] / max(a['wins_before'], 1) - 1:+.0%})")

    (GOLD / "sanction_effect.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote sanction_effect_cells.csv, sanction_effect.txt in {GOLD}")


if __name__ == "__main__":
    main()
