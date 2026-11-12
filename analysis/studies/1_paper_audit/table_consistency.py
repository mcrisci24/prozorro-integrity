# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Internal-consistency audit of the paper's own results tables.

The predecessor paper's Table 3 did not cohere with itself - prevalence, precision, recall and
accuracy could not all be true at once - and that was only found by recomputing the arithmetic
from the table. This run does the same check on `papers/cartel-screening/results/tables/`, before
trusting any number in the manuscript.

Identities that must hold exactly, for every fold and model:

    base_rate == positives / n
    lift@k    == p@k / base_rate
    r@k       == p@k * k / positives
    *_lo      <= point estimate <= *_hi      (bootstrap interval brackets the estimate)

Also checked: whether any two models are byte-identical across all 38 columns, which would mean
the table reports the same fit twice under two names.

Read-only, local, no warehouse. Needs only the committed CSVs.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, MATT, REF, ROOT  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd

REPO = MATT / "prozorro-research-master-main (1)" / "prozorro-research-master-main"
TAB = REPO / "papers" / "cartel-screening" / "results" / "tables"
KS = [50, 100, 250, 500, 1000]
TOL = 5e-4          # the table is rounded to 4 decimals, so allow half a unit in the last place


def main() -> None:
    t3 = pd.read_csv(TAB / "T3_model_metrics.csv")
    print(f"T3_model_metrics.csv: {len(t3)} rows, {t3['fold'].nunique()} folds, "
          f"{t3['model'].nunique()} models")

    fails: list[str] = []

    # 1. base_rate == positives / n
    br = t3["positives"] / t3["n"]
    bad = (br - t3["base_rate"]).abs() > TOL
    print(f"\n=== base_rate == positives / n ===")
    print(f"  rows checked {len(t3)}, failures {int(bad.sum())}")
    for _, r in t3[bad].iterrows():
        fails.append(f"base_rate {r['fold']}/{r['model']}: table {r['base_rate']:.4f} "
                     f"vs {r['positives'] / r['n']:.6f}")

    # 2. lift@k == p@k / base_rate
    print("\n=== lift@k == p@k / base_rate ===")
    for k in KS:
        exp = t3[f"p@{k}"] / t3["base_rate"]
        d = (exp - t3[f"lift@{k}"]).abs()
        n_bad = int((d > 1e-2).sum())
        print(f"  k={k:<5} max abs deviation {d.max():.4f}   failures {n_bad}")
        for _, r in t3[d > 1e-2].iterrows():
            fails.append(f"lift@{k} {r['fold']}/{r['model']}: table {r[f'lift@{k}']:.4f} "
                         f"vs {r[f'p@{k}'] / r['base_rate']:.4f}")

    # 3. r@k == p@k * k / positives
    print("\n=== r@k == p@k * k / positives ===")
    for k in KS:
        exp = t3[f"p@{k}"] * k / t3["positives"]
        d = (exp - t3[f"r@{k}"]).abs()
        n_bad = int((d > TOL).sum())
        print(f"  k={k:<5} max abs deviation {d.max():.6f}   failures {n_bad}")
        for _, r in t3[d > TOL].iterrows():
            fails.append(f"r@{k} {r['fold']}/{r['model']}: table {r[f'r@{k}']:.4f} "
                         f"vs {r[f'p@{k}'] * k / r['positives']:.4f}")

    # 4. bootstrap intervals bracket the point estimate
    print("\n=== bootstrap interval brackets the point estimate ===")
    pairs = [("pr_auc", "pr_auc_lo", "pr_auc_hi"), ("roc_auc", "roc_auc_lo", "roc_auc_hi"),
             ("p@100", "p@100_lo", "p@100_hi"), ("p@250", "p@250_lo", "p@250_hi"),
             ("p@500", "p@500_lo", "p@500_hi"),
             ("recall@1%", "recall@1%_lo", "recall@1%_hi"),
             ("recall@5%", "recall@5%_lo", "recall@5%_hi")]
    for pt, lo, hi in pairs:
        if not {pt, lo, hi} <= set(t3.columns):
            continue
        bad = (t3[pt] < t3[lo] - TOL) | (t3[pt] > t3[hi] + TOL)
        print(f"  {pt:<12} outside its own CI: {int(bad.sum())} of {len(t3)}")
        for _, r in t3[bad].iterrows():
            fails.append(f"{pt} {r['fold']}/{r['model']}: {r[pt]:.4f} outside "
                         f"[{r[lo]:.4f}, {r[hi]:.4f}]")

    # 5. duplicate model rows
    print("\n=== are any two models identical across every column? ===")
    num = t3.select_dtypes(include=[np.number]).columns.tolist()
    dups = []
    for fold, g in t3.groupby("fold"):
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                a, b = g.iloc[i], g.iloc[j]
                if np.allclose(a[num].astype(float), b[num].astype(float),
                               rtol=0, atol=1e-9, equal_nan=True):
                    dups.append((fold, a["model"], b["model"]))
    if dups:
        for fold, a, b in dups:
            print(f"  {fold}: {a}  ==  {b}   (identical in all {len(num)} numeric columns)")
    else:
        print("  none")

    # 6. the headline, restated from the table
    print("\n=== the headline row, as the table reports it ===")
    for fold in sorted(t3["fold"].unique()):
        g = t3[(t3["fold"] == fold)]
        best = g.loc[g["pr_auc"].idxmax()]
        ens = g[g["model"] == "M6_ensemble"]
        print(f"  {fold}: best PR-AUC {best['model']} {best['pr_auc']:.4f} "
              f"(lift {best['pr_auc'] / best['base_rate']:.2f}x over base {best['base_rate']:.4f})")
        if len(ens):
            e = ens.iloc[0]
            print(f"      M6_ensemble {e['pr_auc']:.4f}, PR-AUC lift "
                  f"{e['pr_auc'] / e['base_rate']:.2f}x, P@100 {e['p@100']:.3f}, "
                  f"CI [{e['pr_auc_lo']:.4f}, {e['pr_auc_hi']:.4f}]")

    # other tables, lightly
    for name in ("T8_pair_recovery.csv", "T5_robustness.csv", "T0_amcu_by_year.csv"):
        p = TAB / name
        if not p.exists():
            continue
        d = pd.read_csv(p)
        print(f"\n=== {name} ===  {d.shape[0]} rows x {d.shape[1]} cols")
        print("  " + ", ".join(d.columns[:12]))
        with pd.option_context("display.width", 200):
            print(d.head(12).to_string(index=False))

    print("\n" + "=" * 70)
    if fails:
        print(f"{len(fails)} INCONSISTENCIES:")
        for f in fails[:40]:
            print(f"  - {f}")
    else:
        print("No arithmetic inconsistency found in T3. Every identity holds to rounding.")
    print("This checks the tables against themselves. It does not verify them against the")
    print("warehouse, and it cannot detect an error shared by the metric code and the table.")


if __name__ == "__main__":
    main()
