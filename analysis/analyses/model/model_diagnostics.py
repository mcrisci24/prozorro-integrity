# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Every predictive model and screen in the project, scored the same way on held-out data.

For each one: what kind of model it is, what it predicts, how it was tested, and the full
set of diagnostics that applies: confusion matrix (TP, FP, FN, TN) at a stated operating
threshold, precision, recall (= true positive rate), F1, false positive rate, specificity,
accuracy, Matthews correlation, ROC AUC, PR AUC (average precision), Brier score, log loss,
calibration, lift over the base rate, and a sweep over thresholds.

Models, all evaluated on data the model did not see:
  dasu_full        DASU violation-code model (C6): TF-IDF word + character n-grams, one
                   logistic regression per code. Trained on conclusions before 1 Oct 2023,
                   tested on later ones.
  dasu_dashboard   The lighter version inside the dashboard (word n-grams only), same split.
  amcu_lr          Who AMCU sanctions next (C12): logistic regression on 27 pair features,
                   2019-2022 behaviour, 2023-2026 decisions, firm-partitioned test set.
  amcu_lgbm        The same with gradient-boosted trees (LightGBM).
  winner           Who wins a lot (C16 C): logistic regression on price position, track
                   record, size, crowding. Trained pre-war, tested on wartime lots.
  winner_sanction  The same plus the bidder's AMCU status (C19 A).
  review_flag      Company review-priority flag (C19 D): a rule (count of ties), tested
                   forward: signals before 2023, AMCU decisions from 2023.
  rule_*           Screening rules against AMCU decisions on both firms (C19 C).
  fav_*            Favouritism test against DASU findings (C16 B, C18 A).

Outputs in data/gold/: model_cards.csv, model_thresholds.csv, model_curves.csv,
dasu_code_metrics.csv, model_diagnostics.txt.

    py -3.12 analysis/run.py model_diagnostics      needs the outputs of the scripts above
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DASU, GOLD  # noqa: E402

import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, log_loss, precision_recall_curve, roc_auc_score, roc_curve
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import MultiLabelBinarizer

CARDS, THRESH, CURVES, LINES = [], [], [], []


def say(s=""):
    print(s)
    LINES.append(s)


def from_counts(tp, fp, fn, tn) -> dict:
    tp, fp, fn, tn = (float(x) for x in (tp, fp, fn, tn))
    prec = tp / (tp + fp) if tp + fp else np.nan
    rec = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * prec * rec / (prec + rec) if prec and rec and (prec + rec) else 0.0
    fpr = fp / (fp + tn) if fp + tn else np.nan
    spec = tn / (fp + tn) if fp + tn else np.nan
    n = tp + fp + fn + tn
    den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = (tp * tn - fp * fn) / den if den else np.nan
    base = (tp + fn) / n if n else np.nan
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall_tpr": rec, "f1": f1,
            "fpr": fpr, "specificity": spec, "accuracy": (tp + tn) / n if n else np.nan,
            "balanced_accuracy": (rec + spec) / 2 if rec == rec and spec == spec else np.nan,
            "mcc": mcc, "lift": prec / base if base and prec == prec else np.nan}


def at(y, s, w, thr) -> dict:
    p = s >= thr
    return from_counts(w[y & p].sum(), w[~y & p].sum(), w[y & ~p].sum(), w[~y & ~p].sum())


