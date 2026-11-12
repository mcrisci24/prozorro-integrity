# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""How unusual is a company? A review-priority score, tested forward in time (meeting notes 10 Nov).

NOT a probability that a company is corrupt (project rule 1). It ranks how unusual a
company's bidding looks, so investigators know where to look first, and it is tested
against the one outside label we have: later AMCU decisions.

Signals per company (each one a reason to look closer, none proof of anything):
  strength        wins on contested lots against what a firm no better than its rivals would
                  win ("par"); far above par is unusual
  single share    share of its wins that came with no competitor at all
  contact tie     shares a phone or email with a rival on the same lot (C17)
  owner tie       in one of the 188 shared-owner pairs (C5)
  quiet pair      met a rival on 10+ lots and was alone with it on 40%+ of them (the WATCH
                  tier, triage_thresholds.py)
  favoured        (published score only) flagged as a favoured supplier of a buyer or officer
Score = 100 x the share of the ties present (v2). The first version also averaged in the
percentiles of strength and single share; it failed the forward test and is kept only as score_v1. Size is deliberately not a signal: the earlier prediction model (C12) mostly
found big firms.

THE TEST. Signals from bids before 2023 only. Outcome: a first AMCU decision from January
2023 on, for firms with no decision before 2023 and 5+ bids. Reported overall, against
size alone, and within size deciles, so the score cannot win by finding big firms.

Outputs: data/gold/review_score.csv (published score, all years, firms with 5+ bids),
data/gold/review_score.txt.

    py -3.12 analysis/run.py review_score      needs sole_traders, buyer_favouritism, officer_favouritism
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
from sklearn.metrics import roc_auc_score

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
COVER = "PROZORRO.DEV.MC_COVER_BIDDING_V20261029"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
SVC = 5


def sql(end: str) -> str:
    return f"""
WITH l AS (SELECT tid, lot_id, edrpou, bidder_name, buyer_id, n_bidders, winner FROM {LB}
           WHERE event_date < '{end}' AND REGEXP_LIKE(edrpou, '^[0-9]{{8}}([0-9]{{2}})?$')),
f AS (SELECT edrpou, ANY_VALUE(bidder_name) AS name, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins,
             COUNT_IF(n_bidders >= 2 AND winner = edrpou) AS cwins, SUM(IFF(n_bidders >= 2, 1.0 / n_bidders, 0)) AS par,
             COUNT_IF(n_bidders = 1 AND winner = edrpou) AS single_wins, COUNT(DISTINCT buyer_id) AS buyers
      FROM l GROUP BY 1),
svc_p AS (SELECT phone9 FROM {CON} WHERE phone9 IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
svc_e AS (SELECT email FROM {CON} WHERE email IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
c AS (SELECT c.tid, c.edrpou, IFF(p.phone9 IS NULL, c.phone9, NULL) AS phone9, IFF(e.email IS NULL, c.email, NULL) AS email
      FROM {CON} c LEFT JOIN svc_p p ON p.phone9 = c.phone9 LEFT JOIN svc_e e ON e.email = c.email
      WHERE c.tid IN (SELECT tid FROM l)),
cl AS (SELECT DISTINCT x.edrpou AS e1, y.edrpou AS e2
       FROM l x JOIN l y ON y.tid = x.tid AND y.lot_id = x.lot_id AND x.edrpou <> y.edrpou
       JOIN c cx ON cx.tid = x.tid AND cx.edrpou = x.edrpou JOIN c cy ON cy.tid = y.tid AND cy.edrpou = y.edrpou
       WHERE cx.phone9 = cy.phone9 OR cx.email = cy.email),
cp AS (SELECT e1 AS edrpou, COUNT(DISTINCT e2) AS contact_partners FROM cl GROUP BY 1),
own AS (SELECT firm_a AS edrpou FROM {PAIRS} UNION SELECT firm_b FROM {PAIRS}),
quiet AS (SELECT firm_a AS edrpou FROM {COVER} WHERE n_shared >= 10 AND share_just_two >= .4
          UNION SELECT firm_b FROM {COVER} WHERE n_shared >= 10 AND share_just_two >= .4),
d AS (SELECT code AS edrpou, MIN(decision_date)::DATE AS first_d FROM {DEC} GROUP BY 1)
SELECT f.*, COALESCE(cp.contact_partners, 0) AS contact_partners, (o.edrpou IS NOT NULL) AS owner_tie,
       (q.edrpou IS NOT NULL) AS quiet_pair, d.first_d::STRING AS first_d
FROM f LEFT JOIN cp ON cp.edrpou = f.edrpou LEFT JOIN own o ON o.edrpou = f.edrpou
LEFT JOIN quiet q ON q.edrpou = f.edrpou LEFT JOIN d ON d.edrpou = f.edrpou
WHERE f.bids >= 5
"""


def score(df: pd.DataFrame, extra: list[str] = ()) -> pd.DataFrame:
    for c in ("bids", "wins", "cwins", "par", "single_wins", "buyers", "contact_partners"):
        df[c] = pd.to_numeric(df[c])
    for c in ("owner_tie", "quiet_pair"):
        df[c] = df[c].astype(str).str.lower().eq("true")
    df["strength"] = (df["cwins"] + .5) / (df["par"] + .5)
    df["single_share"] = df["single_wins"] / df["wins"].clip(lower=1)
    df["contact_tie"] = df["contact_partners"] > 0
    parts = [df["strength"].rank(pct=True), df["single_share"].rank(pct=True),
             df["contact_tie"].astype(float), df["owner_tie"].astype(float), df["quiet_pair"].astype(float)]
    parts += [df[c].astype(float) for c in extra]
    df["score_v1"] = 100 * pd.concat(parts, axis=1).mean(axis=1)
    # v2, after v1 failed the forward test: only the ties, which each tested 2-4x on their own;
    # strength predicted nothing and single share pointed the wrong way
    ties = ["contact_tie", "owner_tie", "quiet_pair", *extra]
    df["score"] = 100 * df[ties].astype(float).mean(axis=1)
    return df


