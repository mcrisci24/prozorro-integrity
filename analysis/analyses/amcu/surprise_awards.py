# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Surprise awards: the winner model turned into a detector, validated against DASU.

The winner model (C16 C, logistic regression, ROC AUC 0.841 on wartime lots, well
calibrated) estimates every bidder's chance of winning a lot from what normally decides it:
lowest price, earlier wins from this buyer, firm size and how crowded the lot was. A
SURPRISE AWARD is a lot won by a bidder the model gave a low chance, usually when a cheaper
or stronger rival lost. That is the footprint of the two things DASU most often finds: a bid
rejected without legal grounds (rejectionOfBidsNotByLaw), and a bid that should have been
rejected but won (corruptionAwarded).

  1. Fit the winner model on all bid cells (data/gold/buyer_favouritism_cells.csv; four
     categorical inputs, a few hundred cells, so overfitting is not a concern) and write it
     as SQL.
  2. Score every bid on every priced competitive lot in Snowflake; keep one row per lot:
     the winner's chance, the model's expected winner and its chance. Stored as
     PROZORRO.DEV.MC_SURPRISE_AWARDS_V20261112 (in the warehouse, not pulled locally).
  3. Validate against DASU: among tenders DASU audited and coded, do surprise awards carry
     those two findings more often? Full diagnostics: precision, recall, F1, false positive
     rate, ROC AUC, PR AUC.

Result (C21): negative. As first specified the detector fails (AUC 0.467). For unlawful
rejection the plain rule 'the cheapest bid lost' carries all the signal (99% recall, 2.0x) and the
model ranks nothing further within those lots (0.525). The rule, not the model, is deployed.

Outputs: the DEV table, data/gold/surprise_awards.txt, surprise_validation.csv,
surprise_operating_points.csv.

    py -3.12 analysis/run.py surprise_awards      needs buyer_favouritism (cells)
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
from scipy.stats import fisher_exact
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
TABLE = "PROZORRO.DEV.MC_SURPRISE_AWARDS_V20261112"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
LEVELS = {"known": ["0", "1-2", "3-9", "10+"], "size": ["0", "1-9", "10-99", "100+"], "bidders": ["2", "3", "4-5", "6+"]}


def fit_model():
    c = pd.read_csv(GOLD / "buyer_favouritism_cells.csv", dtype={"known": str, "size": str, "bidders": str})
    e = pd.concat([c.assign(y=1, w=c["wins"]), c.assign(y=0, w=c["bids"] - c["wins"])])
    e = e[e["w"] > 0]
    X = pd.DataFrame({"lowest": e["lowest"].astype(float)})
    for f, lv in LEVELS.items():
        for v in lv[1:]:                                   # first level is the reference
            X[f"{f}={v}"] = (e[f] == v).astype(float)
    m = LogisticRegression(max_iter=3000, C=1e4).fit(X, e["y"], sample_weight=e["w"])
    coef = dict(zip(X.columns, m.coef_[0]))
    return m.intercept_[0], coef


def logit_sql(b0, coef) -> str:
    parts = [f"{b0:.6f}", f"{coef['lowest']:.6f} * lowest"]
    for f, lv in LEVELS.items():
        cases = " ".join(f"WHEN {f} = '{v}' THEN {coef[f'{f}={v}']:.6f}" for v in lv[1:])
        parts.append(f"CASE {cases} ELSE 0 END")
    return " + ".join(parts)


