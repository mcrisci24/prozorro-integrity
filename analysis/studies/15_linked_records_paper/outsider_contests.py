# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Close contests between a buyer's incumbent supplier and an outsider (paper v1, section 5).

An independent rebuild of the comparison behind the outsider penalty, from different code and a different build of
the bid data than the original estimate (study "Winning by Favour", run wbf_2026-09-27). Definitions follow that
design so the two can be compared:

  lot        one lot of an open tender (aboveThreshold, aboveThresholdUA, aboveThresholdEU) or a simplified
             procurement (belowThreshold), awarded on price alone (awardCriteria lowestCost), UAH, budget > 0,
             at least two bids that reached evaluation (status active or unsuccessful), one bid per firm
  contest    the two lowest final bids, from two different firms, with no tie at rank 1 or 2 and a gap of at most
             0.5 log points
  incumbent  the firm had at least one award from this buyer, by any method including direct contracts, dated
             before the tender was published (GOLD tender table, every method, plus competitive wins in the bid table)
  outsider   no such award; a mixed contest has exactly one incumbent among the two lowest bids
  x          log(incumbent's price / outsider's price); x > 0 means the outsider is the cheapest bid
  outcomes   rank-1 disqualified (the cheapest bid received an unsuccessful award decision); rank-1 lost (the lot
             went to another bidder); runner-up awarded
  decided    the buyer made at least one award decision on the lot

Periods: before the full-scale invasion (2020-04-19 to 2022-02-23), Resolution 1178 (2022-10-19 to 2025-12-31, the
original primary sample), and 2026 (1 Jan to 30 Sep, published after the original data were sealed).

The contest table is built and kept in the warehouse (PROZORRO.DEV.MC_PAPER_CONTESTS_V20261201). Only contests
within 0.15 log points of the cutoff come back, as narrow numeric columns with a hashed buyer id, for the local
linear estimates. Sample-flow counts are aggregated in the warehouse. Writes data/gold/paper/outsider_contests.json
and outsider_bins.csv.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

OUT = GOLD / "paper"
BIDS = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130C"
GOLD_T = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
TABLE = "PROZORRO.DEV.MC_PAPER_CONTESTS_V20261201"
METHODS = "('aboveThreshold', 'aboveThresholdUA', 'aboveThresholdEU', 'belowThreshold')"
WINDOW = 0.15

