# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Can 2019-2022 bidding behaviour predict who AMCU sanctions in 2023-2026?

This is the forecasting model the project set out to build, and the data supports a
genuinely predictive version of it rather than a retrospective fit.

THE DESIGN, and why it is honest.

  Behaviour is observed 2019-12 to 2022-12. AMCU decisions run 2018-04 to 2026-09.
  So we can train on conduct that had already happened and predict adjudications that
  had NOT yet happened. When these firms were bidding, the decision did not exist. No
  leakage is possible by construction, which is a much stronger claim than a random
  split on a single period.

  Pairs where EITHER firm was already sanctioned before 2023 are DROPPED, not used as
  positives. Those firms were already known to AMCU; including them would reward the
  model for recognising history rather than predicting. What is left is 2,140 firms
  that AMCU first sanctioned in 2023 or later.

POSITIVE-UNLABELLED, so we rank rather than classify. A firm with no AMCU decision has
not been cleared, it has not been investigated. Treating absence as a negative would
bias every coefficient. The output is therefore a RANKING and the headline metric is
precision@k: of the top k pairs flagged on 2022 behaviour, how many did AMCU
independently sanction afterwards. That is the number a regulator cares about and the
one a reviewer cannot argue with.

THREE-WAY SPLIT, which the project has owed since Peter raised it. Train, validation
for early stopping and threshold choice, and a test set touched once at the end.

WHAT THIS MODEL IS NOT. It is trained on what AMCU caught, so it partly learns AMCU's
detection function rather than the underlying conduct. It will be best at finding the
kind of collusion AMCU already finds. Section 6 probes that directly.

    py -3.12 analysis/run.py pair_risk_model
    py -3.12 analysis/run.py pair_risk_model --seed 11 --no-lgbm
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, EDR, require  # noqa: E402

import argparse
import re
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# THE CUTOFF THAT MAKES THIS A FORECAST RATHER THAN A FIT.
#
# Bidding behaviour is observed 2019-12 to 2022-12. AMCU decisions run 2018-04 to
# 2026-09. Splitting at 2023-01-01 means we train on conduct that had already
# happened and predict adjudications that had NOT yet happened. When these firms
# were bidding, the decision we are predicting did not exist. Leakage is impossible
# by construction, which is a far stronger claim than a random split on one period.
CUT = pd.Timestamp("2023-01-01")

# Same national name-frequency cap as everywhere else (C9b). Above 10 firms per name
# it is a common name rather than a person, and the ownership feature becomes noise.
CAP = 10
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?)\b")