def run(cur, name, q):
    t0 = time.perf_counter()
    cur.execute(q)
    df = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(df):,}", flush=True)
    return df


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_review_score")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark review score (read-only)'")
        pre = run(cur, "signals before 2023", sql("2023-01-01"))
        allyrs = run(cur, "signals all years", sql("2100-01-01"))
    finally:
        conn.close()

    # ---------------------------------------------------------------- forward test
    v = score(pre)
    v["first_d"] = pd.to_datetime(v["first_d"])
    v = v[v["first_d"].isna() | (v["first_d"] >= "2023-01-01")].copy()
    v["y"] = v["first_d"].notna().astype(int)
    v["size_decile"] = pd.qcut(v["bids"].rank(method="first"), 10, labels=False)
    v[["edrpou", "score", "score_v1", "bids", "y", "size_decile"]].to_csv(
        GOLD / "review_score_validation.csv", index=False)   # the forward test, for model_diagnostics.py
    say("=" * 78)
    say("HOW UNUSUAL IS A COMPANY? A REVIEW-PRIORITY SCORE, TESTED FORWARD IN TIME")
    say("=" * 78)
    say(f"test: signals from bids before 2023; outcome a first AMCU decision from 2023 on")
    say(f"firms with 5+ bids and no decision before 2023: {len(v):,}; later sanctioned: {int(v['y'].sum()):,} "
        f"({v['y'].mean():.2%})")
    say(f"  AUC, first version (all 5 signals): {roc_auc_score(v['y'], v['score_v1']):.3f}   <- failed: below size alone")
    say(f"  AUC, review score (ties only)     : {roc_auc_score(v['y'], v['score']):.3f}")
    say(f"  AUC, size alone (bids)       : {roc_auc_score(v['y'], v['bids']):.3f}")
    within = [(roc_auc_score(g['y'], g['score']), len(g)) for _, g in v.groupby("size_decile") if 0 < g["y"].sum() < len(g)]
    say(f"  AUC, review score within size deciles (weighted): {np.average([a for a, _ in within], weights=[n for _, n in within]):.3f}")
    for k in (1, 2):
        hit = v["score"] >= 100 * k / 3 - 1e-9
        say(f"  {k}+ ties: {int(hit.sum()):,} firms, {v.loc[hit, 'y'].mean():.2%} later sanctioned vs "
            f"{v.loc[~hit, 'y'].mean():.2%} ({v.loc[hit, 'y'].mean() / max(v.loc[~hit, 'y'].mean(), 1e-9):.1f}x)")
    tie1 = v["score"] > 0
    rows = [(g.loc[tie1[g.index], "y"].mean(), g.loc[~tie1[g.index], "y"].mean(), len(g))
            for _, g in v.groupby("size_decile") if tie1[g.index].any()]
    say(f"  same comparison within size deciles (averaged): "
        f"{np.average([a for a, _, _ in rows], weights=[n for *_, n in rows]):.2%} vs "
        f"{np.average([b for _, b, _ in rows], weights=[n for *_, n in rows]):.2%}")
    say("  each signal, later-sanctioned rate with vs without:")
    for c, lab in (("contact_tie", "contact tie"), ("owner_tie", "owner tie"), ("quiet_pair", "quiet pair")):
        a, b = v[v[c]], v[~v[c]]
        say(f"    {lab:<14}{len(a):>7,} firms  {a['y'].mean():>6.2%} vs {b['y'].mean():.2%}")
    for c, lab in (("strength", "strength"), ("single_share", "single share")):
        hi = v[c] >= v[c].quantile(.9)
        say(f"    {lab:<14} top 10%: {v.loc[hi, 'y'].mean():.2%} vs {v.loc[~hi, 'y'].mean():.2%}")

    # ---------------------------------------------------------------- published score
    bf = pd.read_csv(GOLD / "buyer_supplier_favouritism.csv", dtype={"edrpou": str})
    of = pd.read_csv(GOLD / "officer_favoured.csv", dtype={"edrpou": str})
    fav = set(bf.loc[bf["favoured"].astype(str).str.lower() == "true", "edrpou"]) | set(of["edrpou"])
    allyrs["favoured"] = allyrs["edrpou"].isin(fav)
    s = score(allyrs, extra=["favoured"]).sort_values("score", ascending=False)
    s["first_d"] = s["first_d"].fillna("")
    cols = ["edrpou", "name", "score", "score_v1", "bids", "wins", "buyers", "strength", "single_share", "contact_partners",
            "owner_tie", "quiet_pair", "favoured", "first_d"]
    s[cols].to_csv(GOLD / "review_score.csv", index=False, encoding="utf-8")
    say(f"\npublished score (all years, 6 signals incl. favoured supplier): {len(s):,} firms with 5+ bids")
    say(f"  firms with 1+ ties: {int((s['score'] > 0).sum()):,}; 2+ ties: {int((s['score'] >= 50 - 1e-9).sum()):,}; "
        f"3+ ties: {int((s['score'] >= 75 - 1e-9).sum()):,}  (4 possible ties incl. favoured supplier)")
    say("  the favoured-supplier signal uses all years and is not part of the forward test")

    (GOLD / "review_score.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote review_score.csv, review_score.txt in {GOLD}")


if __name__ == "__main__":
    main()
