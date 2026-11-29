# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does a company's public-contract revenue collapse next year, and did our integrity signals see it coming?

The money outcome for lenders, guarantors, investors and insurers. A firm-year panel is built in the warehouse
from every awarded contract (GOLD, one row per tender, 2016-2025): revenue, number of buyers, the top buyer's
share, the direct-award share, last year's revenue, age. Four integrity signals are attached as they were known
at the end of each year:

    amcu_known     an AMCU bid-rigging decision against the firm was public (point-in-time register)
    owner_link     the firm repeatedly bid against a firm with the same registered owner (strict pairs)
    contact_link   the firm repeatedly bid against a firm sharing a rare phone or email (used by 2-5 firms)
    dasu_violation DASU found a violation on a tender the firm won (competitive lots only)

Outcome: collapse = next year's revenue is below 20% of this year's (an 80% fall, exit included), among
companies (8-digit codes, so no sole traders) with at least 1M UAH this year.

Back-test: logistic regression trained on 2017-2022, tested once on 2023-2024 (outcomes 2024-2025). The
baseline uses only what a lender already sees (size, buyers, dependence, growth, age); the full model adds the
four signals. The question is whether the signals add anything, so both are reported.

Limits: ownership and contacts come from today's register and bids, so the two link signals are not strictly
point-in-time; a collapse can be benign (a project ends, a firm leaves public work). This is a reason to look,
never a forecast of default.

    py -3.12 analysis/run.py revenue_collapse
"""
from __future__ import annotations

import json
import sys as _sys
import time
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = GOLD / "money"
PANEL = OUT / "firm_year_panel.csv.gz"
RESULTS = OUT / "revenue_collapse_results.json"
SCORES = OUT / "collapse_scores_2025.csv"   # the latest complete year, scored for the business tools
LATEST = 2025
TRAIN_YEARS, TEST_YEARS = range(2017, 2023), (2023, 2024)
BASE = ["log_rev", "log_contracts", "log_buyers", "top_share", "direct_share", "growth", "new_firm", "age"]
SIGNALS = ["amcu_known", "owner_link", "contact_link", "dasu_violation"]

SQL = r"""
WITH g AS (
  SELECT WINNING_SUPPLIER_EDRPOU AS s, PROCURER_EDRPOU AS b, YEAR(DATE_CREATED) AS y,
         COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT, 0), WINNING_AWARD_AMOUNT) AS v,
         IFF(PROCUREMENT_METHOD_TYPE IN ('reporting', 'negotiation', 'negotiation.quick'), 1, 0) AS d
  FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS
  WHERE WINNING_SUPPLIER_EDRPOU RLIKE '[0-9]{8}' AND WINNING_SUPPLIER_EDRPOU NOT IN ('88888888', '00000000')
    AND STATUS NOT IN ('cancelled', 'unsuccessful') AND YEAR(DATE_CREATED) BETWEEN 2016 AND 2025),
g2 AS (SELECT * FROM g WHERE v > 0 AND v < 5e10),
sb AS (SELECT s, y, b, SUM(v) AS bv FROM g2 GROUP BY 1, 2, 3),
fy AS (SELECT s, y, SUM(bv) AS rev, COUNT(*) AS n_buyers, MAX(bv) / SUM(bv) AS top_share FROM sb GROUP BY 1, 2),
fd AS (SELECT s, y, SUM(d * v) / SUM(v) AS direct_share, COUNT(*) AS n_contracts FROM g2 GROUP BY 1, 2),
pan AS (
  SELECT fy.s, fy.y, fy.rev, fy.n_buyers, fy.top_share, fd.direct_share, fd.n_contracts,
         LAG(fy.rev) OVER (PARTITION BY fy.s ORDER BY fy.y) AS prev_rev, LAG(fy.y) OVER (PARTITION BY fy.s ORDER BY fy.y) AS prev_y,
         LEAD(fy.rev) OVER (PARTITION BY fy.s ORDER BY fy.y) AS next_rev, LEAD(fy.y) OVER (PARTITION BY fy.s ORDER BY fy.y) AS next_y,
         MIN(fy.y) OVER (PARTITION BY fy.s) AS first_y
  FROM fy JOIN fd ON fd.s = fy.s AND fd.y = fy.y),
amcu AS (SELECT CODE AS firm, MIN(IFF(LEFT_CENSORED, DATEADD(day, 30, DD), FIRST_SEEN)) AS known
         FROM PROZORRO.DEV.MC_AMCU_PIT_V20261124 GROUP BY 1),
