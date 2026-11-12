# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""R8: the DASU check measures who gets monitored, not who violates. Now with a number.

The paper's referee judged its only independent validation - DASU audit monitorings by score
decile - to measure monitoring selection rather than violations, and instructed that "independent
check" be removed from the heading. `T7_dasu_by_decile.csv` contains everything needed to settle
that, and the decisive quantity is not in the table.

The table reports

    monitored_rate  = monitored  / tenders
    violation_rate  = violations / tenders

Both have `tenders` in the denominator, and `tenders` is itself a function of the score: a
top-decile firm bids on far more tenders than a bottom-decile firm, so both rates inherit the
activity gradient the models are built on. What tests whether DASU finds more wrongdoing among
high-scoring firms is the CONDITIONAL rate,

    violations / monitored

- the share of audits that found something, given that an audit happened. If that is flat or
falls across deciles, the gradient in the published columns is monitoring selection and nothing
else.

Read-only, local, no warehouse.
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
T7 = REPO / "papers" / "cartel-screening" / "results" / "tables" / "T7_dasu_by_decile.csv"


def main() -> None:
    d = pd.read_csv(T7)
    d = d[d["monitored"].notna() & (d["monitored"] > 0)].copy()
    d["cond_violation_rate"] = d["violations"] / d["monitored"]
    d["tenders_per_firm"] = d["tenders"] / d["firms"]
    print(f"T7_dasu_by_decile.csv: {len(d)} rows, {d['model'].nunique()} models, "
          f"{d['fold'].nunique()} folds")

    print("\n=== pooled over models and folds ===")
    g = (d.groupby("decile")
          .agg(tenders=("tenders", "sum"), monitored=("monitored", "sum"),
               violations=("violations", "sum"), firms=("firms", "sum"))
          .reset_index())
    g["tenders_per_firm"] = g["tenders"] / g["firms"]
    g["monitored_rate"] = g["monitored"] / g["tenders"]
    g["violation_rate"] = g["violations"] / g["tenders"]
    g["cond_violation_rate"] = g["violations"] / g["monitored"]
    print(f"  {'dec':>3}{'tenders/firm':>14}{'monitored%':>12}{'violation%':>12}"
          f"{'violations/monitored':>22}")
    for _, r in g.iterrows():
        print(f"  {int(r['decile']):>3}{r['tenders_per_firm']:>14.1f}"
              f"{r['monitored_rate'] * 100:>11.3f}%{r['violation_rate'] * 100:>11.3f}%"
              f"{r['cond_violation_rate'] * 100:>21.1f}%")

    d1, d10 = g.iloc[0], g.iloc[-1]
    print("\n=== decile 10 against decile 1 ===")
    print(f"  tenders per firm      {d1['tenders_per_firm']:>8.1f} -> "
          f"{d10['tenders_per_firm']:>8.1f}   "
          f"{d10['tenders_per_firm'] / d1['tenders_per_firm']:>5.1f}x")
    print(f"  monitored rate        {d1['monitored_rate'] * 100:>7.3f}% -> "
          f"{d10['monitored_rate'] * 100:>7.3f}%   "
          f"{d10['monitored_rate'] / d1['monitored_rate']:>5.2f}x")
    print(f"  violation rate        {d1['violation_rate'] * 100:>7.3f}% -> "
          f"{d10['violation_rate'] * 100:>7.3f}%   "
          f"{d10['violation_rate'] / d1['violation_rate']:>5.2f}x")
    print(f"  violations/monitored  {d1['cond_violation_rate'] * 100:>7.1f}% -> "
          f"{d10['cond_violation_rate'] * 100:>7.1f}%   "
          f"{d10['cond_violation_rate'] / d1['cond_violation_rate']:>5.2f}x")

    from scipy import stats
    print("\n=== per model: is the conditional rate increasing in the score? ===")
    print(f"  {'fold':<4}{'model':<18}{'rho(dec, viol/mon)':>20}{'p':>8}"
          f"{'d1':>8}{'d10':>8}")
    rows = []
    for (fold, model), gg in d.groupby(["fold", "model"]):
        gg = gg.sort_values("decile")
        if len(gg) < 8:
            continue
        rho, pv = stats.spearmanr(gg["decile"], gg["cond_violation_rate"])
        a = float(gg[gg["decile"] == 1]["cond_violation_rate"].iloc[0])
        b = float(gg[gg["decile"] == 10]["cond_violation_rate"].iloc[0])
        rows.append({"fold": fold, "model": model, "rho": rho, "p": pv, "d1": a, "d10": b})
    for r in sorted(rows, key=lambda x: (x["fold"], x["rho"])):
        print(f"  {r['fold']:<4}{r['model']:<18}{r['rho']:>+20.3f}{r['p']:>8.3f}"
              f"{r['d1'] * 100:>7.1f}%{r['d10'] * 100:>7.1f}%")

    neg = sum(1 for r in rows if r["rho"] < 0)
    print(f"\n  negative rho in {neg} of {len(rows)} fold-model combinations")
    print(f"  median rho : {np.median([r['rho'] for r in rows]):+.3f}")
    print(f"  mean decile-1 conditional rate  : "
          f"{np.mean([r['d1'] for r in rows]) * 100:.1f}%")
    print(f"  mean decile-10 conditional rate : "
          f"{np.mean([r['d10'] for r in rows]) * 100:.1f}%")

    # and the same test on the published columns, for contrast
    print("\n=== for contrast, the published columns, pooled ===")
    for col in ("monitored_rate", "violation_rate"):
        rho, pv = stats.spearmanr(g["decile"], g[col])
        print(f"  Spearman(decile, {col:<15}) = {rho:+.3f}  p = {pv:.4f}")
    rho, pv = stats.spearmanr(g["decile"], g["cond_violation_rate"])
    print(f"  Spearman(decile, violations/monitored) = {rho:+.3f}  p = {pv:.4f}")
    rho, pv = stats.spearmanr(g["decile"], g["tenders_per_firm"])
    print(f"  Spearman(decile, tenders per firm    ) = {rho:+.3f}  p = {pv:.4f}")

    out = Path(__file__).resolve().parent / "dasu_conditional.csv"
    d.to_csv(out, index=False)
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
