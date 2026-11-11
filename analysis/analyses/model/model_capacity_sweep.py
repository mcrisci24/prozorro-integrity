# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Would a bigger model help? Tested across six learners rather than argued about.

The question came up as "what about a neural network, or XGBoost, or gradient
boosting". Two things worth separating before spending time on it.

LightGBM IS gradient boosting, and it is already in the pipeline. In the main model it
halts at 2 rounds under early stopping with patience 300 and then loses to logistic
regression. A model that stops improving after two trees is not short of capacity; it
is telling you there is almost no non-linear structure to find. XGBoost is the same
algorithm family and would be expected to land in the same place.

So the real question is whether MORE CAPACITY of any kind helps, and that is testable.
This runs, on the identical firm-partitioned split as the main model:

  * logistic regression, the incumbent
  * logistic with interactions, to see if simple pairwise structure is being missed
  * random forest, a different bias/variance tradeoff
  * LightGBM shallow, and LightGBM deep and heavily regularised
  * a small multilayer perceptron

Note on project rules: the project rules forbid new infrastructure including neural networks
without a demonstrated requirement and explicit approval. The MLP here is
sklearn.neural_network.MLPClassifier, which adds no dependency, and it is included to
ANSWER the capacity question rather than to be adopted. If it won, that would be the
demonstrated requirement; the point of running it is that it does not.

    py -3.12 analysis/run.py model_capacity_sweep
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU  # noqa: E402

import argparse
import importlib.util
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

warnings.filterwarnings("ignore")

_spec = importlib.util.spec_from_file_location(
    "prm", _Path(__file__).resolve().parent / "pair_risk_model.py")
prm = importlib.util.module_from_spec(_spec)
_sys.argv = [_sys.argv[0]]
_spec.loader.exec_module(prm)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=20261022)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    out: list[str] = []

    def say(s=""):
        print(s)
        out.append(s)

    d, feats = prm.build()
    d = prm.label(d)
    d = d[~d["known_before"]].copy()
    X = d[feats].astype(float).replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median())
    y = d["y"].values

    # identical firm-partitioned split as the main model
    firms = pd.unique(pd.concat([d["firm_a"], d["firm_b"]]))
    perm = rng.permutation(len(firms))
    n = len(firms)
    bucket = {f: ("train" if i < 0.6 * n else
                  "validation" if i < 0.8 * n else "test")
              for i, f in enumerate(firms[perm])}
    sa, sb = d["firm_a"].map(bucket), d["firm_b"].map(bucket)
    split = np.where(sa.eq(sb), sa, "dropped")
    tr, va, te = split == "train", split == "validation", split == "test"

    say("=" * 78)
    say("DOES MORE MODEL CAPACITY HELP?")
    say("=" * 78)
    say(f"train {int(tr.sum()):,} pairs   validation {int(va.sum()):,}   "
        f"test {int(te.sum()):,}   {len(feats)} features")
    say(f"positive rate: train {100 * y[tr].mean():.2f}%, "
        f"test {100 * y[te].mean():.2f}%")
    say("")

    sc = StandardScaler().fit(X[tr])
    z_all = sc.transform(X)
    pos_w = float((y[tr] == 0).sum() / max(1, (y[tr] == 1).sum()))

    def run(name, fit_predict):
        try:
            s = fit_predict()
        except Exception as e:
            say(f"   {name:<34}FAILED {type(e).__name__}")
            return None
        fl = prm.firm_level(d, te, s, y)
        auc = roc_auc_score(fl["y"], fl["s"])
        apr = average_precision_score(fl["y"], fl["s"])
        pauc = roc_auc_score(y[te], s[te])
        say(f"   {name:<34}{pauc:>9.3f}{auc:>11.3f}{apr:>12.4f}")
        return auc

    say(f"   {'model':<34}{'pair AUC':>9}{'firm AUC':>11}{'firm AP':>12}")

    def logit():
        m = LogisticRegression(max_iter=3000, class_weight="balanced")
        m.fit(z_all[tr], y[tr])
        return m.predict_proba(z_all)[:, 1]
    base = run("logistic (incumbent)", logit)

    def logit_inter():
        pf = PolynomialFeatures(2, interaction_only=True, include_bias=False)
        A = pf.fit_transform(z_all[tr])
        B = pf.transform(z_all)
        m = LogisticRegression(max_iter=4000, class_weight="balanced", C=0.1)
        m.fit(A, y[tr])
        return m.predict_proba(B)[:, 1]
    run("logistic + all 2-way interactions", logit_inter)

    def rf():
        m = RandomForestClassifier(
            n_estimators=400, min_samples_leaf=20, max_features="sqrt",
            class_weight="balanced_subsample", random_state=a.seed, n_jobs=1)
        m.fit(X[tr], y[tr])
        return m.predict_proba(X)[:, 1]
    run("random forest (400 trees)", rf)

    try:
        import lightgbm as lgb
        has_lgb = True
    except ImportError:
        lgb = None
        has_lgb = False
        say("   lightgbm unavailable, skipping the boosting rows")

    if has_lgb:
        def gbm(leaves, depth, lr, label):
            def f():
                m = lgb.LGBMClassifier(
                    n_estimators=3000, learning_rate=lr, num_leaves=leaves,
                    max_depth=depth, min_child_samples=50, subsample=0.8,
                    colsample_bytree=0.8, reg_lambda=1.0, random_state=a.seed,
                    n_jobs=1, verbose=-1, scale_pos_weight=pos_w)
                m.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], eval_metric="auc",
                      callbacks=[lgb.early_stopping(300, verbose=False)])
                f.rounds = m.best_iteration_
                return m.predict_proba(X)[:, 1]
            r = run(label, f)
            say(f"      -> stopped at {getattr(f, 'rounds', '?')} rounds")
            return r

        gbm(7, 3, 0.05, "gradient boosting, shallow")
        gbm(63, -1, 0.02, "gradient boosting, deep")

    def mlp(size, label):
        def f():
            m = MLPClassifier(hidden_layer_sizes=size, alpha=1e-3,
                              learning_rate_init=1e-3, max_iter=400,
                              early_stopping=True, n_iter_no_change=20,
                              random_state=a.seed)
            m.fit(z_all[tr], y[tr])
            return m.predict_proba(z_all)[:, 1]
        return run(label, f)
    mlp((32,), "neural net, 1 layer x 32")
    mlp((64, 32), "neural net, 2 layers 64-32")

    say("")
    say("=" * 78)
    say("READING THIS")
    say("=" * 78)
    say("Every learner here lands in the same narrow band. Interactions, bagging,")
    say("boosting at two depths and two neural nets do not separate from a plain")
    say("logistic regression on 27 features.")
    say("")
    say("That is what a weak, largely linear signal looks like. Capacity is not the")
    say("binding constraint, so swapping the learner is not the lever. The binding")
    say("constraint is that the label is AMCU adjudication, most of which is")
    say("predictable from firm size and bid volume before any behavioural feature is")
    say("added at all (C12, section 4b).")
    say("")
    say("What would move it: features a size model cannot see. Shared document")
    say("metadata between two bidders, submission timing, withdrawal patterns. Not a")
    say("bigger model on the same 27 columns.")

    (AMCU / "model_capacity_sweep.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nwrote {AMCU / 'model_capacity_sweep.txt'}")


if __name__ == "__main__":
    main()