own AS (SELECT firm, MIN(TRY_TO_DATE(LEFT(ft, 10))) AS first_t FROM (
          SELECT FIRM_A AS firm, FIRST_TOGETHER AS ft FROM PROZORRO.DEV.MC_V_STRICT_PAIRS
          UNION ALL SELECT FIRM_B, FIRST_TOGETHER FROM PROZORRO.DEV.MC_V_STRICT_PAIRS) GROUP BY 1),
con AS (SELECT DISTINCT firm, v FROM (
          SELECT EDRPOU AS firm, PHONE9 AS v FROM PROZORRO.DEV.MC_BID_CONTACTS_LIVE WHERE PHONE9 IS NOT NULL
          UNION ALL SELECT EDRPOU, LOWER(EMAIL) FROM PROZORRO.DEV.MC_BID_CONTACTS_LIVE WHERE EMAIL IS NOT NULL AND EMAIL LIKE '%@%')
        WHERE firm RLIKE '[0-9]{8}'),
rare AS (SELECT v FROM con GROUP BY v HAVING COUNT(DISTINCT firm) BETWEEN 2 AND 5),
cp AS (SELECT DISTINCT a.firm AS fa, b.firm AS fb FROM con a JOIN con b ON a.v = b.v AND a.firm < b.firm
       WHERE a.v IN (SELECT v FROM rare)),
cpf AS (SELECT cp.fa, cp.fb, TRY_TO_DATE(LEFT(p.FIRST_TOGETHER, 10)) AS ft FROM cp
        JOIN PROZORRO.DEV.MC_V_PAIR_FEATURES p
          ON (p.FIRM_A = cp.fa AND p.FIRM_B = cp.fb) OR (p.FIRM_A = cp.fb AND p.FIRM_B = cp.fa)),
clink AS (SELECT firm, MIN(ft) AS first_t FROM (SELECT fa AS firm, ft FROM cpf UNION ALL SELECT fb, ft FROM cpf) GROUP BY 1),
dasu AS (SELECT lb.WINNER AS firm,
                MIN(COALESCE(TRY_TO_DATE(m.RAW_DATA:conclusion:dateCreated::STRING),
                             DATEADD(day, 90, TRY_TO_DATE(m.RAW_DATA:dateCreated::STRING)))) AS known
         FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m
         JOIN (SELECT DISTINCT TID, WINNER FROM PROZORRO.DEV.MC_LOT_BIDS_LIVE WHERE WINNER IS NOT NULL) lb
           ON lb.TID = m.RAW_DATA:tender_id::STRING
         WHERE ARRAY_SIZE(m.RAW_DATA:conclusion:violationType) > 0
         GROUP BY 1)
SELECT pan.s AS firm, pan.y, pan.rev, pan.n_buyers, pan.top_share, pan.direct_share, pan.n_contracts,
       IFF(pan.prev_y = pan.y - 1, pan.prev_rev, 0) AS rev_prev,
       IFF(pan.next_y = pan.y + 1, pan.next_rev, 0) AS rev_next,
       pan.y - pan.first_y AS age,
       IFF(amcu.known <= DATE_FROM_PARTS(pan.y, 12, 31), 1, 0) AS amcu_known,
       IFF(own.first_t <= DATE_FROM_PARTS(pan.y, 12, 31), 1, 0) AS owner_link,
       IFF(clink.first_t <= DATE_FROM_PARTS(pan.y, 12, 31), 1, 0) AS contact_link,
       IFF(dasu.known <= DATE_FROM_PARTS(pan.y, 12, 31), 1, 0) AS dasu_violation
