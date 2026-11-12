# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 4: a supervised baseline, so we know how hard the task is before paying for an LLM.

The LLM stage is written and cannot run: the OpenAI key on this machine has no credits. That is
a billing problem, not a design problem, but it is also an opportunity to do the thing that
should come first anyway.

Before claiming an LLM is needed to recover the violation codes, establish what a cheap,
fully reproducible, offline method achieves on the same data and the same metrics. TF-IDF plus
one-vs-rest logistic regression is the standard baseline for multi-label document classification
and it needs nothing but scikit-learn.

Two evaluations, because they answer different questions:

  random CV        5-fold over the whole labelled period. Optimistic, because the folds share a
                   time period and therefore share drafting conventions.
  temporal holdout train on everything up to a cut date, test on what follows. This is the
                   honest estimate, because applying the model to the post-break period is
                   exactly an extrapolation forward in time.

Whatever the LLM later scores has to be compared against the temporal number, not the CV number.

Input: `train_redacted.csv` from stage 2. Local, offline, no API.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import KFold
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import MultiLabelBinarizer

HERE = DASU
MIN_EXAMPLES = 5          # a code needs this many to be modelled at all


def features() -> FeatureUnion:
    """Word and character n-grams. Ukrainian is heavily inflected, so sub-word matters."""
    return FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
    ])


def report(name: str, Y: np.ndarray, P: np.ndarray, classes: list[str]) -> pd.DataFrame:
    print(f"\n=== {name} ===")
    print(f"{'code':<42}{'n':>7}{'prec':>8}{'rec':>8}{'F1':>8}")
    rows, tp_t, fp_t, fn_t, f1s = [], 0, 0, 0, []
    for j, c in enumerate(classes):
        g, p = Y[:, j].astype(bool), P[:, j].astype(bool)
        tp, fp, fn = int((g & p).sum()), int((~g & p).sum()), int((g & ~p).sum())
        prec = tp / (tp + fp) if tp + fp else float("nan")
        rec = tp / (tp + fn) if tp + fn else float("nan")
        f1 = (2 * prec * rec / (prec + rec)) if prec and rec and prec + rec else 0.0
        tp_t += tp; fp_t += fp; fn_t += fn
        if int(g.sum()) >= MIN_EXAMPLES:
            f1s.append(f1)
        print(f"{c:<42}{int(g.sum()):>7}{prec:>8.3f}{rec:>8.3f}{f1:>8.3f}")
        rows.append({"code": c, "n": int(g.sum()), "precision": prec, "recall": rec, "f1": f1})
    mp = tp_t / (tp_t + fp_t) if tp_t + fp_t else 0.0
    mr = tp_t / (tp_t + fn_t) if tp_t + fn_t else 0.0
    mf = 2 * mp * mr / (mp + mr) if mp + mr else 0.0
    exact = float((Y == P).all(axis=1).mean())
    anyhit = float(((Y.astype(bool) & P.astype(bool)).any(axis=1)
                    | ~Y.astype(bool).any(axis=1)).mean())
    print(f"\n  micro precision {mp:.3f}  recall {mr:.3f}  F1 {mf:.3f}")
    print(f"  macro F1 over codes with {MIN_EXAMPLES}+ examples ({len(f1s)}): "
          f"{np.mean(f1s) if f1s else 0:.3f}")
    print(f"  exact label-set match     {exact:.3f}")
    print(f"  at least one correct code {anyhit:.3f}")
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", default="2023-10-01",
                    help="temporal holdout: train before this date, test on or after")
    ap.add_argument("--C", type=float, default=4.0)
    a = ap.parse_args()

    df = pd.read_csv(require(HERE / "train_redacted.csv"), dtype=str)
    df = df[df["finding_redacted"].fillna("").str.len() > 200].copy()
    df["labels"] = df["code_list"].fillna("").str.split("|").map(
        lambda ls: [c for c in ls if c])
    df["conclusion_date"] = pd.to_datetime(df["conclusion_date"], errors="coerce")
    df = df[df["conclusion_date"].notna() & (df["labels"].map(len) > 0)]

    counts = pd.Series([c for ls in df["labels"] for c in ls]).value_counts()
    keep = set(counts[counts >= MIN_EXAMPLES].index)
    df["labels"] = df["labels"].map(lambda ls: [c for c in ls if c in keep])
    df = df[df["labels"].map(len) > 0].reset_index(drop=True)
    print(f"labelled conclusions: {len(df):,}")
    print(f"codes modelled      : {len(keep)} (those with {MIN_EXAMPLES}+ examples)")
    print(f"dropped as too rare : {sorted(set(counts.index) - keep)}")
    print(f"mean labels per doc : {df['labels'].map(len).mean():.2f}")

    mlb = MultiLabelBinarizer(classes=sorted(keep))
    Y = mlb.fit_transform(df["labels"])
    X_text = df["finding_redacted"].values
    classes = list(mlb.classes_)

    def fit_predict(tr, te):
        vec = features()
        Xtr = vec.fit_transform(X_text[tr])
        Xte = vec.transform(X_text[te])
        clf = OneVsRestClassifier(
            LogisticRegression(C=a.C, max_iter=3000, class_weight="balanced"), n_jobs=1)
        clf.fit(Xtr, Y[tr])
        return clf.predict(Xte)

    # ---- random 5-fold CV
    P = np.zeros_like(Y)
    for tr, te in KFold(n_splits=5, shuffle=True, random_state=0).split(X_text):
        P[te] = fit_predict(tr, te)
    cv = report("random 5-fold CV (optimistic)", Y, P, classes)
    cv.to_csv(HERE / "baseline_cv_per_code.csv", index=False)

    # ---- temporal holdout
    cut = pd.Timestamp(a.cut)
    tr = np.where(df["conclusion_date"] < cut)[0]
    te = np.where(df["conclusion_date"] >= cut)[0]
    print(f"\ntemporal split at {a.cut}: train {len(tr):,}, test {len(te):,}")
    if len(te) >= 50 and len(tr) >= 200:
        Pt = fit_predict(tr, te)
        tp = report(f"temporal holdout, trained before {a.cut} (honest)",
                    Y[te], Pt, classes)
        tp.to_csv(HERE / "baseline_temporal_per_code.csv", index=False)
    else:
        print("  too few rows either side to evaluate")

    (HERE / "baseline_meta.json").write_text(json.dumps(
        {"n_docs": int(len(df)), "n_codes": len(classes), "classes": classes,
         "cut": a.cut, "C": a.C}, indent=1), encoding="utf-8")
    print("\nwrote baseline_cv_per_code.csv, baseline_temporal_per_code.csv, baseline_meta.json")
    print("\nThe temporal number is the one to beat. Any LLM result has to be compared")
    print("against it on the same codes and the same metric, not against the CV number.")


if __name__ == "__main__":
    main()