def scored(key, y, s, w=None, operating=None, probability=True, sweep=True) -> dict:
    """Threshold-free and threshold metrics for a score s against labels y (weights w)."""
    y = np.asarray(y).astype(bool)
    s = np.asarray(s, dtype=float)
    w = np.ones(len(y)) if w is None else np.asarray(w, dtype=float)
    out = {"n_test": w.sum(), "positives": w[y].sum(), "base_rate": w[y].sum() / w.sum(),
           "roc_auc": roc_auc_score(y, s, sample_weight=w), "pr_auc": average_precision_score(y, s, sample_weight=w)}
    if probability:
        out["brier"] = float(np.average((s - y) ** 2, weights=w))
        out["log_loss"] = float(log_loss(y, np.clip(s, 1e-6, 1 - 1e-6), sample_weight=w))
    # curves (thinned to ~150 points)
    fpr, tpr, _ = roc_curve(y, s, sample_weight=w)
    pr, rc, _ = precision_recall_curve(y, s, sample_weight=w)
    for name, xs, ys in (("roc", fpr, tpr), ("pr", rc, pr)):
        idx = np.unique(np.linspace(0, len(xs) - 1, min(len(xs), 150)).astype(int))
        CURVES.extend({"model": key, "curve": name, "x": float(xs[i]), "y": float(ys[i])} for i in idx)
    if probability:
        q = pd.qcut(pd.Series(s).rank(method="first"), 10, labels=False)
        cal = pd.DataFrame({"q": q, "s": s * w, "y": y * w, "w": w}).groupby("q").sum()
        CURVES.extend({"model": key, "curve": "calibration", "x": r.s / r.w, "y": r.y / r.w} for r in cal.itertuples())
    # threshold sweep
    if sweep:
        grid = sorted(set(np.round(np.quantile(s, np.linspace(.01, .99, 60)), 6)) | set((operating or {}).values()))
        for thr in grid:
            THRESH.append({"model": key, "threshold": float(thr), **at(y, s, w, thr)})
    # best F1 on the test set (reported as such: it is chosen on the data it is scored on)
    best = max((r for r in THRESH if r["model"] == key), key=lambda r: r["f1"] if r["f1"] == r["f1"] else -1, default=None)
    ops = dict(operating or {})
    if best is not None:
        ops.setdefault("best F1 on test (optimistic)", best["threshold"])
    out["operating_points"] = {k: (v, at(y, s, w, v)) for k, v in ops.items()}
    return out


def card(key, name, family, fitting, task, label, test, where, notes, res=None, counts=None, op=None):
    row = {"key": key, "name": name, "family": family, "fitting": fitting, "task": task, "label": label,
           "test_design": test, "on_dashboard": where, "notes": notes}
    if res:
        row.update({k: v for k, v in res.items() if k != "operating_points"})
        name_op = op or next(iter(res["operating_points"]))
        thr, m = res["operating_points"][name_op]
        row.update({"operating_point": name_op, "threshold": thr, **m})
    if counts:
        m = from_counts(*counts)
        row.update({"n_test": sum(counts), "positives": counts[0] + counts[2],
                    "base_rate": (counts[0] + counts[2]) / sum(counts), "operating_point": op or "rule", **m})
    CARDS.append(row)
    return row


def show(row):
    f = lambda k, fmt="{:.3f}": (fmt.format(row[k]) if k in row and row[k] == row[k] else "  -  ")
    say(f"\n{row['name']}  [{row['family']}]")
    say(f"  test: {row['test_design']}")
    say(f"  n {f('n_test', '{:,.0f}')}  positives {f('positives', '{:,.0f}')}  base rate {f('base_rate', '{:.1%}')}"
        f"  ROC AUC {f('roc_auc')}  PR AUC {f('pr_auc')}  Brier {f('brier')}  log loss {f('log_loss')}")
    say(f"  at {row.get('operating_point', '-')} (threshold {f('threshold', '{:.3g}')}): precision {f('precision', '{:.1%}')}  "
        f"recall/TPR {f('recall_tpr', '{:.1%}')}  F1 {f('f1')}  FPR {f('fpr', '{:.2%}')}  specificity {f('specificity', '{:.1%}')}"
        f"  accuracy {f('accuracy', '{:.1%}')}  MCC {f('mcc')}  lift {f('lift', '{:.1f}x')}")
    say(f"  TP {f('tp', '{:,.0f}')}  FP {f('fp', '{:,.0f}')}  FN {f('fn', '{:,.0f}')}  TN {f('tn', '{:,.0f}')}")