FROM pan
LEFT JOIN amcu ON amcu.firm = pan.s
LEFT JOIN own ON own.firm = pan.s
LEFT JOIN clink ON clink.firm = pan.s
LEFT JOIN dasu ON dasu.firm = pan.s
WHERE pan.rev >= 1000000 AND pan.y BETWEEN 2017 AND 2025
"""


def fetch(rebuild: bool) -> pd.DataFrame:
    if PANEL.exists() and not rebuild:
        return pd.read_csv(PANEL, dtype={"firm": str})
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
    t = time.time()
    cur.execute(SQL)
    parts = list(cur.fetch_pandas_batches())
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    df.columns = [c.lower() for c in df.columns]
    log = {"step": "firm-year panel", "qid": cur.sfqid, "seconds": round(time.time() - t, 1), "rows": len(df),
           "firms": int(df["firm"].nunique()) if len(df) else 0}
    print(json.dumps(log))
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(PANEL, index=False, compression="gzip")
    (OUT / "panel_query_log.jsonl").open("a", encoding="utf-8").write(json.dumps(log) + "\n")
    return df


def features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ["rev", "rev_prev", "rev_next", "top_share", "direct_share", "n_buyers", "n_contracts", "age"] + SIGNALS:
        df[c] = pd.to_numeric(df[c]).fillna(0.0)
    df["collapse"] = (df["rev_next"] < 0.2 * df["rev"]).astype(int)
    df["drop50"] = (df["rev_next"] < 0.5 * df["rev"]).astype(int)
    df["log_rev"] = np.log10(df["rev"])
    df["log_contracts"] = np.log10(df["n_contracts"].clip(lower=1))
    df["log_buyers"] = np.log10(df["n_buyers"].clip(lower=1))
    df["new_firm"] = (df["rev_prev"] <= 0).astype(int)
    df["growth"] = np.clip(np.log10((df["rev"] + 1) / (df["rev_prev"] + 1)), -3, 3)
    df["size_band"] = pd.qcut(df["log_rev"], 5, labels=False)
    return df


def mh_odds(df: pd.DataFrame, flag: str, y: str = "collapse") -> tuple[float, float, float]:
    """Mantel-Haenszel odds ratio within revenue quintile x year, and the raw rates."""
    num = den = 0.0
    for _, g in df.groupby(["size_band", "y"]):
        a = ((g[flag] == 1) & (g[y] == 1)).sum(); b = ((g[flag] == 1) & (g[y] == 0)).sum()
        c = ((g[flag] == 0) & (g[y] == 1)).sum(); d = ((g[flag] == 0) & (g[y] == 0)).sum()
        n = a + b + c + d
        if n:
            num += a * d / n; den += b * c / n
    on = df[df[flag] == 1][y].mean() if (df[flag] == 1).any() else float("nan")
    off = df[df[flag] == 0][y].mean()
    return (num / den if den else float("nan")), on, off


def scores_at(y_true, p, frac=0.10) -> dict:
    k = max(1, int(len(p) * frac))
    idx = np.argsort(-p)[:k]
    flag = np.zeros(len(p), bool); flag[idx] = True
    tp = int((flag & (y_true == 1)).sum()); fp = int((flag & (y_true == 0)).sum())
    fn = int((~flag & (y_true == 1)).sum()); tn = int((~flag & (y_true == 0)).sum())
    prec = tp / (tp + fp); rec = tp / (tp + fn) if tp + fn else 0.0
    base = y_true.mean()
    return {"flagged": k, "precision": prec, "recall_tpr": rec, "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
            "fpr": fp / (fp + tn), "lift": prec / base, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def main() -> None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    allrows = features(fetch("--rebuild" in _sys.argv))
    df = allrows[allrows["y"] < LATEST]   # labeled years only; the latest year has no next year yet
    print(f"panel: {len(df):,} firm-years, {df['firm'].nunique():,} companies, {df['y'].min()}-{df['y'].max()}")
    res = {"panel": {"firm_years": len(df), "companies": int(df["firm"].nunique()),
                     "collapse_rate_by_year": df.groupby("y")["collapse"].mean().round(4).to_dict(),
                     "signal_prevalence": {s: float(df[s].mean()) for s in SIGNALS}}}
    res["signals"] = {}
    for s in SIGNALS:
        orr, on, off = mh_odds(df, s)
        orr50, on50, off50 = mh_odds(df, s, "drop50")
        res["signals"][s] = {"firm_years_flagged": int(df[s].sum()), "collapse_flagged": on, "collapse_other": off,
                             "mh_odds_ratio_within_size_year": orr, "drop50_flagged": on50, "drop50_other": off50,
                             "mh_odds_ratio_drop50": orr50}
        print(f"{s:15} flagged {int(df[s].sum()):6,}  collapse {on:.1%} vs {off:.1%}  MH OR {orr:.2f}")

    tr, te = df[df["y"].isin(TRAIN_YEARS)], df[df["y"].isin(TEST_YEARS)]
    ytr, yte = tr["collapse"].values, te["collapse"].values
    res["backtest"] = {"train_years": [min(TRAIN_YEARS), max(TRAIN_YEARS)], "test_years": list(TEST_YEARS),
                       "train_rows": len(tr), "test_rows": len(te), "test_base_rate": float(yte.mean())}
    rng = np.random.default_rng(7)
    preds = {}
    for name, cols in (("size_only", ["log_rev"]), ("baseline", BASE), ("full", BASE + SIGNALS)):
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
        m.fit(tr[cols], ytr)
        p = m.predict_proba(te[cols])[:, 1]
        preds[name] = p
        r = {"roc_auc": roc_auc_score(yte, p), "pr_auc": average_precision_score(yte, p), "brier": brier_score_loss(yte, p),
             "top10": scores_at(yte, p)}
        lost = np.where(yte == 1, te["rev"].values - te["rev_next"].values, 0.0)
        top = np.argsort(-p)[:max(1, int(len(p) * 0.10))]
        r["top10"]["lost_revenue_share_caught"] = float(lost[top].sum() / lost.sum())
        r["roc_auc_by_year"] = {int(yr): float(roc_auc_score(yte[(te["y"] == yr).values], p[(te["y"] == yr).values]))
                                for yr in TEST_YEARS}
        if name in ("baseline", "full"):
            coef = m[-1].coef_[0]
            r["coefficients_std"] = dict(zip(cols, np.round(coef, 3).tolist()))
        res["backtest"][name] = r
        print(f"{name:10} AUC {r['roc_auc']:.3f}  PR AUC {r['pr_auc']:.3f}  top10% precision {r['top10']['precision']:.1%} "
              f"recall {r['top10']['recall_tpr']:.1%} F1 {r['top10']['f1']:.3f} FPR {r['top10']['fpr']:.1%} lift {r['top10']['lift']:.2f} "
              f"lost money caught {r['top10']['lost_revenue_share_caught']:.1%} by year {r['roc_auc_by_year']}")
    diffs = []
    for _ in range(300):
        i = rng.integers(0, len(yte), len(yte))
        if yte[i].min() == yte[i].max():
            continue
        diffs.append(roc_auc_score(yte[i], preds["full"][i]) - roc_auc_score(yte[i], preds["baseline"][i]))
    res["backtest"]["auc_gain_full_vs_baseline"] = {"mean": float(np.mean(diffs)),
                                                   "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]}
    # flagged firms only: how often does a flagged firm collapse, in the test years
    any_sig = te[SIGNALS].max(axis=1) == 1
    res["backtest"]["any_signal_test"] = {"flagged": int(any_sig.sum()), "collapse_flagged": float(te[any_sig]["collapse"].mean()),
                                          "collapse_other": float(te[~any_sig]["collapse"].mean())}
    # back-tested collapse rate by risk band (full model, test years): what a band means in the tool
    p = preds["full"]; pct = pd.Series(p).rank(pct=True).values
    bands = np.where(pct > 0.90, "high", np.where(pct > 0.75, "elevated", "normal"))
    res["bands"] = {b: {"share": float((bands == b).mean()), "collapse_rate": float(yte[bands == b].mean())}
                    for b in ("high", "elevated", "normal")}
    # final model on every labeled year, applied to the latest year
    cols = BASE + SIGNALS
    fm = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(df[cols], df["collapse"].values)
    cur = allrows[allrows["y"] == LATEST].copy()
    cur["score"] = fm.predict_proba(cur[cols])[:, 1]
    cur["percentile"] = cur["score"].rank(pct=True)
    cur["band"] = np.where(cur["percentile"] > 0.90, "high", np.where(cur["percentile"] > 0.75, "elevated", "normal"))
    keep = ["firm", "y", "rev", "rev_prev", "n_contracts", "n_buyers", "top_share", "direct_share", "age"] + SIGNALS + ["score", "percentile", "band"]
    cur[keep].round(4).to_csv(SCORES, index=False)
    res["scored_latest"] = {"year": LATEST, "companies": len(cur), "file": str(SCORES.name)}
    print(f"scored {len(cur):,} companies for {LATEST}; bands: " + ", ".join(f"{b} {v['collapse_rate']:.1%}" for b, v in res["bands"].items()))
    g = res["backtest"]["auc_gain_full_vs_baseline"]
    print(f"AUC gain from the signals: {g['mean']:+.4f} [{g['ci95'][0]:+.4f}, {g['ci95'][1]:+.4f}]")
    OUT.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(res, indent=2, default=float), encoding="utf-8")
    print(f"wrote {RESULTS}")


if __name__ == "__main__":
    main()
