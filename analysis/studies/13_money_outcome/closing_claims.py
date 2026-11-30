# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Verify the four numbers on the presentation's closing slide, with populations, sample sizes and uncertainty.

    57% vs 25%   companies in the high-risk band whose public-contract revenue fell 80%+ the next year (back-test)
    34% vs 15%   how often the cheapest bid lost when the buyer had never awarded the firm a contract, vs had before
    55% vs 29%   company-years with a public AMCU bid-rigging decision whose public revenue fell 80%+ the next year
    8.4x         recurring rival pairs sharing an owner: both firms named in AMCU decisions, vs other recurring pairs

Intervals: Wilson for single rates; bootstrap over companies (claims 1 and 3) or buyers (claim 2), so repeated
company-years or lots of one buyer do not count as independent. Claim 4 also checks whether the decisions came after the
pair first bid together, which is what "later" on the slide would require.

    py -3.12 analysis/run.py closing_claims
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revenue_collapse as RC  # noqa: E402

OUT = RC.OUT / "closing_claims.json"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED"
REPS = 1000


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float((c - h) / d), float((c + h) / d)


def cluster_boot(groups: np.ndarray, fn, reps: int = REPS, seed: int = 11) -> tuple[float, float]:
    """95% interval of fn(index array) over a bootstrap of clusters."""
    rng = np.random.default_rng(seed)
    order = np.argsort(groups, kind="stable")
    g_sorted = groups[order]
    starts = np.r_[0, np.flatnonzero(g_sorted[1:] != g_sorted[:-1]) + 1]
    ends = np.r_[starts[1:], len(g_sorted)]
    blocks = [order[s:e] for s, e in zip(starts, ends)]
    vals = []
    for _ in range(reps):
        pick = rng.integers(0, len(blocks), len(blocks))
        vals.append(fn(np.concatenate([blocks[i] for i in pick])))
    return float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))