# ------------------------------------------------------------------------------------- DASU
def dasu_models():
    df = pd.read_csv(DASU / "train_redacted.csv", dtype=str)
    df["conclusion_date"] = pd.to_datetime(df["conclusion_date"], errors="coerce")
    cut = pd.Timestamp("2023-10-01")
    rows = []
    for key, name, labels_of, text_ok, min_n, features, clf in (
        ("dasu_full", "DASU violation codes, full model (C6)",
         lambda s: [c for c in str(s).split("|") if c and c != "nan"], lambda t: t.str.len() > 200, 5,
         lambda: FeatureUnion([("w", TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=60000, sublinear_tf=True)),
                               ("c", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=60000,
                                                     sublinear_tf=True))]),
         lambda: LogisticRegression(C=4.0, max_iter=3000, class_weight="balanced")),
        ("dasu_dashboard", "DASU violation codes, dashboard version",
         lambda s: [c for c in re.split(r"[;,|\s]+", str(s)) if c and c != "nan"], lambda t: t.str.len() > 0, 20,
         lambda: TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=50000, sublinear_tf=True),
         lambda: LogisticRegression(solver="liblinear", class_weight="balanced")),
    ):
        d = df[text_ok(df["finding_redacted"].fillna("")) & df["conclusion_date"].notna()].copy()
        d["labels"] = d["code_list"].map(labels_of)
        d = d[d["labels"].map(len) > 0]
        tr, te = d[d["conclusion_date"] < cut], d[d["conclusion_date"] >= cut]
        counts = pd.Series([c for ls in tr["labels"] for c in ls]).value_counts()
        keep = sorted(counts[counts >= min_n].index)
        mlb = MultiLabelBinarizer(classes=keep)
        Ytr = mlb.fit_transform(tr["labels"].map(lambda ls: [c for c in ls if c in keep]))
        Yte = mlb.transform(te["labels"].map(lambda ls: [c for c in ls if c in keep]))
        vec = features()
        Xtr, Xte = vec.fit_transform(tr["finding_redacted"]), vec.transform(te["finding_redacted"])
        P = OneVsRestClassifier(clf()).fit(Xtr, Ytr).predict_proba(Xte)
        for j, c in enumerate(keep):
            y, s = Yte[:, j].astype(bool), P[:, j]
            m = at(y, s, np.ones(len(y)), .5)
            rows.append({"model": key, "code": c, "n_test": int(y.sum()), "prevalence": y.mean(),
                         "roc_auc": roc_auc_score(y, s) if 0 < y.sum() < len(y) else np.nan,
                         "pr_auc": average_precision_score(y, s) if y.sum() else np.nan, **m})
        # micro-average: every (conclusion, code) cell is one decision
        res = scored(key, Yte.ravel(), P.ravel(), operating={"0.5 (as used)": .5})
        exact = float(((P >= .5) == Yte.astype(bool)).all(axis=1).mean())
        anyhit = float((((P >= .5) & Yte.astype(bool)).any(axis=1)).mean())
        per = pd.DataFrame([r for r in rows if r["model"] == key])
        macro_f1 = per.loc[per["n_test"] >= 5, "f1"].mean()
        r = card(key, name, "logistic regression (GLM, binomial family, logit link), one per code",
                 "maximum likelihood with L2 penalty; lbfgs" if key == "dasu_full" else "maximum likelihood with L2 penalty; liblinear",
                 "multi-label: which violation codes a DASU conclusion carries",
                 "the code DASU itself assigned", f"temporal: trained on {len(tr):,} conclusions before 1 Oct 2023, "
                 f"tested on {len(te):,} after; {len(keep)} codes",
                 "tab 4 (DASU codes)" if key == "dasu_dashboard" else "research (C6); the dashboard uses the lighter version",
                 f"micro-averaged over (conclusion, code) cells. Macro F1 over codes with 5+ test cases {macro_f1:.3f}; "
                 f"exact label-set match {exact:.3f}; at least one correct code {anyhit:.3f}",
                 res=res, op="0.5 (as used)")
        r.update({"macro_f1": macro_f1, "exact_match": exact, "any_correct": anyhit})
        show(r)
        say(f"  macro F1 {macro_f1:.3f}   exact label-set match {exact:.3f}   at least one correct code {anyhit:.3f}")
    pd.DataFrame(rows).to_csv(GOLD / "dasu_code_metrics.csv", index=False)


