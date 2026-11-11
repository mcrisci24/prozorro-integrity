# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Recompute the paper's F1-fold headline metrics against the rebuilt AMCU labels.

Paper (v3.4, 144/264 snapshots), test origin 2022-12-31, sanctions to 2026-09-21:
    screened 60,466 | seeds 527 | positives 1,745 | base rate 0.0289
    M6_ensemble PR-AUC 0.1012, lift 3.5x, P@100 0.270, ROC-AUC 0.774

This rebuild has 265/265 snapshots: +609 decision-firm rows, +68 firms, +376 decision events.
More positives raises the base rate, which mechanically lowers lift even if ranking is unchanged,
so lift and PR-AUC must be read together.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

V34 = SCRATCH / "v34"
AMCU = AMCU / "amcu_decisions_court.csv"
ORIGIN = pd.Timestamp("2022-12-31")
LABEL_END = pd.Timestamp("2026-09-21")

MODELS = ["M0_activity", "M1_screens", "M1_lr", "M1c_cri", "M2_identity", "M3b_no_identity"]


def precision_at_k(y: np.ndarray, s: np.ndarray, k: int) -> float:
    idx = np.argsort(-s)[:k]
    return float(y[idx].mean())


def main() -> None:
    amcu = pd.read_csv(AMCU, dtype=str)
    amcu["decision_date"] = pd.to_datetime(amcu["decision_date"], errors="coerce")
    amcu = amcu[amcu["decision_date"].notna()]

    seeds = set(amcu.loc[amcu["decision_date"] <= ORIGIN, "code"])
    post = amcu[(amcu["decision_date"] > ORIGIN) & (amcu["decision_date"] <= LABEL_END)]
    positives = set(post["code"])
    # a firm sanctioned before the origin is a seed, not a test positive
    positives_clean = positives - seeds

    print(f"rebuilt register: {len(amcu):,} dated rows, {amcu['code'].nunique():,} firms")
    print(f"  sanctioned on or before {ORIGIN:%Y-%m-%d} (seeds) : {len(seeds):,}")
    print(f"  sanctioned after, to {LABEL_END:%Y-%m-%d}          : {len(positives):,}")
    print(f"  after excluding seeds (test positives)            : {len(positives_clean):,}")
    print(f"\npaper, same origin: 527 seeds, 1,745 positives, base rate 0.0289\n")

    rows = []
    for m in MODELS:
        p = V34 / f"{m}.parquet"
        if not p.exists():
            continue
        sc = pd.read_parquet(p)
        sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
        sc = sc[~sc["edrpou"].isin(seeds)].copy()          # screened population
        sc["y"] = sc["edrpou"].isin(positives_clean).astype(int)
        y, s = sc["y"].to_numpy(), sc["score"].to_numpy()
        if y.sum() < 20:
            continue
        base = y.mean()
        ap = average_precision_score(y, s)
        rows.append({
            "model": m, "n": len(sc), "positives": int(y.sum()), "base_rate": base,
            "pr_auc": ap, "lift": ap / base, "roc_auc": roc_auc_score(y, s),
            "p_at_100": precision_at_k(y, s, 100), "p_at_250": precision_at_k(y, s, 250),
            "p_at_500": precision_at_k(y, s, 500),
        })

    df = pd.DataFrame(rows).sort_values("pr_auc", ascending=False)
    print(f"{'model':<18}{'n':>8}{'pos':>7}{'base':>8}{'PR-AUC':>9}{'lift':>7}"
          f"{'ROC':>7}{'P@100':>8}{'P@250':>8}{'P@500':>8}")
    print("-" * 88)
    for _, r in df.iterrows():
        print(f"{r['model']:<18}{r['n']:>8,.0f}{r['positives']:>7,.0f}{r['base_rate']:>8.4f}"
              f"{r['pr_auc']:>9.4f}{r['lift']:>6.1f}x{r['roc_auc']:>7.3f}"
              f"{r['p_at_100']:>8.3f}{r['p_at_250']:>8.3f}{r['p_at_500']:>8.3f}")
    print("-" * 88)
    print("paper M6_ensemble (144/264 labels): PR-AUC 0.1012  lift 3.5x  ROC 0.774  P@100 0.270")
    print("NOTE: M6_ensemble is not in the committed score files, so the closest comparator")
    print("      here is the best single model, not the ensemble the paper headlines.")

    df.to_csv(Path(AMCU).parent / "recomputed_metrics.csv", index=False)
    print(f"\nwrote recomputed_metrics.csv")


if __name__ == "__main__":
    main()