def build_sql(z: str) -> str:
    return f"""
CREATE TABLE {TABLE} AS
WITH priced AS (
    SELECT tid, lot_id, event_date, buyer_id, buyer_name, buyer_region, cpv, edrpou, bidder_name,
           n_bidders, winner, amount, award_amount
    FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL
    QUALIFY COUNT(amount) OVER (PARTITION BY tid, lot_id) = n_bidders),
f AS (
    SELECT *, IFF(amount = MIN(amount) OVER (PARTITION BY tid, lot_id), 1, 0) AS lowest,
           COALESCE(SUM(IFF(winner = edrpou, 1, 0)) OVER (PARTITION BY buyer_id, edrpou ORDER BY event_date
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_wins,
           COALESCE(SUM(IFF(winner = edrpou, 1, 0)) OVER (PARTITION BY edrpou ORDER BY event_date
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_all
    FROM priced),
g AS (
    SELECT *, CASE WHEN prior_wins = 0 THEN '0' WHEN prior_wins <= 2 THEN '1-2' WHEN prior_wins <= 9 THEN '3-9' ELSE '10+' END AS known,
              CASE WHEN prior_all = 0 THEN '0' WHEN prior_all <= 9 THEN '1-9' WHEN prior_all <= 99 THEN '10-99' ELSE '100+' END AS size,
              CASE WHEN n_bidders = 2 THEN '2' WHEN n_bidders = 3 THEN '3' WHEN n_bidders <= 5 THEN '4-5' ELSE '6+' END AS bidders
    FROM f),
s AS (SELECT *, 1 / (1 + EXP(-({z}))) AS p_raw FROM g),
n AS (SELECT *, p_raw / SUM(p_raw) OVER (PARTITION BY tid, lot_id) AS p FROM s)   -- chances on one lot sum to 1
SELECT tid, lot_id, ANY_VALUE(event_date)::DATE AS event_date, ANY_VALUE(buyer_id) AS buyer_id,
       ANY_VALUE(buyer_name) AS buyer_name, ANY_VALUE(buyer_region) AS buyer_region, ANY_VALUE(cpv) AS cpv,
       ANY_VALUE(n_bidders) AS n_bidders, ANY_VALUE(winner) AS winner, ANY_VALUE(award_amount) AS award_amount,
       MAX(IFF(edrpou = winner, bidder_name, NULL)) AS winner_name,
       MAX(IFF(edrpou = winner, p, NULL)) AS winner_p,
       MAX(IFF(edrpou = winner, lowest, NULL)) AS winner_lowest,
       MAX_BY(edrpou, p) AS expected, MAX_BY(bidder_name, p) AS expected_name, MAX(p) AS expected_p,
       MAX(IFF(lowest = 1, edrpou, NULL)) AS cheapest
FROM n GROUP BY 1, 2
"""


VALIDATE = f"""
WITH t AS (SELECT tid, MIN(winner_p) AS winner_p, MAX(IFF(winner_lowest = 0, 1, 0)) AS cheapest_lost
           FROM {TABLE} GROUP BY 1),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS unlawful_rejection,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS should_reject
      FROM {MON} GROUP BY 1)
SELECT t.tid, t.winner_p, t.cheapest_lost, (m.tid IS NOT NULL) AS audited, COALESCE(m.coded, 0) AS coded,
       COALESCE(m.unlawful_rejection, 0) AS unlawful_rejection, COALESCE(m.should_reject, 0) AS should_reject
FROM t LEFT JOIN m ON m.tid = t.tid
WHERE m.tid IS NOT NULL
"""

