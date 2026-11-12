# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Referee R7: is the model learning collusion, or learning one regulator's house style?

AMCU is 45 separate offices - a central committee plus regional departments - and they do not
investigate alike. If the ranking only works where the training labels came from, the paper is
measuring enforcement style rather than coordination.

A true leave-one-office-out *retrain* needs `firm_features_*.parquet`, which is not in the
repository (the build stage writes it to a cloud run directory). What is on disk is the committed
v3.4 score files and the rebuilt register with a normalised office per decision, and those
support the test that actually matters:

  1. per-office detection at the test origin, for every office with enough positives;
  2. each office's exposure in the TRAINING label windows;
  3. the correlation between the two - if the model had learned office-specific style, offices
     that supplied many training positives would be detected far better than offices that
     supplied few;
  4. offices with ZERO training exposure, which are a genuine held-out-office test requiring
     no retraining at all.

Train origins 2018-12-31 / 2019-12-31 / 2020-12-31, each with a 2-year label window.
Test origin 2022-12-31, labels to 2026-09-21. Firms sanctioned on or before the test origin are
seeds and are dropped, exactly as `build.py` does.

Read-only, local. No warehouse access needed.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

V34 = SCRATCH / "v34"
AMCU = Path(__file__).resolve().parent / "amcu_decisions_court.csv"

TEST_ORIGIN = pd.Timestamp("2022-12-31")
TEST_END = pd.Timestamp("2026-09-21")
TRAIN_ORIGINS = [pd.Timestamp(d) for d in ("2018-12-31", "2019-12-31", "2020-12-31")]
TRAIN_HORIZON_YEARS = 2
MIN_POS = 10          # do not report an office thinner than this
MODELS = ["M2_identity", "M1_screens", "M3b_no_identity", "M1_lr", "M0_activity", "M1c_cri"]


def load_register() -> pd.DataFrame:
    d = pd.read_csv(AMCU, dtype=str)
    d["decision_date"] = pd.to_datetime(d["decision_date"], errors="coerce")
    d = d[d["decision_date"].notna() & d["code"].notna()].copy()
    d["code"] = d["code"].str.strip()
    d["body_norm"] = d["body_norm"].fillna("(unrecorded)")
    return d


def first_decision(d: pd.DataFrame) -> pd.DataFrame:
    """One row per firm: its earliest decision, and the office that issued it."""
    return (d.sort_values(["decision_date", "decision_number"])
             .groupby("code", as_index=False)
             .first()[["code", "decision_date", "body_norm"]])


def train_exposure(d: pd.DataFrame) -> pd.Series:
    """Distinct firms each office contributes as a positive across the three train origins."""
    rows = []
    for T in TRAIN_ORIGINS:
        end = T + pd.DateOffset(years=TRAIN_HORIZON_YEARS)
        fd = first_decision(d)
        seeds = set(fd.loc[fd["decision_date"] <= T, "code"])
        win = fd[(fd["decision_date"] > T) & (fd["decision_date"] <= end)
                 & ~fd["code"].isin(seeds)]
        rows.append(win[["code", "body_norm"]].assign(origin=T))
    tr = pd.concat(rows, ignore_index=True)
    return tr.groupby("body_norm")["code"].nunique().sort_values(ascending=False)


def main() -> None:
    d = load_register()
    fd = first_decision(d)
    print(f"register: {len(d):,} decision-firm rows, {d['code'].nunique():,} firms, "
          f"{d['body_norm'].nunique()} normalised offices")

    seeds = set(fd.loc[fd["decision_date"] <= TEST_ORIGIN, "code"])
    test_pos = fd[(fd["decision_date"] > TEST_ORIGIN) & (fd["decision_date"] <= TEST_END)
                  & ~fd["code"].isin(seeds)]
    office_of = dict(zip(test_pos["code"], test_pos["body_norm"]))
    print(f"  seeds (sanctioned on or before {TEST_ORIGIN:%Y-%m-%d}) : {len(seeds):,}")
    print(f"  test positives, first decision in the window        : {len(test_pos):,}")

    exposure = train_exposure(d)
    print(f"  offices with any training exposure                  : "
          f"{(exposure > 0).sum()} of {d['body_norm'].nunique()}")

    all_rows, per_model_corr = [], []
    for m in MODELS:
        p = V34 / f"{m}.parquet"
        if not p.exists():
            continue
        sc = pd.read_parquet(p)
        sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
        sc = sc[~sc["edrpou"].isin(seeds)].copy()
        sc["pct"] = sc["score"].rank(pct=True, method="average")
        sc["top_decile"] = (sc["pct"] > 0.90).astype(int)
        sc["office"] = sc["edrpou"].map(office_of)
        pos = sc[sc["office"].notna()]
        if len(pos) < MIN_POS:
            continue

        overall_top = pos["top_decile"].mean()
        print(f"\n=== {m} ===  screened {len(sc):,} | positives {len(pos):,} | "
              f"share in top decile {overall_top:.3f} (lift {overall_top / 0.10:.2f}x)")
        print(f"  {'office':<40}{'pos':>5}{'train':>7}{'med pct':>9}{'top-dec':>9}{'lift':>7}")
        rows = []
        for off, g in pos.groupby("office"):
            if len(g) < MIN_POS:
                continue
            share = g["top_decile"].mean()
            rows.append({"model": m, "office": off, "n_pos": len(g),
                         "train_pos": int(exposure.get(off, 0)),
                         "med_pct": float(g["pct"].median()),
                         "share_top_decile": share, "lift": share / 0.10})
        rows.sort(key=lambda r: -r["lift"])
        for r in rows:
            print(f"  {r['office'][:38]:<40}{r['n_pos']:>5}{r['train_pos']:>7}"
                  f"{r['med_pct']:>9.3f}{r['share_top_decile']:>9.3f}{r['lift']:>6.2f}x")
        all_rows += rows

        if len(rows) >= 5:
            x = np.array([r["train_pos"] for r in rows], float)
            y = np.array([r["lift"] for r in rows], float)
            rho, pv = stats.spearmanr(x, y)
            print(f"  Spearman(training positives from office, test lift) = "
                  f"{rho:+.3f}  p = {pv:.3f}  over {len(rows)} offices")
            per_model_corr.append({"model": m, "n_offices": len(rows), "rho": rho, "p": pv})

            zero = [r for r in rows if r["train_pos"] == 0]
            if zero:
                zl = float(np.mean([r["lift"] for r in zero]))
                nz = float(np.mean([r["lift"] for r in rows if r["train_pos"] > 0]))
                print(f"  offices with NO training exposure: {len(zero)} "
                      f"(mean lift {zl:.2f}x) vs {nz:.2f}x for the rest")

    out = Path(__file__).resolve().parent / "per_office_results.csv"
    pd.DataFrame(all_rows).to_csv(out, index=False)
    print(f"\nwrote {out.name}")

    if per_model_corr:
        print("\n=== R7 summary: does detection track where the training labels came from? ===")
        print(f"  {'model':<18}{'offices':>9}{'rho':>8}{'p':>8}")
        for c in per_model_corr:
            print(f"  {c['model']:<18}{c['n_offices']:>9}{c['rho']:>+8.3f}{c['p']:>8.3f}")
        rhos = [c["rho"] for c in per_model_corr]
        print(f"  median rho across models: {float(np.median(rhos)):+.3f}")
        print("  A strongly positive rho would mean the ranking works best exactly where the")
        print("  training labels came from, which is what R7 alleges. A rho near zero means")
        print("  per-office detection is unrelated to that office's training volume.")


if __name__ == "__main__":
    main()
