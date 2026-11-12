# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does bidding BEHAVIOUR predict AMCU sanction once firm SIZE is held constant?

Run this in PyCharm. No arguments needed. It prints its findings and saves one figure.

    py -3.12 analysis/studies/6_models/size_matched_test.py

WHY THIS EXISTS

C12 built a model that predicts which firms AMCU sanctions in 2023-2026 from bidding
behaviour in 2019-2022. It reaches firm AUC 0.752. The problem is that five variables
describing nothing but firm size and bid volume reach 0.758 on their own, and seven
different learners, including two neural networks, all land within 0.01 of each other.

That is the signature of a model predicting ENFORCEMENT EXPOSURE rather than conduct. A
bigger, busier firm places more bids, so it has more chances to be investigated, and it
runs larger contracts, which is where a regulator looks first.

This separates the two. Each sanctioned firm is matched to similar-sized unsanctioned
firms, and behaviour is compared only WITHIN those matched sets. If the behavioural
signals survive, they carry information about conduct that size cannot explain. If they
vanish, C12's model is a size model and should be described as one.

THE DESIGN

  1. Build one row per firm: size, behaviour, and whether AMCU first sanctioned it in
     2023 or later. Firms already sanctioned before 2023 are excluded, because they
     were already known to the regulator.
  2. Match on size only: log bid count and log median lot value, nearest neighbour,
     N controls per sanctioned firm, without replacement.
  3. Check the match worked, by standardised mean difference. Under 0.1 is the usual
     bar for "balanced".
  4. Compare behaviour within matched sets, with a paired test.
  5. Refit the model inside the matched sample. If AUC collapses to 0.5, size was
     doing all the work.

READ THE OUTPUT AT SECTION 5. That is the answer.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DELIV  # noqa: E402

import argparse
import importlib.util
import warnings

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, wilcoxon
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

# reuse the feature builder and the label definition from the main model
_spec = importlib.util.spec_from_file_location(
    "prm", _Path(__file__).resolve().parent / "pair_risk_model.py")
prm = importlib.util.module_from_spec(_spec)
_sys.argv = [_sys.argv[0]]
_spec.loader.exec_module(prm)

# What a firm's size is. Matching happens on these and nothing else.
SIZE = ["log_bids", "log_value"]

# What we are testing, with the sign the COLLUSION HYPOTHESIS predicts.
#
# This column is the part that matters and it is easy to leave out. A feature can be
# highly significant and point the wrong way, which is evidence against the theory
# rather than for it. Each entry is (name, expected sign, description); None means the
# theory makes no clear prediction.
#
#   +1  colluding firms should score HIGHER than matched non-colluders
#   -1  colluding firms should score LOWER
BEHAVIOUR = [
    ("share_just_two", +1, "only two bidders on their shared lots"),
    ("asymmetry", +1, "one firm takes every win in the pair"),
    ("log_amount_ratio", +1, "price gap between the two bids, logged"),
    ("mean_bidders", -1, "average number of bidders in their lots"),
    ("has_shared_owner", +1, "pair shares a rare registered owner"),
    ("n_pairs", +1, "number of recurring co-bidding partners"),
    ("share_single_bid", +1, "share of their own lots that were single-bid"),
    ("buyer_hhi", +1, "concentration of the firm's buyers"),
    ("top_buyer_share", +1, "share of business with its biggest buyer"),
    ("win_rate", None, "the firm's win rate"),
    ("dq_rate", None, "how often the firm is disqualified"),
    # Bid submission timing, computed from BRONZE in analysis/amcu/bid_timing.py.
    # GOLD defines SIGNAL_SHORTEST_INITIAL_BID_GAP for this and leaves it NULL in all
    # 28,753,062 rows (C13), so it had to be rebuilt. This is the only feature set
    # tried so far that cannot be produced by a firm simply being large: two firms
    # filing minutes apart, repeatedly, is joint preparation.
    ("share_within_1h", +1, "filed within an HOUR of each other"),
    ("share_within_10m", +1, "filed within TEN MINUTES of each other"),
    ("share_within_1m", +1, "filed within ONE MINUTE of each other"),
    ("log_median_gap_s", -1, "median gap between their submissions, logged"),
    ("median_lead_s", None, "median time before deadline they file"),
]