BUILD = f"""
CREATE TABLE IF NOT EXISTS {TABLE} AS
WITH b AS (
  SELECT tid, lot_id, bid_id, TRIM(edrpou) AS firm, TRIM(buyer_id) AS buyer, method, published,
         final_amount AS p, initial_amount AS pi, won, rejected, lot_awarded, lot_n_rejected
  FROM {BIDS}
  WHERE method IN {METHODS} AND criteria = 'lowestCost'
    AND COALESCE(budget_currency, 'UAH') = 'UAH' AND COALESCE(bid_currency, 'UAH') = 'UAH' AND budget > 0
    AND bid_status IN ('active', 'unsuccessful') AND final_amount > 0 AND buyer_id IS NOT NULL
    AND published >= '2020-04-19' AND published < '2026-10-01'),
r AS (SELECT b.*, COUNT(*) OVER (PARTITION BY tid, lot_id) AS n_bids,
             COUNT(DISTINCT firm) OVER (PARTITION BY tid, lot_id) AS n_firms,
             ROW_NUMBER() OVER (PARTITION BY tid, lot_id ORDER BY p, bid_id) AS rk
      FROM b),
lots AS (
  SELECT tid, lot_id, ANY_VALUE(buyer) AS buyer, ANY_VALUE(method) AS method, ANY_VALUE(published) AS published,
         MAX(n_bids) AS n_bids, MAX(n_firms) AS n_firms,
         MAX(IFF(rk = 1, firm, NULL)) AS f1, MAX(IFF(rk = 2, firm, NULL)) AS f2,
         MAX(IFF(rk = 1, p, NULL)) AS p1, MAX(IFF(rk = 2, p, NULL)) AS p2, MAX(IFF(rk = 3, p, NULL)) AS p3,
         MAX(IFF(rk = 1, pi, NULL)) AS pi1, MAX(IFF(rk = 2, pi, NULL)) AS pi2,
         MAX(IFF(rk = 1, rejected, NULL)) AS d1, MAX(IFF(rk = 1, won, NULL)) AS w1,
         MAX(IFF(rk = 2, won, NULL)) AS w2, MAX(IFF(rk = 2, rejected, NULL)) AS d2,
         MAX(lot_awarded) AS awarded, MAX(lot_n_rejected) AS n_rej
  FROM r GROUP BY 1, 2),
aw AS (
  SELECT TRIM(procurer_edrpou) AS buyer, TRIM(winning_supplier_edrpou) AS firm, date_awarded::TIMESTAMP_NTZ AS t
  FROM {GOLD_T} WHERE winning_supplier_edrpou IS NOT NULL AND date_awarded IS NOT NULL AND procurer_edrpou IS NOT NULL
  UNION ALL
  SELECT TRIM(buyer_id), TRIM(edrpou), active_date FROM {BIDS} WHERE won = 1 AND active_date IS NOT NULL),
first_aw AS (SELECT buyer, firm, MIN(t) AS first_t FROM aw GROUP BY 1, 2),
aw_f AS (SELECT firm, t, ROW_NUMBER() OVER (PARTITION BY firm ORDER BY t) AS cum FROM aw),
c0 AS (
  SELECT l.*, l.n_bids = l.n_firms AS one_bid_per_firm,
         (l.f1 <> l.f2) AS two_firms, (l.p1 < l.p2 AND (l.p3 IS NULL OR l.p2 < l.p3)) AS no_tie,
         LN(l.p2 / l.p1) AS gap, (COALESCE(l.awarded, 0) = 1 OR COALESCE(l.n_rej, 0) > 0) AS decided,
         IFF(a1.first_t < l.published, 1, 0) AS inc1, IFF(a2.first_t < l.published, 1, 0) AS inc2
  FROM lots l
  LEFT JOIN first_aw a1 ON a1.buyer = l.buyer AND a1.firm = l.f1
  LEFT JOIN first_aw a2 ON a2.buyer = l.buyer AND a2.firm = l.f2
  WHERE l.n_bids >= 2),
k AS (SELECT tid, lot_id, 1 AS r, f1 AS firm, published FROM c0 UNION ALL SELECT tid, lot_id, 2, f2, published FROM c0),
ex AS (SELECT k.tid, k.lot_id, k.r, COALESCE(a.cum, 0) AS prior_awards
       FROM k ASOF JOIN aw_f a MATCH_CONDITION (k.published > a.t) ON a.firm = k.firm),
exw AS (SELECT tid, lot_id, MAX(IFF(r = 1, prior_awards, NULL)) AS exp1, MAX(IFF(r = 2, prior_awards, NULL)) AS exp2
        FROM ex GROUP BY 1, 2)
SELECT c0.*, COALESCE(e.exp1, 0) AS exp1, COALESCE(e.exp2, 0) AS exp2,
       CASE WHEN c0.published < '2022-02-24' THEN 'prewar'
            WHEN c0.published < '2022-10-19' THEN 'invasion_to_1178'
            WHEN c0.published < '2026-01-01' THEN 'res1178'
            ELSE 'y2026' END AS period
FROM c0 LEFT JOIN exw e ON e.tid = c0.tid AND e.lot_id = c0.lot_id
"""

FLOW = f"""
SELECT period,
       COUNT(*) AS lots_2plus_bids,
       COUNT_IF(one_bid_per_firm) AS one_bid_per_firm,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie) AS no_ties,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5) AS gap_le_05,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided) AS decided,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided AND inc1 + inc2 = 1) AS mixed,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided AND inc1 + inc2 = 2) AS both_incumbent,
       COUNT_IF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided AND inc1 + inc2 = 0) AS both_outsider,
       COUNT(DISTINCT IFF(one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided AND inc1 + inc2 = 1, buyer, NULL)) AS mixed_buyers
FROM {TABLE} GROUP BY 1 ORDER BY 1"""

# all decided lots (no bandwidth): who is cheapest, and how often the cheapest bid loses
DESCR = f"""
SELECT period, inc1 AS cheapest_is_incumbent, COUNT(*) AS lots,
       AVG(COALESCE(d1, 0)) AS rank1_disqualified, AVG(IFF(COALESCE(w1, 0) = 1, 0, 1)) AS rank1_not_awarded
FROM {TABLE}
WHERE one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided
GROUP BY 1, 2 ORDER BY 1, 2"""