COUNTS = f"""
SELECT COUNT(*) AS lots, COUNT(DISTINCT tid) AS tenders, COUNT_IF(winner_p < .2) AS surprise_lots,
       COUNT_IF(winner_lowest = 0) AS cheapest_lost, MIN(event_date)::STRING, MAX(event_date)::STRING
FROM {TABLE}
"""


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    b0, coef = fit_model()
    z = logit_sql(b0, coef)
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_surprise_awards")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark surprise awards (DEV table + read-only)'")
        cur.execute(f"SHOW TABLES LIKE '{TABLE.split('.')[-1]}' IN SCHEMA PROZORRO.DEV")
        if not cur.fetchall():
            t0 = time.perf_counter()
            cur.execute(build_sql(z))
            print(f"[build] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s", flush=True)
        cur.execute(COUNTS)
        cnt = cur.fetchone()
        print(f"[counts] qid={cur.sfqid}")
        t0 = time.perf_counter()
        cur.execute(VALIDATE)
        v = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        print(f"[validate] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(v):,}", flush=True)
    finally:
        conn.close()
    for c in v.columns[1:]:
        v[c] = pd.to_numeric(v[c])
    v.to_csv(GOLD / "surprise_validation.csv", index=False)

    say("=" * 78)
    say("SURPRISE AWARDS: THE WINNER MODEL AS A DETECTOR, VALIDATED AGAINST DASU")
    say("=" * 78)
    say(f"priced competitive lots scored: {int(cnt[0]):,} on {int(cnt[1]):,} tenders, {cnt[4]} to {cnt[5]}")
    say(f"  won by a bidder the model gave under a 20% chance: {int(cnt[2]):,} ({cnt[2] / cnt[0]:.1%}); "
        f"cheapest bid lost: {int(cnt[3]):,} ({cnt[3] / cnt[0]:.1%})")
    a = v[v["coded"] == 1].copy()
    n_nan = int(a["winner_p"].isna().sum())
    a = a[a["winner_p"].notna()]
    a["finding"] = ((a["unlawful_rejection"] + a["should_reject"]) > 0).astype(int)
    say(f"\nvalidation: {len(a):,} of these tenders were audited by DASU with violation codes "
        f"({n_nan} dropped: winner not among the priced bidders); "
        f"{a['finding'].mean():.1%} carry an unlawful-rejection or should-have-rejected finding")
    say(f"  {'winner chance':<16}{'tenders':>9}{'any finding':>13}{'unlawful rejection':>20}{'should have rejected':>22}")
    a["band"] = pd.cut(a["winner_p"], [0, .1, .2, .35, .5, 1.01], right=False,
                       labels=["under 10%", "10-20%", "20-35%", "35-50%", "50%+"])
    for b, g in a.groupby("band", observed=True):
        say(f"  {str(b):<16}{len(g):>9,}{g['finding'].mean():>13.1%}{g['unlawful_rejection'].mean():>20.1%}"
            f"{g['should_reject'].mean():>22.1%}")
    score = 1 - a["winner_p"]

    def op(lab, flag, y):
        tp = int((flag & (y == 1)).sum()); fp = int((flag & (y == 0)).sum())
        fn = int((~flag & (y == 1)).sum()); tn = int((~flag & (y == 0)).sum())
        prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        _, p = fisher_exact([[tp, fp], [fn, tn]])
        say(f"    {lab:<34}{tp + fp:>7,} flagged  precision {prec:6.1%}  recall {rec:6.1%}  "
            f"F1 {2 * prec * rec / max(prec + rec, 1e-9):.3f}  FPR {fp / max(fp + tn, 1):5.1%}  "
            f"lift {prec / max(y.mean(), 1e-9):5.1f}x  p = {p:.2g}")
        return dict(rule=lab, flagged=tp + fp, tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec)

    rows = []
    for lab, col in (("either finding (as first specified)", "finding"),
                     ("unlawful rejection of a bid", "unlawful_rejection"),
                     ("a bid that should have been rejected won", "should_reject")):
        y = a[col]
        say(f"\n  label: {lab}  (base rate {y.mean():.1%}, {int(y.sum()):,} tenders)")
        say(f"    model score: ROC AUC {roc_auc_score(y, score):.3f}, PR AUC {average_precision_score(y, score):.3f}; "
            f"simple rule 'cheapest bid lost': ROC AUC {roc_auc_score(y, a['cheapest_lost']):.3f}")
        for thr in (.1, .2, .35):
            rows.append(dict(label=col, **op(f"winner chance under {thr:.0%}", a["winner_p"] < thr, y)))
        rows.append(dict(label=col, **op("cheapest bid lost", a["cheapest_lost"] == 1, y)))
        cl = a[a["cheapest_lost"] == 1]
        if cl[col].nunique() == 2:
            say(f"    within the {len(cl):,} cheapest-lost tenders, does the model rank further? "
                f"ROC AUC {roc_auc_score(cl[col], 1 - cl['winner_p']):.3f}")
    pd.DataFrame(rows).to_csv(GOLD / "surprise_operating_points.csv", index=False)
    (GOLD / "surprise_awards.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote surprise_awards.txt, surprise_validation.csv in {GOLD}")


if __name__ == "__main__":
    main()