def claim_revenue() -> dict:
    """Claims 1 and 3 from the firm-year panel (same model and split as revenue_collapse.py)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    allrows = RC.features(pd.read_csv(RC.PANEL, dtype={"firm": str}))
    df = allrows[allrows["y"] < RC.LATEST].reset_index(drop=True)
    tr, te = df[df["y"].isin(RC.TRAIN_YEARS)], df[df["y"].isin(RC.TEST_YEARS)].reset_index(drop=True)
    cols = RC.BASE + RC.SIGNALS
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(tr[cols], tr["collapse"].values)
    p = m.predict_proba(te[cols])[:, 1]
    high = pd.Series(p).rank(pct=True).values > 0.90
    y = te["collapse"].values
    firms = te["firm"].values
    k, n = int(y[high].sum()), int(high.sum())
    c1 = {"claim": "57% vs 25%",
          "outcome": "public-contract revenue next year below 20% of this year's (an 80%+ fall, exit included)",
          "population": "companies (8-digit codes) with at least 1M UAH of awarded public contracts in the year (GOLD, nominal UAH)",
          "timeframe": "test years 2023 and 2024 (outcomes measured in 2024 and 2025); model trained on 2017-2022",
          "validation": "temporal holdout: one logistic regression fitted on 2017-2022, applied once to 2023-2024; band = top 10% of test predictions",
          "flagged_n": n, "flagged_collapsed": k, "rate_high": k / n, "rate_high_wilson": wilson(k, n),
          "rate_high_firm_bootstrap": cluster_boot(firms, lambda i: y[i][high[i]].mean()),
          "baseline_n": int(len(y)), "baseline_rate": float(y.mean()), "baseline_firm_bootstrap": cluster_boot(firms, lambda i: y[i].mean()),
          "difference_pp_firm_bootstrap": cluster_boot(firms, lambda i: 100 * (y[i][high[i]].mean() - y[i].mean())),
          "by_year": {int(yr): {"flagged_n": int((high & (te["y"].values == yr)).sum()),
                                "rate_high": float(y[high & (te["y"].values == yr)].mean()),
                                "baseline": float(y[te["y"].values == yr].mean())} for yr in RC.TEST_YEARS}}
    a = df["amcu_known"].values == 1
    yy = df["collapse"].values
    fy = df["firm"].values
    k3, n3 = int(yy[a].sum()), int(a.sum())
    orr, _, _ = RC.mh_odds(df, "amcu_known")
    c3 = {"claim": "55% vs 29%",
          "outcome": c1["outcome"],
          "population": "company-years in the same panel, 2017-2024; signal = an AMCU bid-rigging decision naming the company public by the end of the year (point-in-time register)",
          "timeframe": "years 2017-2024, outcomes 2018-2025",
          "validation": "descriptive association over all labeled years (not a holdout test); Mantel-Haenszel odds ratio within revenue quintile x year",
          "flagged_n": n3, "flagged_companies": int(pd.Series(fy[a]).nunique()), "flagged_collapsed": k3,
          "rate_flagged": k3 / n3, "rate_flagged_wilson": wilson(k3, n3),
          "rate_flagged_firm_bootstrap": cluster_boot(fy, lambda i: yy[i][a[i]].mean()),
          "other_n": int((~a).sum()), "rate_other": float(yy[~a].mean()),
          "difference_pp_firm_bootstrap": cluster_boot(fy, lambda i: 100 * (yy[i][a[i]].mean() - yy[i][~a[i]].mean())),
          "mh_odds_ratio": orr,
          "test_years_only": {"flagged_n": int((a & df["y"].isin(RC.TEST_YEARS).values).sum()),
                              "rate_flagged": float(yy[a & df["y"].isin(RC.TEST_YEARS).values].mean()),
                              "rate_other": float(yy[~a & df["y"].isin(RC.TEST_YEARS).values].mean())}}
    return {"c1": c1, "c3": c3}


def claim_warehouse() -> dict:
    """Claims 2 and 4 from the live warehouse tables."""
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    log = []

    def q(step, sql):
        t0 = time.time(); cur.execute(sql)
        out = pd.concat(list(cur.fetch_pandas_batches()), ignore_index=True)
        out.columns = [c.lower() for c in out.columns]
        log.append({"step": step, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(out)})
        return out

    nc = q("newcomer by buyer, year, procedure", f"""
WITH l AS (SELECT buyer_id, lot_id, edrpou, amount, winner, event_date, method FROM {LB}),
lots AS (SELECT lot_id, ANY_VALUE(buyer_id) AS b, ANY_VALUE(method) AS m, MIN(amount) AS mn, COUNT(*) AS n, COUNT(amount) AS np,
                ANY_VALUE(winner) AS w, MIN(event_date) AS d
         FROM l GROUP BY 1 HAVING n >= 2 AND n = np AND ANY_VALUE(winner) IS NOT NULL),
ch AS (SELECT lots.lot_id, lots.b, lots.m, l.edrpou AS c, lots.w, lots.d FROM l JOIN lots ON lots.lot_id = l.lot_id AND l.amount = lots.mn
       QUALIFY ROW_NUMBER() OVER (PARTITION BY lots.lot_id ORDER BY l.edrpou) = 1),