PULL = f"""
SELECT ABS(HASH(buyer)) % 100000000 AS buyer_h, period, method, YEAR(published) AS yr, n_bids,
       IFF(inc1 + inc2 = 1, 'mixed', IFF(inc1 + inc2 = 0, 'outsiders', 'incumbents')) AS kind,
       -- mixed: x = log(incumbent price / outsider price), > 0 when the outsider is cheapest
       IFF(inc1 + inc2 = 1, IFF(inc1 = 1, LN(p1 / p2), LN(p2 / p1)), NULL) AS x,
       IFF(inc1 + inc2 = 1 AND pi1 > 0 AND pi2 > 0, IFF(inc1 = 1, LN(pi1 / pi2), LN(pi2 / pi1)), NULL) AS x_sealed,
       -- outsider-only contests: experience placebo, x = log(experienced price / inexperienced price)
       IFF(inc1 + inc2 = 0 AND ((exp1 >= 10 AND exp2 <= 2) OR (exp2 >= 10 AND exp1 <= 2)),
           IFF(exp1 >= 10, LN(p1 / p2), LN(p2 / p1)), NULL) AS x_exp,
       COALESCE(d1, 0) AS rank1_disq, IFF(COALESCE(w1, 0) = 1, 0, 1) AS rank1_lost, COALESCE(w2, 0) AS runner_up_awarded,
       IFF(inc1 = 1, exp2, exp1) AS outsider_prior_awards, IFF(inc1 = 1, exp1, exp2) AS incumbent_prior_awards
FROM {TABLE}
WHERE one_bid_per_firm AND two_firms AND no_tie AND gap <= {WINDOW} AND decided
  AND (inc1 + inc2 = 1 OR (inc1 + inc2 = 0 AND ((exp1 >= 10 AND exp2 <= 2) OR (exp2 >= 10 AND exp1 <= 2))))
LIMIT 1500000"""


# ── local linear regression discontinuity, triangular kernel, standard errors clustered by buyer ───────────────────
def _side(x, y, w):
    X = np.column_stack([np.ones_like(x), x])
    A = (X * w[:, None]).T @ X
    beta = np.linalg.solve(A, (X * w[:, None]).T @ y)
    e = y - X @ beta
    return beta, np.linalg.inv(A), X * (w * e)[:, None]


def rd(df, xcol="x", ycol="rank1_disq", h=0.031, c=0.0, side=None):
    d = df[df[xcol].notna()]
    x = d[xcol].to_numpy() - c
    keep = np.abs(x) < h
    if side == "left":                       # placebo cutoffs use one side's data only
        keep &= d[xcol].to_numpy() < 0
    if side == "right":
        keep &= d[xcol].to_numpy() > 0
    d, x = d[keep], x[keep]
    y = d[ycol].to_numpy().astype(float)
    g = d["buyer_h"].to_numpy()
    w = 1 - np.abs(x) / h
    R, L = x >= 0, x < 0
    if R.sum() < 30 or L.sum() < 30:
        return {"n_left": int(L.sum()), "n_right": int(R.sum()), "estimate": None}
    bR, iR, sR = _side(x[R], y[R], w[R])
    bL, iL, sL = _side(x[L], y[L], w[L])
    # cluster sums of the scores; a buyer can appear on both sides, so the cross term stays
    SR = pd.DataFrame(sR, columns=["a", "b"]).groupby(g[R]).sum()
    SL = pd.DataFrame(sL, columns=["a", "b"]).groupby(g[L]).sum()
    S = SR.join(SL, how="outer", lsuffix="R", rsuffix="L").fillna(0.0)
    G = len(S)
    uR, uL = S[["aR", "bR"]].to_numpy(), S[["aL", "bL"]].to_numpy()
    gR, gL = (iR @ uR.T)[0], (iL @ uL.T)[0]          # each buyer's influence on each intercept
    var = (G / (G - 1)) * np.sum((gR - gL) ** 2)
    est = bR[0] - bL[0]
    se = float(np.sqrt(var))
    return {"estimate": float(est), "se": se, "ci_lo": float(est - 1.96 * se), "ci_hi": float(est + 1.96 * se),
            "left": float(bL[0]), "right": float(bR[0]), "n_left": int(L.sum()), "n_right": int(R.sum()),
            "buyers": int(G), "h": h}


def diff_means(df, xcol="x", ycol="rank1_disq", h=0.01):
    d = df[df[xcol].notna() & (df[xcol].abs() < h)]
    r, l = d[d[xcol] >= 0], d[d[xcol] < 0]
    gr = r.groupby("buyer_h")[ycol].agg(["sum", "count"])
    gl = l.groupby("buyer_h")[ycol].agg(["sum", "count"])
    mr, ml = gr["sum"].sum() / gr["count"].sum(), gl["sum"].sum() / gl["count"].sum()
    S = gr.join(gl, how="outer", lsuffix="R", rsuffix="L").fillna(0)
    u = (S["sumR"] - mr * S["countR"]) / S["countR"].sum() - (S["sumL"] - ml * S["countL"]) / S["countL"].sum()
    se = float(np.sqrt(len(S) / (len(S) - 1) * np.sum(u ** 2)))
    return {"estimate": float(mr - ml), "se": se, "ci_lo": float(mr - ml - 1.96 * se), "ci_hi": float(mr - ml + 1.96 * se),
            "left": float(ml), "right": float(mr), "n_left": int(len(l)), "n_right": int(len(r)), "h": h}