# ------------------------------------------------------------------------------ AMCU forecast
def amcu_models():
    d = pd.read_csv(GOLD / "pair_risk_scores.csv", dtype={"firm_a": str, "firm_b": str})
    t = d[d["split"] == "test"]
    for key, col, name, family, fitting in (
        ("amcu_lr", "score_logistic", "Who AMCU sanctions next, logistic regression (C12)",
         "logistic regression (GLM, binomial family, logit link)", "maximum likelihood, L2 penalty, class-balanced weights"),
        ("amcu_lgbm", "score", "Who AMCU sanctions next, gradient-boosted trees (C12)",
         "gradient-boosted decision trees (LightGBM)", "gradient boosting; early stopping on validation AUC stopped it at 2 trees")):
        firm = pd.concat([t[["firm_a", col, "y"]].set_axis(["firm", "s", "y"], axis=1),
                          t[["firm_b", col, "y"]].set_axis(["firm", "s", "y"], axis=1)]).groupby("firm").max()
        top10 = float(np.quantile(firm["s"], .9))
        res = scored(key, firm["y"], firm["s"], operating={"0.5": .5, "top 10% of firms": top10})
        show(card(key, name, family, fitting, "which firms AMCU will sanction in 2023-2026, from 2019-2022 bidding",
                  "a new AMCU decision 2023-2026", f"firm-partitioned 60/20/20 split; test set {len(firm):,} firms touched "
                  "once; a firm's score is its highest pair score", "research only (C12)",
                  "AMCU decisions follow complaints and firm size: five size features alone reach firm AUC 0.758",
                  res=res, op="top 10% of firms"))
    # the learner comparison from the capacity sweep (AUC and AP only were saved)
    txt = (GOLD / "model_capacity_sweep.txt").read_text(encoding="utf-8")
    for m in re.finditer(r"^\s{3}(\S.*?)\s{2,}(0\.\d{3})\s+(0\.\d{3})\s+(0\.\d{4})\s*$", txt, re.M):
        nm = m.group(1).strip()
        fam = ("logistic regression (GLM, binomial)" if nm.startswith("logistic") else "random forest" if "forest" in nm
               else "gradient-boosted trees" if "boost" in nm else "neural network (multi-layer perceptron)")
        CARDS.append({"key": "amcu_cmp_" + re.sub(r"\W+", "_", nm), "name": f"AMCU forecast comparison: {nm}", "family": fam,
                      "task": "same as C12", "label": "a new AMCU decision 2023-2026", "test_design": "same split, 27 features",
                      "on_dashboard": "research only (C12 capacity sweep)", "roc_auc": float(m.group(3)),
                      "pr_auc": float(m.group(4)), "notes": f"pair AUC {m.group(2)}; firm-level AUC and average precision shown"})


# -------------------------------------------------------------------------------- winners
def expand(c):
    won = c.assign(y=1, w=c["wins"])
    lost = c.assign(y=0, w=c["bids"] - c["wins"])
    return pd.concat([won, lost])[lambda x: x["w"] > 0].reset_index(drop=True)


def winner_models():
    for key, path, feats, name, task in (
        ("winner", "buyer_favouritism_cells.csv", ["lowest", "known", "size", "bidders"],
         "Who wins a lot: price, track record, size, crowding (C16 C)", "which bid wins its lot"),
        ("winner_sanction", "sanction_effect_cells.csv", ["status", "lowest", "bidders", "size"],
         "Who wins a lot, with the bidder's AMCU status (C19 A)", "which bid wins its lot")):
        e = expand(pd.read_csv(GOLD / path))
        X = pd.get_dummies(e[feats].astype(str), drop_first=True).astype(float)
        pre = (e["period"] == "prewar").to_numpy()
        m = LogisticRegression(max_iter=2000).fit(X[pre], e.loc[pre, "y"], sample_weight=e.loc[pre, "w"])
        s = m.predict_proba(X[~pre])[:, 1]
        res = scored(key, e.loc[~pre, "y"], s, e.loc[~pre, "w"], operating={"0.5": .5})
        show(card(key, name, "logistic regression (GLM, binomial family, logit link) on grouped cells",
                  "maximum likelihood, bid counts as weights", task, "the bid won",
                  "temporal: trained on pre-war bids, tested on wartime bids", "summary on Overview and tab 2",
                  "explains outcomes; not a corruption model", res=res, op="0.5"))


# ---------------------------------------------------------------------------- review flag
def review_flag():
    v = pd.read_csv(GOLD / "review_score_validation.csv")
    for key, col, name in (("review_flag", "score", "Company review-priority flag, ties only (C19 D)"),
                           ("review_flag_v1", "score_v1", "Company review score, first version, failed (C19 D)")):
        ops = {"1+ ties": 1e-9, "2+ ties": 66.0} if col == "score" else {"top 10%": float(np.quantile(v[col], .9))}
        res = scored(key, v["y"], v[col], operating=ops, probability=False)
        show(card(key, name, "rule-based score (no fitted model)", "count of ties; no parameters estimated",
                  "which firms AMCU will sanction from 2023", "a first AMCU decision from 2023",
                  f"forward in time: signals before 2023, {len(v):,} firms with 5+ bids and no earlier decision",
                  "tab 8 (Review priority), tab 5 badge" if col == "score" else "not used",
                  "chosen after v1 failed on the same test: optimistic; size alone reaches AUC 0.634",
                  res=res, op="1+ ties" if col == "score" else "top 10%"))