fw AS (SELECT buyer_id AS b, winner AS f, MIN(event_date) AS fw FROM {LB} WHERE winner IS NOT NULL GROUP BY 1, 2)
SELECT ch.b, YEAR(ch.d) AS y, ch.m, IFF(fw.fw < ch.d, 'familiar', 'new') AS kind, COUNT(*) AS lots, SUM(IFF(ch.c <> ch.w, 1, 0)) AS lost
FROM ch LEFT JOIN fw ON fw.b = ch.b AND fw.f = ch.c GROUP BY 1, 2, 3, 4""")
    for c in ("lots", "lost", "y"):
        nc[c] = pd.to_numeric(nc[c])
    tot = nc.groupby("kind")[["lots", "lost"]].sum()
    rate = (tot["lost"] / tot["lots"]).to_dict()
    # buyer-clustered bootstrap on buyer x kind totals
    bk = nc.groupby(["b", "kind"])[["lots", "lost"]].sum().unstack(fill_value=0)
    L, S = bk["lots"].values, bk["lost"].values
    kinds = list(bk["lots"].columns)
    rng = np.random.default_rng(5)
    boots = []
    for _ in range(REPS):
        i = rng.integers(0, len(L), len(L))
        tl, ts = L[i].sum(0), S[i].sum(0)
        boots.append(ts / tl)
    boots = np.array(boots)
    ci = {k: (float(np.percentile(boots[:, j], 2.5)), float(np.percentile(boots[:, j], 97.5))) for j, k in enumerate(kinds)}
    jn, jf = kinds.index("new"), kinds.index("familiar")
    by_year = nc.groupby(["y", "kind"])[["lots", "lost"]].sum()
    by_year = {f"{int(y)}_{k}": {"lots": int(r["lots"]), "rate": float(r["lost"] / r["lots"])} for (y, k), r in by_year.iterrows()}
    by_method = nc.groupby(["m", "kind"])[["lots", "lost"]].sum()
    by_method = {f"{m}_{k}": {"lots": int(r["lots"]), "rate": float(r["lost"] / r["lots"])} for (m, k), r in by_method.iterrows() if r["lots"] >= 2000}
    c2 = {"claim": "34% vs 15%",
          "outcome": "the lowest-priced bid on the lot was not the winner",
          "population": "competitive lots in the live lot-bid table with 2+ bids, every bid priced and a recorded winner; 'familiar' = the cheapest bidder had won a contract from this buyer on an earlier date",
          "timeframe": f"lot dates {int(nc['y'].min())}-{int(nc['y'].max())} (all years in the live table)",
          "validation": "descriptive national rates, no model; buyer-clustered bootstrap",
          "lots_new": int(tot.loc["new", "lots"]), "rate_new": rate["new"], "rate_new_buyer_bootstrap": ci["new"],
          "lots_familiar": int(tot.loc["familiar", "lots"]), "rate_familiar": rate["familiar"], "rate_familiar_buyer_bootstrap": ci["familiar"],
          "ratio": rate["new"] / rate["familiar"],
          "ratio_buyer_bootstrap": (float(np.percentile(boots[:, jn] / boots[:, jf], 2.5)), float(np.percentile(boots[:, jn] / boots[:, jf], 97.5))),
          "buyers": int(len(L)), "by_year": by_year, "by_procedure": by_method}

    pr = q("shared-owner pairs vs all recurring pairs", """
SELECT 'strict' AS grp, COUNT(*) AS pairs, COUNT_IF(BOTH_SANCTIONED) AS both FROM PROZORRO.DEV.MC_V_STRICT_PAIRS
UNION ALL SELECT 'all', COUNT(*), COUNT_IF(BOTH_SANCTIONED) FROM PROZORRO.DEV.MC_V_PAIR_FEATURES""").set_index("grp")
    tm = q("timing of decisions vs first co-bid (strict pairs, both sanctioned)", """