def build() -> tuple[pd.DataFrame, list[str]]:
    cb = pd.read_csv(AMCU / "cover_bidding_pairs.csv",
                     dtype={"firm_a": str, "firm_b": str})
    rings = pd.read_csv(AMCU / "cobid_rings.csv",
                        dtype={"firm_a": str, "firm_b": str})
    d = cb.merge(rings[["firm_a", "firm_b", "first_together"]],
                 on=["firm_a", "firm_b"], how="left")
    d["first_together"] = pd.to_datetime(d["first_together"], errors="coerce")

    # ---- firm-level economics, joined for both sides
    econ = pd.read_csv(AMCU / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    keep = ["edrpou", "n_bids", "win_rate", "share_single_bid", "mean_bidders",
            "med_rel_won", "buyer_hhi", "top_buyer_share", "med_lot_value", "dq_rate"]
    econ = econ[[c for c in keep if c in econ.columns]]
    for side in ("a", "b"):
        d = d.merge(econ.add_suffix(f"_{side}"),
                    left_on=f"firm_{side}", right_on=f"edrpou_{side}", how="left")

    # ---- shared ownership, the C9b capped definition
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    own = own[~own["person"].map(lambda s: bool(RE_CORP.search(s)))]
    own = own.drop_duplicates(["person", "edrpou"])
    nat = own.groupby("person")["edrpou"].nunique()
    own = own[own["person"].map(nat) <= CAP]
    firm_owners = own.groupby("edrpou")["person"].apply(set).to_dict()

    def shared(r):
        return len(firm_owners.get(r.firm_a, set()) & firm_owners.get(r.firm_b, set()))

    d["n_shared_owners"] = d.apply(shared, axis=1)
    d["has_shared_owner"] = (d["n_shared_owners"] > 0).astype(int)

    # ---- transforms, and why each one is here
    #
    # Diagnostics on the raw features found three problems. None of them is "scale":
    # LightGBM is scale-invariant and still lost to logistic, so rescaling cannot be
    # the bottleneck. What they are is skew, outliers and silent imputation, and two
    # of the three hurt a linear model specifically.
    #
    # med_amount_ratio: 67.7% missing, max 5,486,110, skew 179. It is the cover-bidding
    # price signal and theoretically the most important feature here. Median-imputing
    # two thirds of it tells the model "average" for 98,000 pairs and hides the fact
    # that the value is unknown. Logged, winsorised at the 99th percentile, and paired
    # with an explicit missingness flag so the model can use "we could not compute it"
    # as information rather than being lied to.
    r = d["med_amount_ratio"]
    d["amount_ratio_missing"] = r.isna().astype(int)
    d["log_amount_ratio"] = np.log1p(r.clip(upper=r.quantile(0.99)))

    # Raw bid counts: skew 31.9, max 32,909. Logged for the linear model; the tree
    # model is indifferent either way.
    d["log_bids_min"] = np.log1p(d[["n_bids_a", "n_bids_b"]].min(axis=1))
    d["log_bids_max"] = np.log1p(d[["n_bids_a", "n_bids_b"]].max(axis=1))

    # asymmetry is 15.2% missing, which happens when a pair has no priced wins.
    d["asymmetry_missing"] = d["asymmetry"].isna().astype(int)

    # ---- derived behavioural features
    d["pair_win_share"] = d["wins_pair"] / d["n_shared"].clip(lower=1)
    d["other_win_share"] = d["wins_other"] / d["n_shared"].clip(lower=1)
    d["log_n_shared"] = np.log1p(d["n_shared"])
    d["log_value_a"] = np.log1p(d.get("med_lot_value_a", 0).fillna(0))
    d["log_value_b"] = np.log1p(d.get("med_lot_value_b", 0).fillna(0))
    d["size_gap"] = (d["log_value_a"] - d["log_value_b"]).abs()
    d["bids_min"] = d[["n_bids_a", "n_bids_b"]].min(axis=1)
    d["bids_max"] = d[["n_bids_a", "n_bids_b"]].max(axis=1)
    d["winrate_gap"] = (d["win_rate_a"] - d["win_rate_b"]).abs()

    feats = ["share_just_two", "asymmetry", "asymmetry_missing",
             "log_amount_ratio", "amount_ratio_missing", "mean_bidders",
             "log_n_shared", "pair_win_share", "other_win_share",
             "has_shared_owner", "n_shared_owners",
             "log_bids_min", "log_bids_max", "winrate_gap", "size_gap",
             "log_value_a", "log_value_b",
             "share_single_bid_a", "share_single_bid_b",
             "buyer_hhi_a", "buyer_hhi_b",
             "top_buyer_share_a", "top_buyer_share_b",
             "med_rel_won_a", "med_rel_won_b", "dq_rate_a", "dq_rate_b"]
    feats = [f for f in feats if f in d.columns]
    return d, feats


def label(d: pd.DataFrame) -> pd.DataFrame:
    """Attach the outcome: did either firm get a NEW AMCU decision after the cutoff?

    The important move here is `new = late - early`. Firms AMCU had ALREADY
    sanctioned before 2023 are excluded entirely rather than counted as positives.
    They were already known to the regulator, so predicting them rewards memory
    rather than forecasting, and it would inflate every metric. What is left is
    2,140 firms AMCU first sanctioned in 2023 or later.
    """
    a = pd.read_csv(AMCU / "amcu_decisions.csv", dtype=str, encoding="utf-8-sig")
    a["d"] = pd.to_datetime(a["decision_date"], errors="coerce")
    a = a[a["code"].fillna("").str.fullmatch(r"\d{8}") & a["d"].notna()]
    early = set(a.loc[a["d"] < CUT, "code"])
    late = set(a.loc[a["d"] >= CUT, "code"])
    new = late - early

    d["known_before"] = d["firm_a"].isin(early) | d["firm_b"].isin(early)
    d["y"] = (d["firm_a"].isin(new) | d["firm_b"].isin(new)).astype(int)
    return d


def prec_at_k(y, s, ks=(50, 100, 250, 500, 1000)):
    """Of the top k by score, what fraction were actually sanctioned?

    This is the metric a regulator cares about: if we hand you 50 firms to look at,
    how many are worth looking at. Note it is unstable at small k on this test set:
    precision@50 swung from 62% to 20% between two runs that differed only in
    feature transforms. Quote AUC and average precision; use precision@k for
    intuition, not for comparisons.
    """
    o = np.argsort(-s)
    return {k: float(np.asarray(y)[o[:k]].mean()) for k in ks if k <= len(y)}


def firm_level(d, msk, score, y):
    """Collapse pairs to firms. AMCU sanctions firms, and one prolific firm can sit
    in a hundred pairs: ranking pairs let a single sanctioned company occupy 94 of
    the top 100 and report it as 98% precision. A firm takes the best score of any
    pair it appears in."""
    rows = pd.concat([
        pd.DataFrame({"firm": d.loc[msk, "firm_a"].values, "s": score[msk],
                      "y": y[msk]}),
        pd.DataFrame({"firm": d.loc[msk, "firm_b"].values, "s": score[msk],
                      "y": y[msk]})])
    g = rows.groupby("firm").agg(s=("s", "max"), y=("y", "max")).reset_index()
    return g


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=20261022)
    ap.add_argument("--no-lgbm", action="store_true")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    out: list[str] = []

    def say(s=""):
        print(s)
        out.append(s)

    say("=" * 78)
    say("1. THE DESIGN")
    say("=" * 78)
    d, feats = build()
    d = label(d)
    say(f"co-bidding pairs                        : {len(d):>9,}")
    say(f"dropped, a firm was sanctioned pre-2023 : {int(d['known_before'].sum()):>9,}")
    d = d[~d["known_before"]].copy()
    base = d["y"].mean()
    say(f"pairs used                              : {len(d):>9,}")
    say(f"positives, newly sanctioned 2023-2026   : {int(d['y'].sum()):>9,} "
        f"({100 * base:.3f}%)")
    say(f"features                                : {len(feats)}")
    say("")
    say("Behaviour is 2019-2022, adjudication is 2023-2026. The model never sees a")
    say("decision that existed when the bidding happened.")

    X = d[feats].astype(float).replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median())
    y = d["y"].values

    # ---- three-way split: partition FIRMS, then keep only within-split pairs.
    #
    # This is Peter's train/test/validate, and it has to be done on FIRMS rather than
    # on rows. A firm appears in many pairs; if it lands in both train and test the
    # model has seen its outcome already and every number is inflated.
    # A first version assigned each pair by max(rank_a, rank_b), which does not
    # partition firms at all: 9,667 firms ended up in both train and test. Pairs that
    # straddle two splits are dropped rather than assigned, which costs rows and is
    # the only way the split means anything.
    firms = pd.unique(pd.concat([d["firm_a"], d["firm_b"]]))
    perm = rng.permutation(len(firms))
    n = len(firms)
    bucket = {}
    for i, f in enumerate(firms[perm]):
        bucket[f] = "train" if i < 0.6 * n else ("validation" if i < 0.8 * n else "test")
    sa = d["firm_a"].map(bucket)
    sb = d["firm_b"].map(bucket)
    same = sa.eq(sb)
    split = np.where(same, sa, "dropped")
    tr, va, te = split == "train", split == "validation", split == "test"

    say("")
    say("=" * 78)
    say("2. THREE-WAY SPLIT, FIRMS PARTITIONED")
    say("=" * 78)
    say("Firms are partitioned, then a pair is kept only if BOTH its firms landed in")
    say("the same split. Cross-split pairs are dropped. Validation picks the stopping")
    say("point; test is touched once.")
    say(f"   {'split':<14}{'pairs':>10}{'firms':>9}{'positives':>11}{'rate':>9}")
    for lab, msk in [("train", tr), ("validation", va), ("test", te)]:
        nf = len(set(d.loc[msk, "firm_a"]) | set(d.loc[msk, "firm_b"]))
        say(f"   {lab:<14}{int(msk.sum()):>10,}{nf:>9,}{int(y[msk].sum()):>11,}"
            f"{100 * y[msk].mean():>8.3f}%")
    say(f"   {'dropped':<14}{int((split == 'dropped').sum()):>10,}  (pair straddled "
        f"two splits)")
    ov = (set(d.loc[tr, 'firm_a']) | set(d.loc[tr, 'firm_b'])) &          (set(d.loc[te, 'firm_a']) | set(d.loc[te, 'firm_b']))
    say(f"   train/test firm overlap: {len(ov)}  (must be 0)")
    assert not ov, "firm leaked across splits"

    say("")
    say("=" * 78)
    say("3. MODELS")
    say("=" * 78)
    # Scaling matters for the logistic model and not at all for LightGBM, which
    # splits on thresholds and is invariant to any monotone transform. That is also
    # the proof that scaling was never this model's problem: the tree model, immune
    # to scaling, still lost to the linear one.
    sc = StandardScaler().fit(X[tr])
    # class_weight="balanced" because positives are ~11% of rows. Without it the
    # model can score well by predicting "no" for everything.
    lr = LogisticRegression(max_iter=3000, class_weight="balanced")
    lr.fit(sc.transform(X[tr]), y[tr])
    scores = {"logistic": lr.predict_proba(sc.transform(X))[:, 1]}

    if not a.no_lgbm:
        try:
            import lightgbm as lgb
            m = lgb.LGBMClassifier(
                n_estimators=2000, learning_rate=0.03, num_leaves=31,
                min_child_samples=50, subsample=0.8, colsample_bytree=0.8,
                random_state=a.seed, n_jobs=1, verbose=-1,
                scale_pos_weight=float((y[tr] == 0).sum() / max(1, (y[tr] == 1).sum())))
            # Early stopping on AP over a 6,300-row validation set is noisy and was
            # halting at 2 rounds. AUC is the more stable criterion at this size, with
            # generous patience; if the tree model still fails to beat the linear one
            # that is a result about the signal, not a tuning failure.
            m.fit(X[tr], y[tr], eval_set=[(X[va], y[va])], eval_metric="auc",
                  callbacks=[lgb.early_stopping(300, verbose=False)])
            say(f"   LightGBM stopped at {m.best_iteration_} rounds "
                f"(validation AUC, patience 300)")
            scores["lightgbm"] = m.predict_proba(X)[:, 1]
        except ImportError:
            say("   lightgbm not available, logistic only")
            m = None
    else:
        m = None

    say("")
    say(f"   {'model':<12}{'split':<12}{'AUC':>8}{'avg prec':>10}{'lift@100':>10}")
    results = {}
    for name, s in scores.items():
        for lab, msk in [("validation", va), ("TEST", te)]:
            auc = roc_auc_score(y[msk], s[msk])
            apr = average_precision_score(y[msk], s[msk])
            p = prec_at_k(y[msk], s[msk])
            lift = p.get(100, float("nan")) / y[msk].mean()
            say(f"   {name:<12}{lab:<12}{auc:>8.3f}{apr:>10.4f}{lift:>9.1f}x")
            results[(name, lab)] = (auc, apr, p)

    say("")
    say("=" * 78)
    say("4. THE NUMBER THAT MATTERS: PRECISION AT K, PER FIRM, ON THE TEST SET")
    say("=" * 78)
    best = "lightgbm" if "lightgbm" in scores else "logistic"
    fl = firm_level(d, te, scores[best], y)
    fb = fl["y"].mean()
    say(f"test firms: {len(fl):,}, of which newly sanctioned 2023-2026: "
        f"{int(fl['y'].sum()):,} ({100 * fb:.2f}%)")
    say("Of the top k FIRMS ranked on pre-2023 behaviour, how many did AMCU sanction")
    say("in 2023-2026? Firm level, because ranking pairs lets one prolific company")
    say("fill the list and inflate the number.")
    say(f"   {'k':>6}{'precision':>12}{'lift':>9}{'hits':>7}")
    for k, v in prec_at_k(fl["y"].values, fl["s"].values).items():
        say(f"   {k:>6}{100 * v:>11.1f}%{v / fb:>8.1f}x{int(round(v * k)):>7}")
    say("")
    say(f"   firm-level AUC {roc_auc_score(fl['y'], fl['s']):.3f}, "
        f"average precision {average_precision_score(fl['y'], fl['s']):.4f}")

    # ------------------------------------------------- the size-only baseline
    # The top coefficients are lot value and bid count, and share_just_two carries a
    # NEGATIVE weight. That is the signature of a model predicting exposure rather
    # than conduct: a bigger, busier firm bids more often, so it has more chances to
    # be investigated. If size alone reproduces the score, the behavioural features
    # are decoration and the result must not be described as predicting collusion.
    say("")
    say("=" * 78)
    say("4b. SIZE-ONLY BASELINE: IS IT CONDUCT, OR JUST BEING BIG AND BUSY?")
    say("=" * 78)
    SIZE = [c for c in ["log_bids_min", "log_bids_max", "log_value_a", "log_value_b",
                        "size_gap"] if c in X.columns]
    BEHAV = [c for c in feats if c not in SIZE]
    rows = []
    for lab, cols in [("size and activity only", SIZE),
                      ("behaviour only (no size)", BEHAV),
                      ("everything", feats)]:
        sc2 = StandardScaler().fit(X.loc[tr, cols])
        lr2 = LogisticRegression(max_iter=3000, class_weight="balanced")
        lr2.fit(sc2.transform(X.loc[tr, cols]), y[tr])
        sc_all = np.zeros(len(X))
        sc_all[:] = lr2.predict_proba(sc2.transform(X[cols]))[:, 1]
        f2 = firm_level(d, te, sc_all, y)
        auc = roc_auc_score(f2["y"], f2["s"])
        p50 = prec_at_k(f2["y"].values, f2["s"].values, ks=(50,))[50]
        say(f"   {lab:<28}{len(cols):>3} feats   firm AUC {auc:.3f}   "
            f"precision@50 {100 * p50:.1f}%")
        rows.append((lab, auc, p50))
    say("")
    say("   Read the first two lines against each other. If size alone matches the")
    say("   full model, this is a detection-exposure model wearing a collusion label.")

    say("")
    say("=" * 78)
    say("5. WHAT DRIVES IT")
    say("=" * 78)
    if m is not None:
        imp = pd.Series(m.feature_importances_, index=feats).sort_values(
            ascending=False)
        for k, v in imp.head(12).items():
            say(f"   {k:<26}{v:>8.0f}")
    coef = pd.Series(lr.coef_[0], index=feats).sort_values(key=abs, ascending=False)
    say("\n   logistic coefficients, standardised, top 10 by magnitude:")
    for k, v in coef.head(10).items():
        say(f"   {k:<26}{v:>+8.3f}")

    say("")
    say("=" * 78)
    say("6. IS IT LEARNING COLLUSION OR LEARNING AMCU?")
    say("=" * 78)
    hi = d[te].assign(s=scores[best][te]).nlargest(500, "s")
    lo = d[te].assign(s=scores[best][te]).nsmallest(500, "s")
    say(f"   {'feature':<26}{'top 500':>12}{'bottom 500':>13}")
    for f in ["share_just_two", "asymmetry", "has_shared_owner", "mean_bidders",
              "med_amount_ratio"]:
        if f in d.columns:
            say(f"   {f:<26}{hi[f].mean():>12.3f}{lo[f].mean():>13.3f}")
    say("")
    say("   High-scoring pairs that AMCU never sanctioned are the interesting set: if")
    say("   they look behaviourally like the sanctioned ones, they are either misses")
    say("   by AMCU or false positives, and only a case file separates the two.")

    d.assign(score=scores[best], score_logistic=scores.get("logistic", scores[best]),
             split=np.where(tr, "train", np.where(va, "validation",
                            np.where(te, "test", "dropped (straddles splits)")))
             )[["firm_a", "firm_b", "score", "score_logistic", "y", "split", "share_just_two",
                "asymmetry", "has_shared_owner", "n_shared"]] \
        .sort_values("score", ascending=False) \
        .to_csv(AMCU / "pair_risk_scores.csv", index=False)
    (AMCU / "pair_risk_model.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nwrote {AMCU / 'pair_risk_scores.csv'}")


if __name__ == "__main__":
    main()