# ------------------------------------------------------------------------------ the rules
def rules():
    r = pd.read_csv(GOLD / "triage_thresholds.csv")
    allp = r[(r["min_shared_lots"] == 3) & (r["min_only_two"] == 0) & (r["min_asymmetry"] == 0) & (r["tie"] == "any")].iloc[0]
    N, P = int(allp["pairs"]), int(allp["both_sanctioned"])
    for key, sel, name, where in (
        ("rule_tie", (3, 0, 0, "tied"), "Rule: shared owner, phone or email (INVESTIGATE)", "tab 1, tab 3 tiers"),
        ("rule_tie10", (10, 0, 0, "tied"), "Rule: 10+ shared lots and a tie (INVESTIGATE FIRST)", "tab 3 tiers"),
        ("rule_owner", (3, 0, 0, "owner"), "Rule: shared owner only (the 188 pairs)", "tab 1"),
        ("rule_watch", (10, .4, 0, "any"), "Rule: 10+ lots, alone together on 40%+ (WATCH)", "tab 3 tiers")):
        q = r[(r["min_shared_lots"] == sel[0]) & (r["min_only_two"] == sel[1]) & (r["min_asymmetry"] == sel[2]) & (r["tie"] == sel[3])].iloc[0]
        tp, flagged = int(q["both_sanctioned"]), int(q["pairs"])
        show(card(key, name, "screening rule (no fitted model)", "fixed rule, thresholds calibrated on these pairs",
                  "which pairs of firms that met 3+ times are a staged pair", "AMCU decisions against both firms",
                  f"all {N:,} pairs that met on 3+ lots (Dec 2019 to Dec 2022); AMCU never saw the rule", where,
                  "recall is low by design: most sanctioned pairs leave no trace a register can see",
                  counts=(tp, flagged - tp, P - tp, N - P - (flagged - tp)), op="rule"))


def favouritism():
    for key, path, name, where in (("fav_buyer", "buyer_favouritism.txt", "Favoured supplier at a buyer (C16 B)", "tab 6"),
                                   ("fav_officer", "officer_favouritism.txt", "Favoured supplier of an officer (C18 A)", "tab 6")):
        nums = re.findall(r"\((\d+)/(\d+)\)", (GOLD / path).read_text(encoding="utf-8"))
        (k1, n1), (k0, n0) = [(int(a), int(b)) for a, b in nums[:2]]
        show(card(key, name, "Poisson test (expected wins from the supplier's record elsewhere) with Benjamini-Hochberg "
                  "false-discovery control", "no fitted parameters; exact Poisson tail probability",
                  "is a won tender a favoured-supplier win", "DASU found a bid that should have been rejected (corruptionAwarded)",
                  "tenders at the same buyers or officers that DASU audited and coded", where,
                  "a flag on 54.5-54.6% precision against ~38-42% for other winners at the same places",
                  counts=(k1, n1 - k1, k0, n0 - k0), op="flagged"))


def main() -> None:
    say("=" * 78)
    say("HOW EVERY MODEL PERFORMS, ON DATA IT DID NOT SEE")
    say("=" * 78)
    dasu_models()
    amcu_models()
    winner_models()
    review_flag()
    rules()
    favouritism()
    pd.DataFrame(CARDS).to_csv(GOLD / "model_cards.csv", index=False)
    pd.DataFrame(THRESH).to_csv(GOLD / "model_thresholds.csv", index=False)
    pd.DataFrame(CURVES).to_csv(GOLD / "model_curves.csv", index=False)
    (GOLD / "model_diagnostics.txt").write_text("\n".join(LINES), encoding="utf-8")
    print(f"\nwrote model_cards.csv ({len(CARDS)} models), model_thresholds.csv, model_curves.csv, "
          f"dasu_code_metrics.csv, model_diagnostics.txt in {GOLD}")


if __name__ == "__main__":
    main()