def main():
    import snowflake.connector
    OUT.mkdir(parents=True, exist_ok=True)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
    log = []

    def q(label, sql, fetch=True):
        t = time.time()
        cur.execute(sql)
        out = None
        if fetch:
            out = cur.fetch_pandas_all()
            out.columns = [c.lower() for c in out.columns]
        log.append({"step": label, "qid": cur.sfqid, "seconds": round(time.time() - t, 1),
                    "rows": None if out is None else len(out)})
        print(f"-- {label}: qid {cur.sfqid}, {time.time() - t:.1f}s", flush=True)
        return out

    q("build contest table", BUILD, fetch=False)
    flow = q("sample flow", FLOW)
    descr = q("all decided lots", DESCR)
    d = q("contests near the cutoff", PULL)
    con.close()
    assert len(d) < 1_500_000, "pull hit its cap"
    for c in ("x", "x_sealed", "x_exp"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    mixed = d[d.kind == "mixed"]
    res = {"table": TABLE, "bids": BIDS, "flow": flow.to_dict("records"), "all_decided_lots": descr.to_dict("records")}

    P = mixed[mixed.period == "res1178"]
    main_ = {}
    for y in ("rank1_disq", "rank1_lost", "runner_up_awarded"):
        main_[y] = {f"h{h}": rd(P, ycol=y, h=h) for h in (0.01, 0.02, 0.031, 0.05, 0.1)}
        main_[y]["diff_means_1pct"] = diff_means(P, ycol=y, h=0.01)
    res["res1178"] = main_
    res["periods"] = {p: {y: rd(mixed[mixed.period == p], ycol=y) for y in ("rank1_disq", "rank1_lost")}
                      for p in ("prewar", "invasion_to_1178", "res1178", "y2026")}
    res["by_method"] = {m: rd(P[P.method == m]) for m in sorted(P.method.unique())}
    res["by_year"] = {int(yv): rd(P[P.yr == yv]) for yv in sorted(P.yr.unique())}
    cuts = [0, 1, 10, 100, np.inf]
    res["by_outsider_experience"] = {
        f"{lo}-{hi - 1 if np.isfinite(hi) else 'plus'}": rd(P[(P.outsider_prior_awards >= lo) & (P.outsider_prior_awards < hi)])
        for lo, hi in zip(cuts[:-1], cuts[1:])}
    res["by_bids"] = {"2": rd(P[P.n_bids == 2]), "3-4": rd(P[P.n_bids.between(3, 4)]), "5+": rd(P[P.n_bids >= 5])}
    res["sealed_running_variable"] = {"res1178": rd(P, xcol="x_sealed"), "y2026": rd(mixed[mixed.period == "y2026"], xcol="x_sealed"),
                                      "n_with_sealed": int(P.x_sealed.notna().sum())}
    res["placebo_cutoffs"] = {f"{c:+.2f}": rd(P, c=c, side="left" if c < 0 else "right") for c in (-0.06, -0.04, 0.04, 0.06)}
    E = d[(d.kind == "outsiders") & (d.period == "res1178")]
    res["experience_placebo"] = {"res1178": rd(E, xcol="x_exp"), "note": "outsider-only contests; x > 0 means the inexperienced firm (0-2 prior awards anywhere) is cheapest, against one with 10+"}
    # density at the cutoff: contests just either side
    near = P[P.x.abs() < 0.005]
    res["density_0.5pct"] = {"left": int((near.x < 0).sum()), "right": int((near.x >= 0).sum())}
    # binned means for the figure
    bins = np.arange(-WINDOW, WINDOW + 1e-9, 0.005)
    P2 = P.assign(bin=pd.cut(P.x, bins, right=False))
    bm = P2.groupby("bin", observed=True).agg(n=("rank1_disq", "size"), disq=("rank1_disq", "mean"),
                                              lost=("rank1_lost", "mean")).reset_index()
    bm["mid"] = bm["bin"].map(lambda iv: round(iv.mid, 4))
    bm[["mid", "n", "disq", "lost"]].to_csv(OUT / "outsider_bins.csv", index=False)
    res["n_pulled"] = int(len(d))
    res["queries"] = log
    (OUT / "outsider_contests.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    r = res["res1178"]["rank1_disq"]["h0.031"]
    print(f"Res.1178 rank-1 disqualified: {100*r['left']:.1f}% (incumbent cheapest) vs {100*r['right']:.1f}% (outsider cheapest), "
          f"jump {100*r['estimate']:+.1f} pp [{100*r['ci_lo']:.1f}, {100*r['ci_hi']:.1f}], n {r['n_left']:,}/{r['n_right']:,}, buyers {r['buyers']:,}")
    print(flow.to_string())


if __name__ == "__main__":
    main()