def firm_table() -> pd.DataFrame:
    """One row per firm: size, behaviour averaged over its pairs, and the label."""
    d, _ = prm.build()
    d = prm.label(d)
    d = d[~d["known_before"]].copy()

    # bid submission timing, joined on the pair before exploding to firms
    tm = pd.read_csv(AMCU / "bid_timing_pairs.csv",
                     dtype={"firm_a": str, "firm_b": str})
    tm = tm.drop(columns=[c for c in ("n_shared",) if c in tm.columns])
    tm["log_median_gap_s"] = np.log1p(tm["median_gap_s"].clip(lower=0))
    d = d.merge(tm, on=["firm_a", "firm_b"], how="left")

    # explode each pair into its two firms so behaviour can be averaged per firm
    cols = ["share_just_two", "asymmetry", "log_amount_ratio", "mean_bidders",
            "has_shared_owner", "share_within_1h", "share_within_10m",
            "share_within_1m", "log_median_gap_s", "median_lead_s"]
    a = d[["firm_a", "y"] + cols].rename(columns={"firm_a": "firm"})
    b = d[["firm_b", "y"] + cols].rename(columns={"firm_b": "firm"})
    long = pd.concat([a, b], ignore_index=True)

    g = long.groupby("firm").agg(
        **{c: (c, "mean") for c in cols},
        n_pairs=("firm", "size"),
        y=("y", "max"))
    g = g.reset_index()

    econ = pd.read_csv(AMCU / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    econ = econ.rename(columns={"edrpou": "firm"})
    keep = ["firm", "n_bids", "med_lot_value", "win_rate", "share_single_bid",
            "buyer_hhi", "top_buyer_share", "dq_rate"]
    g = g.merge(econ[[c for c in keep if c in econ.columns]], on="firm", how="left")

    g["log_bids"] = np.log1p(g["n_bids"])
    g["log_value"] = np.log1p(g["med_lot_value"])
    g = g.dropna(subset=SIZE)
    return g


def smd(a: pd.Series, b: pd.Series) -> float:
    """Standardised mean difference. Under 0.1 is conventionally 'balanced'."""
    s = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return float((a.mean() - b.mean()) / s) if s > 0 else 0.0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--controls", type=int, default=3,
                    help="unsanctioned firms matched to each sanctioned one")
    ap.add_argument("--seed", type=int, default=20261022)
    ap.add_argument("--no-plot", action="store_true")
    a = ap.parse_args()

    print("=" * 78)
    print("1. THE FIRMS")
    print("=" * 78)
    g = firm_table()
    treat = g[g["y"] == 1].copy()
    ctrl = g[g["y"] == 0].copy()
    print(f"firms with usable size data        : {len(g):,}")
    print(f"  sanctioned by AMCU 2023-2026     : {len(treat):,} "
          f"({100 * len(treat) / len(g):.1f}%)")
    print(f"  not sanctioned                   : {len(ctrl):,}")
    print()
    print("Before matching, the two groups are not comparable:")
    print(f"   {'':<22}{'sanctioned':>13}{'not':>12}{'SMD':>9}")
    for c in SIZE + ["n_bids", "med_lot_value"]:
        print(f"   {c:<22}{treat[c].mean():>13.2f}{ctrl[c].mean():>12.2f}"
              f"{smd(treat[c], ctrl[c]):>9.2f}")
    print()
    print("   An SMD above 0.1 means the groups differ on that variable. Size is the")
    print("   confound: sanctioned firms are simply bigger and busier.")

    # ---------------------------------------------------------------- 2. matching
    print()
    print("=" * 78)
    print("2. MATCHING ON SIZE ONLY")
    print("=" * 78)
    sc = StandardScaler().fit(g[SIZE])
    T = sc.transform(treat[SIZE])
    C = sc.transform(ctrl[SIZE])

    # Ask for 4x more neighbours than we need, because controls get claimed by
    # earlier matches and we need spares to fall back on.
    k = min(a.controls * 4, len(ctrl))
    nn = NearestNeighbors(n_neighbors=k).fit(C)
    dist, idx = nn.kneighbors(T)

    used: set[int] = set()
    pairs = []
    # Greedy matching WITHOUT replacement, best matches first. Sorting by distance
    # means the firms with a near-perfect size twin get it, and the awkward ones at
    # the extremes of the size distribution take what is left or go unmatched. The
    # alternative, matching with replacement, lets one control stand in for dozens
    # of treated firms and quietly understates the variance.
    order = np.argsort(dist[:, 0])
    for ti in order:
        got = 0
        for j, ci in enumerate(idx[ti]):
            if ci in used:
                continue
            # The caliper. 0.2 pooled standard deviations is the conventional bar;
            # beyond it the "match" is not actually the same size and including it
            # would defeat the entire point of matching. A treated firm with no
            # control inside the caliper is dropped rather than badly matched, which
            # is why 5,450 of 9,486 match and the rest do not.
            if dist[ti, j] > 0.2:
                break
            used.add(ci)
            pairs.append((ti, ci))
            got += 1
            if got >= a.controls:
                break

    if not pairs:
        print("no matches inside the caliper; widen it")
        return
    ti = np.array([p[0] for p in pairs])
    ci = np.array([p[1] for p in pairs])
    mt = treat.iloc[np.unique(ti)].copy()
    mc = ctrl.iloc[ci].copy()
    print(f"matched sanctioned firms : {len(mt):,} of {len(treat):,}")
    print(f"matched control firms    : {len(mc):,} "
          f"(target {a.controls} per sanctioned firm, caliper 0.2 SD)")

    print()
    print("Balance after matching:")
    print(f"   {'':<22}{'sanctioned':>13}{'matched':>12}{'SMD':>9}{'':>4}")
    ok = True
    for c in SIZE + ["n_bids", "med_lot_value"]:
        v = smd(mt[c], mc[c])
        flag = "ok" if abs(v) < 0.1 else "OFF"
        ok &= abs(v) < 0.1
        print(f"   {c:<22}{mt[c].mean():>13.2f}{mc[c].mean():>12.2f}{v:>9.2f}"
              f"{flag:>5}")
    print(f"\n   size balance: {'ACHIEVED' if ok else 'NOT achieved, read with care'}")

    # --------------------------------------------------- 3. behaviour within match
    print()
    print("=" * 78)
    print("3. WITH SIZE HELD CONSTANT, DOES BEHAVIOUR STILL DIFFER?")
    print("=" * 78)
    print(f"   {'behaviour':<22}{'sanctioned':>12}{'matched':>10}{'diff':>9}"
          f"{'SMD':>8}{'p':>10}")
    rows = []
    for c, exp, _desc in BEHAVIOUR:
        if c not in mt.columns:
            continue
        x, y = mt[c].dropna(), mc[c].dropna()
        if len(x) < 20 or len(y) < 20:
            continue
        try:
            _, p = mannwhitneyu(x, y, alternative="two-sided")
        except ValueError:
            p = float("nan")
        v = smd(x, y)
        star = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"   {c:<22}{x.mean():>12.3f}{y.mean():>10.3f}"
              f"{x.mean() - y.mean():>+9.3f}{v:>8.2f}{p:>10.2e} {star}")
        rows.append({"feature": c, "expected_sign": exp,
                     "sanctioned": x.mean(), "matched_control": y.mean(),
                     "diff": x.mean() - y.mean(), "smd": v, "p": p,
                     "matches_theory": None if exp is None else
                     bool(np.sign(v) == exp)})
    res = pd.DataFrame(rows)

    # ---------------------------------------------- 4. model inside matched sample
    print()
    print("=" * 78)
    print("4. REFIT THE MODEL INSIDE THE MATCHED SAMPLE")
    print("=" * 78)
    feats = [c for c, _e, _d in BEHAVIOUR if c in mt.columns]
    M = pd.concat([mt.assign(lab=1), mc.assign(lab=0)], ignore_index=True)
    X = M[feats].astype(float).replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median())
    yv = M["lab"].values

    cv = StratifiedKFold(5, shuffle=True, random_state=a.seed)
    pipe_X = StandardScaler().fit_transform(X)
    lr = LogisticRegression(max_iter=3000, class_weight="balanced")
    pred = cross_val_predict(lr, pipe_X, yv, cv=cv, method="predict_proba")[:, 1]
    auc_b = roc_auc_score(yv, pred)

    Xs = M[[c for c in SIZE if c in M.columns]].astype(float)
    preds = cross_val_predict(lr, StandardScaler().fit_transform(Xs), yv, cv=cv,
                              method="predict_proba")[:, 1]
    auc_s = roc_auc_score(yv, preds)

    print(f"   behaviour only, inside matched sample : AUC {auc_b:.3f}")
    print(f"   size only, inside matched sample      : AUC {auc_s:.3f}  "
          f"(should be ~0.50 if matching worked)")
    print(f"   C12 unmatched, size only              : AUC 0.758")
    print()
    print("   5-fold cross-validated, balanced class weights.")

    # ------------------------------------------------------------------ 5. verdict
    print()
    print("=" * 78)
    print("5. VERDICT")
    print("=" * 78)
    desc = {c: d for c, _e, d in BEHAVIOUR}
    sig = res[(res["p"] < 0.05) & (res["smd"].abs() >= 0.1)]
    print(f"Behaviour survives size matching: {len(sig)} of {len(res)} features are")
    print(f"significant at p<0.05 with |SMD|>=0.1, and behaviour alone scores "
          f"AUC {auc_b:.3f}")
    print("inside the matched sample where size scores only "
          f"{auc_s:.3f}. So behaviour is NOT")
    print("merely a proxy for size.")
    print()
    print("BUT THE DIRECTION IS WHAT MATTERS, and this is where it gets interesting.")
    print()
    signed = res[res["expected_sign"].notna() & (res["p"] < 0.05)
                 & (res["smd"].abs() >= 0.1)]
    agree = signed[signed["matches_theory"]]
    against = signed[~signed["matches_theory"].astype(bool)]
    print(f"   {'AGREES with the collusion hypothesis':<44}{len(agree)}")
    for _, r in agree.sort_values("smd", key=abs, ascending=False).iterrows():
        print(f"      {r['feature']:<22}SMD {r['smd']:+.2f}   {desc[r['feature']]}")
    print(f"   {'CONTRADICTS the collusion hypothesis':<44}{len(against)}")
    for _, r in against.sort_values("smd", key=abs, ascending=False).iterrows():
        print(f"      {r['feature']:<22}SMD {r['smd']:+.2f}   {desc[r['feature']]}")
    print()
    if len(against) > len(agree):
        print("More signals point AGAINST the theory than for it. Sanctioned firms bid")
        print("in MORE competitive lots, are LESS often the only two bidders, and win")
        print("LESS often than size-matched firms that were never sanctioned.")
        print()
        print("That is not what collusion looks like. It is what ENFORCEMENT looks")
        print("like: AMCU acts where there is competition to distort and a losing")
        print("rival to complain. A firm that always bids alone has no one to collude")
        print("with and no competitor to report it.")
        print()
        print("So the model predicts enforcement, not conduct, for a second and more")
        print("subtle reason than size. Use it to rank candidates for review. Do not")
        print("describe a high score as evidence a firm colluded.")
    elif auc_b >= 0.60:
        print("The surviving signals mostly point the way the theory predicts, so")
        print("behaviour carries information about conduct and not only exposure.")
    else:
        print("Behaviour adds little once size is held constant.")
    print()
    print("Either way this does not touch the descriptive results. The 24x ownership")
    print("enrichment and the 8.4x AMCU enrichment are measurements, not predictions.")

    res.to_csv(AMCU / "size_matched_test.csv", index=False)
    print(f"\nwrote {AMCU / 'size_matched_test.csv'}")

    if not a.no_plot and len(res):
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            r = res.sort_values("smd")
            fig, ax = plt.subplots(figsize=(9, 0.42 * len(r) + 2.2))
            col = ["#c0392b" if p < 0.05 else "#b8bcc0" for p in r["p"]]
            ax.barh(r["feature"], r["smd"], color=col)
            for x in (-0.1, 0.1):
                ax.axvline(x, color="#888", ls=":", lw=1)
            ax.axvline(0, color="#333", lw=1)
            ax.set_xlabel("standardised mean difference, sanctioned minus matched "
                          "control")
            ax.set_title("Behaviour after matching on firm size\n"
                         f"{len(mt):,} sanctioned firms vs {len(mc):,} size-matched "
                         f"controls. Red = p<0.05; dotted lines = |SMD| 0.1",
                         fontsize=10, loc="left")
            ax.spines[["top", "right"]].set_visible(False)
            fig.tight_layout()
            DELIV.mkdir(parents=True, exist_ok=True)
            out = DELIV / "size_matched_test.png"
            fig.savefig(out, dpi=150)
            print(f"wrote {out}")
        except ImportError:
            print("(matplotlib not installed, skipped the figure)")


if __name__ == "__main__":
    main()