WITH d AS (SELECT code, MIN(TRY_TO_DATE(decision_date::STRING)) AS first_dd FROM PROZORRO.DEV.MC_V_AMCU_DECISIONS_LATEST GROUP BY 1)
SELECT p.FIRM_A, p.FIRM_B, TRY_TO_DATE(LEFT(p.FIRST_TOGETHER, 10)) AS first_together, da.first_dd AS dd_a, db.first_dd AS dd_b
FROM PROZORRO.DEV.MC_V_STRICT_PAIRS p
LEFT JOIN d da ON da.code = p.FIRM_A LEFT JOIN d db ON db.code = p.FIRM_B
WHERE p.BOTH_SANCTIONED""")
    for c in ("first_together", "dd_a", "dd_b"):
        tm[c] = pd.to_datetime(tm[c])
    last_dd = tm[["dd_a", "dd_b"]].max(axis=1)
    first_dd = tm[["dd_a", "dd_b"]].min(axis=1)
    ks, ns = int(pr.loc["strict", "both"]), int(pr.loc["strict", "pairs"])
    ka, na = int(pr.loc["all", "both"]), int(pr.loc["all", "pairs"])
    # pairs outside the strict set, as the comparison group
    ko, no = ka - ks, na - ns
    rs, ro = ks / ns, ko / no
    lo, hi = wilson(ks, ns)
    c4 = {"claim": "8.4x",
          "outcome": "both firms of the pair are named in AMCU bid-rigging decisions (current register, any date)",
          "population": "recurring co-bidding pairs; 'shared owner' = the 188-pair strict set (a rare registered owner name in common)",
          "timeframe": "co-bidding 2019-2026; AMCU decisions as in the latest register snapshot",
          "validation": "cross-sectional comparison (Fisher test in C2); no temporal holdout",
          "strict_pairs": ns, "strict_both": ks, "rate_strict": rs, "rate_strict_wilson": (lo, hi),
          "all_pairs": na, "all_both": ka, "rate_all": ka / na,
          "other_pairs": no, "other_both": ko, "rate_other": ro,
          "lift_vs_all": rs / (ka / na), "lift_vs_other": rs / ro,
          "lift_range_from_wilson_vs_all": (lo / (ka / na), hi / (ka / na)),
          "timing_both_sanctioned": {"pairs": int(len(tm)),
                                     "both_decisions_after_first_cobid": int((first_dd > tm["first_together"]).sum()),
                                     "at_least_one_decision_before_first_cobid": int((first_dd <= tm["first_together"]).sum()),
                                     "missing_dates": int(tm[["first_together", "dd_a", "dd_b"]].isna().any(axis=1).sum())}}
    return {"c2": c2, "c4": c4, "queries": log}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = claim_revenue()
    res.update(claim_warehouse())
    OUT.write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    c1, c2, c3, c4 = res["c1"], res["c2"], res["c3"], res["c4"]
    print(f"1  high band {c1['rate_high']:.1%} (n={c1['flagged_n']:,}, firm CI {c1['rate_high_firm_bootstrap'][0]:.1%}-{c1['rate_high_firm_bootstrap'][1]:.1%}) "
          f"vs base {c1['baseline_rate']:.1%} (n={c1['baseline_n']:,}); by year {c1['by_year']}")
    print(f"2  new {c2['rate_new']:.1%} (n={c2['lots_new']:,}, buyer CI {c2['rate_new_buyer_bootstrap'][0]:.1%}-{c2['rate_new_buyer_bootstrap'][1]:.1%}) "
          f"vs familiar {c2['rate_familiar']:.1%} (n={c2['lots_familiar']:,}, CI {c2['rate_familiar_buyer_bootstrap'][0]:.1%}-{c2['rate_familiar_buyer_bootstrap'][1]:.1%}); {c2['timeframe']}")
    print(f"3  AMCU {c3['rate_flagged']:.1%} (n={c3['flagged_n']:,} company-years, {c3['flagged_companies']:,} companies, firm CI "
          f"{c3['rate_flagged_firm_bootstrap'][0]:.1%}-{c3['rate_flagged_firm_bootstrap'][1]:.1%}) vs {c3['rate_other']:.1%}; MH OR {c3['mh_odds_ratio']:.2f}; test years {c3['test_years_only']}")
    print(f"4  strict {c4['strict_both']}/{c4['strict_pairs']} = {c4['rate_strict']:.1%} (Wilson {c4['rate_strict_wilson'][0]:.1%}-{c4['rate_strict_wilson'][1]:.1%}) "
          f"vs all {c4['all_both']:,}/{c4['all_pairs']:,} = {c4['rate_all']:.2%}: {c4['lift_vs_all']:.1f}x (range {c4['lift_range_from_wilson_vs_all'][0]:.1f}-{c4['lift_range_from_wilson_vs_all'][1]:.1f}x); "
          f"timing {c4['timing_both_sanctioned']}")
    print(json.dumps(res["queries"]))


if __name__ == "__main__":
    main()
