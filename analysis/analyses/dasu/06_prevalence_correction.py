# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 6: correct the recovered distribution for the model's own error before believing it.

Stage 5 reported the share of post-break conclusions carrying each recovered code, and compared
it to the pre-break share. Several codes moved a long way, for example `documentsForm` from
14.4% to 2.0%. Read naively that says DASU stopped finding form defects. It may equally say the
classifier cannot find them: its measured recall on `documentsForm` in the temporal holdout is
0.385, so it misses nearly two thirds of them.

Classify-and-count is a biased estimator of prevalence whenever the classifier is imperfect.
The standard fix is adjusted classify-and-count:

    p_true = (p_observed - FPR) / (TPR - FPR)

with TPR and FPR taken from a held-out evaluation. The temporal holdout is the right source,
because it was constructed as an extrapolation forward in time and that is what the post-break
application is. TPR is the measured recall. FPR is derived from the same table:

    tp = recall * n_gold
    fp = tp / precision - tp          (where precision > 0)
    FPR = fp / (N_test - n_gold)

The estimator is unstable when TPR - FPR is small, so any code where that denominator is under
0.15 is reported as not estimable rather than given a number nobody should trust.

Inputs: `baseline_temporal_per_code.csv`, `distribution_shift.csv`, `train_redacted.csv`.
Local, offline.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = DASU
MIN_SEPARATION = 0.15


def main() -> None:
    meta = json.loads((HERE / "baseline_meta.json").read_text())
    cut = pd.Timestamp(meta["cut"])

    tr = pd.read_csv(require(HERE / "train_redacted.csv"), dtype=str)
    tr = tr[tr["finding_redacted"].fillna("").str.len() > 200]
    tr["conclusion_date"] = pd.to_datetime(tr["conclusion_date"], errors="coerce")
    n_test = int((tr["conclusion_date"] >= cut).sum())
    print(f"temporal holdout size (N_test): {n_test:,}  [cut {meta['cut']}]")

    perf = pd.read_csv(HERE / "baseline_temporal_per_code.csv")
    shift = pd.read_csv(HERE / "distribution_shift.csv")
    d = shift.merge(perf[["code", "n", "precision", "recall"]], on="code", how="left")

    rows = []
    for _, r in d.iterrows():
        n_gold, prec, rec = r["n"], r["precision"], r["recall"]
        obs = r["post_pct"] / 100.0
        tpr = rec if pd.notna(rec) else np.nan
        if pd.notna(prec) and prec > 0 and pd.notna(rec) and n_gold > 0:
            tp = rec * n_gold
            fp = tp / prec - tp
            fpr = fp / max(1, n_test - n_gold)
        else:
            fpr = np.nan
        sep = (tpr - fpr) if pd.notna(tpr) and pd.notna(fpr) else np.nan
        if pd.notna(sep) and sep >= MIN_SEPARATION:
            adj = (obs - fpr) / sep
            adj = float(min(max(adj, 0.0), 1.0))
        else:
            adj = np.nan
        rows.append({"code": r["code"], "pre_pct": r["pre_pct"], "raw_post_pct": r["post_pct"],
                     "tpr": tpr, "fpr": fpr, "separation": sep,
                     "adj_post_pct": adj * 100 if pd.notna(adj) else np.nan,
                     "n_holdout_gold": n_gold})

    out = pd.DataFrame(rows).sort_values("pre_pct", ascending=False)
    print(f"\n{'code':<40}{'pre %':>8}{'raw %':>8}{'TPR':>7}{'FPR':>7}{'adj %':>8}{'adj-pre':>9}")
    for _, r in out.iterrows():
        adj = f"{r['adj_post_pct']:.1f}" if pd.notna(r["adj_post_pct"]) else "  n/e"
        dlt = (f"{r['adj_post_pct'] - r['pre_pct']:+.1f}"
               if pd.notna(r["adj_post_pct"]) else "    .")
        tpr = f"{r['tpr']:.2f}" if pd.notna(r["tpr"]) else "  . "
        fpr = f"{r['fpr']:.3f}" if pd.notna(r["fpr"]) else "   . "
        print(f"{r['code']:<40}{r['pre_pct']:>7.1f}%{r['raw_post_pct']:>7.1f}%"
              f"{tpr:>7}{fpr:>7}{adj:>8}{dlt:>9}")

    est = out[out["adj_post_pct"].notna()]
    print(f"\n  codes with a usable correction : {len(est)} of {len(out)} "
          f"(TPR - FPR >= {MIN_SEPARATION})")
    print(f"  not estimable                  : "
          f"{', '.join(out.loc[out['adj_post_pct'].isna(), 'code'].tolist()) or 'none'}")

    from scipy import stats
    big = est[est["pre_pct"] >= 1.0]
    rho_raw, p_raw = stats.spearmanr(big["pre_pct"], big["raw_post_pct"])
    rho_adj, p_adj = stats.spearmanr(big["pre_pct"], big["adj_post_pct"])
    print(f"\n  rank correlation pre vs post, over the {len(big)} codes above 1% pre-break:")
    print(f"    raw classify-and-count : {rho_raw:+.3f}  (p = {p_raw:.4f})")
    print(f"    error-corrected        : {rho_adj:+.3f}  (p = {p_adj:.4f})")

    moved = est[(est["pre_pct"] >= 2.0) &
                ((est["adj_post_pct"] - est["pre_pct"]).abs() >= 5.0)]
    print(f"\n  codes still moving 5+ points after correction: {len(moved)}")
    for _, r in moved.iterrows():
        print(f"    {r['code']:<40}{r['pre_pct']:>6.1f}% -> {r['adj_post_pct']:>5.1f}%  "
              f"({r['adj_post_pct'] - r['pre_pct']:+.1f} pp)")

    out.to_csv(HERE / "distribution_shift_corrected.csv", index=False)
    print("\nwrote distribution_shift_corrected.csv")
    print("\nOnly the corrected column should be compared to the pre-break share. The raw")
    print("column is what a naive classify-and-count would have reported, and it overstates")
    print("the decline of every code the classifier is weak at.")


if __name__ == "__main__":
    main()
