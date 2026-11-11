# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Q5, in full: is registering shortly before bidding a red flag?

The professor's question, from the meeting:

  "If a company registered two months before the contract, or a month before, or a week
   before, we could see that, and that would indicate more likelihood of shadowing."

The first cut in `registry_existence_test.py` compared registration date against a fixed date
(the test origin) and found sanctioned firms are about 1.6x more likely to be under two years
old. That is the weak version. The question as asked is about the gap between **registering**
and **starting to bid**, because a firm registered in 2015 that first bids in 2022 is a
different animal from one that registers and bids in the same month.

This joins:
  edr_entities.csv         registration date, 2,019,044 firms, 99.3% populated
  firm_entry_dates.csv     first and last in-scope lot-bid per firm (warehouse)
  amcu_decisions_court.csv the sanction labels
  v3.4 score files         model ranking

and measures `days_to_first_bid = first_bid - reg_date` for every scored legal entity.

Four tests:
  T1  distribution of the gap, sanctioned against never-sanctioned
  T2  the gap by model score decile
  T3  the red-flag rate at the thresholds the professor named: one week, one month, two months,
      six months, one year
  T4  whether the flag adds anything to the model, or just restates it

A firm whose first in-scope bid is also its first bid ever is the clean case. The window opens
2019-12-31, so a firm registered before then has a left-censored gap: we see its first bid in
the window, not necessarily its first bid ever. T1 to T3 are therefore also reported on the
subset registered after the window opens, where the gap is exact.

Read-only, local.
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


AMCU = AMCU / "amcu_decisions_court.csv"
ENTRY = AMCU / "firm_entry_dates.csv"
V34 = SCRATCH / "v34"
MODEL = "M2_identity"
WINDOW_OPEN = pd.Timestamp("2019-12-31")
THRESHOLDS = [(7, "1 week"), (30, "1 month"), (60, "2 months"),
              (182, "6 months"), (365, "1 year"), (730, "2 years")]


DEAD = ("припинено", "скасовано", "в стані припинення")


def load_register(path):
    """One row per EDRPOU, with the duplication rule stated rather than silently resolved.

    24,928 of 1,992,471 codes (1.25%) appear more than once in the open-data release, up to 11
    times. 19,814 of those disagree on legal status and 8,515 on registration date, because the
    file carries one row per registration event rather than per firm. Rule applied here:

      reg_dt      MINIMUM, the original registration, which is what "when was this company
                  created" means
      dissolved   reported two ways, `dead_any` (any row says terminated, cancelled or in
                  liquidation) and `dead_all` (every row does), so the ambiguity is visible
                  instead of being resolved by whichever row pandas happened to keep
    """
    import pandas as pd
    e = pd.read_csv(path, dtype=str)
    e["edrpou"] = e["edrpou"].str.strip()
    e["reg_dt"] = pd.to_datetime(e["reg_date"], errors="coerce")
    e.loc[(e["reg_dt"] < "1991-01-01") | (e["reg_dt"] > "2026-12-31"), "reg_dt"] = pd.NaT
    e["is_dead"] = e["stan"].fillna("").str.startswith(DEAD)
    g = e.groupby("edrpou").agg(reg_dt=("reg_dt", "min"),
                                dead_any=("is_dead", "max"),
                                dead_all=("is_dead", "min"),
                                n_rows=("is_dead", "size"))
    return e, g


def pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def main() -> None:
    if not ENTRY.exists():
        raise SystemExit(f"{ENTRY.name} not found. Run data/amcu/firm_entry_and_rings.py first.")

    raw, grp = load_register(EDR / "edr_entities.csv")
    print(f"state register: {len(raw):,} rows collapsing to {len(grp):,} distinct firms "
          f"({(grp['n_rows'] > 1).sum():,} codes appear more than once)")
    reg = grp["reg_dt"]

    e = pd.read_csv(ENTRY, dtype={"edrpou": str})
    e["edrpou"] = e["edrpou"].str.strip()
    e["first_bid"] = pd.to_datetime(e["first_bid"], errors="coerce")
    print(f"firms with an in-scope first bid : {len(e):,}")

    amcu = pd.read_csv(AMCU, dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())

    sc = pd.read_parquet(V34 / f"{MODEL}.parquet")
    sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1

    d = sc.merge(e[["edrpou", "first_bid", "n_lotbids"]], on="edrpou", how="inner")
    d["sole_trader"] = d["edrpou"].str.len() == 10
    d["reg_dt"] = d["edrpou"].map(reg)
    d["sanctioned"] = d["edrpou"].isin(sanctioned)
    d["gap"] = (d["first_bid"] - d["reg_dt"]).dt.days

    legal = d[~d["sole_trader"] & d["gap"].notna()].copy()
    neg = int((legal["gap"] < 0).sum())
    legal = legal[legal["gap"] >= 0]
    print(f"scored firms joined to an entry date : {len(d):,}")
    print(f"  sole traders, no registration record : {int(d['sole_trader'].sum()):,}")
    print(f"  legal entities with both dates       : {len(legal):,}")
    print(f"  dropped, first bid before registration: {neg:,} "
          f"(identifier reuse or a dirty date)")

    exact = legal[legal["reg_dt"] > WINDOW_OPEN]
    print(f"  of those, registered after the window opened (gap is exact): {len(exact):,}")

    # ---------------------------------------------------------------- T1
    print("\n" + "=" * 78)
    print("T1. Days from registration to first bid, sanctioned against never sanctioned")
    print("=" * 78)
    for label, sub in (("all legal entities", legal), ("registered after 2019-12-31", exact)):
        a = sub.loc[sub["sanctioned"], "gap"]
        b = sub.loc[~sub["sanctioned"], "gap"]
        if len(a) < 20:
            print(f"  {label}: only {len(a)} sanctioned firms, too thin to report")
            continue
        u = stats.mannwhitneyu(a, b, alternative="two-sided")
        print(f"\n  {label}  (sanctioned n={len(a):,}, never n={len(b):,})")
        print(f"    {'percentile':>12}{'sanctioned':>14}{'never sanctioned':>20}")
        for q in (0.10, 0.25, 0.50, 0.75):
            print(f"    {'p' + str(int(q * 100)):>12}{a.quantile(q):>13.0f}d"
                  f"{b.quantile(q):>19.0f}d")
        print(f"    Mann-Whitney p = {u.pvalue:.4g}")

    # ---------------------------------------------------------------- T2
    print("\n" + "=" * 78)
    print("T2. Gap by model score decile")
    print("=" * 78)
    print(f"  {'decile':>7}{'firms':>8}{'median gap':>13}{'under 1y':>10}{'under 2m':>10}"
          f"{'sanctioned':>12}")
    rows = []
    for q in range(1, 11):
        g = legal[legal["decile"] == q]
        if not len(g):
            continue
        print(f"  {q:>7}{len(g):>8,}{g['gap'].median():>11.0f}d"
              f"{(g['gap'] < 365).mean() * 100:>9.1f}%{(g['gap'] < 60).mean() * 100:>9.2f}%"
              f"{g['sanctioned'].mean() * 100:>11.2f}%")
        rows.append({"decile": q, "median_gap": g["gap"].median(),
                     "under_1y": (g["gap"] < 365).mean(),
                     "under_2m": (g["gap"] < 60).mean()})
    r = pd.DataFrame(rows)
    for col in ("median_gap", "under_1y", "under_2m"):
        rho, p = stats.spearmanr(r["decile"], r[col])
        print(f"  Spearman(decile, {col:<10}) = {rho:+.3f}  p = {p:.4f}")

    # ---------------------------------------------------------------- T3
    print("\n" + "=" * 78)
    print("T3. The red-flag rate at the thresholds the professor named")
    print("=" * 78)
    print(f"  {'threshold':>12}{'sanctioned':>13}{'never':>10}{'ratio':>8}{'n flagged':>11}"
          f"{'precision':>11}{'p':>10}")
    out = []
    for days, name in THRESHOLDS:
        flag = legal["gap"] < days
        a = legal.loc[legal["sanctioned"], "gap"].lt(days).mean()
        b = legal.loc[~legal["sanctioned"], "gap"].lt(days).mean()
        n_flag = int(flag.sum())
        prec = legal.loc[flag, "sanctioned"].mean() if n_flag else np.nan
        tab = pd.crosstab(flag, legal["sanctioned"])
        p = (stats.fisher_exact(tab.values)[1] if tab.shape == (2, 2) else np.nan)
        print(f"  {name:>12}{pct(a):>13}{pct(b):>10}"
              f"{(a / b if b else np.nan):>7.2f}x{n_flag:>11,}{pct(prec):>11}{p:>10.3g}")
        out.append({"threshold_days": days, "label": name, "rate_sanctioned": a,
                    "rate_never": b, "ratio": a / b if b else np.nan,
                    "n_flagged": n_flag, "precision": prec, "p": p})
    base = legal["sanctioned"].mean()
    print(f"\n  base rate among these firms: {pct(base)}")
    print("  precision is the share of flagged firms that are sanctioned; compare it to the")
    print("  base rate to read the lift of the rule on its own.")

    # ---------------------------------------------------------------- T4
    print("\n" + "=" * 78)
    print("T4. Does the flag add anything the model does not already have?")
    print("=" * 78)
    best = max(out, key=lambda o: (o["ratio"] if np.isfinite(o["ratio"]) else 0))
    flag = legal["gap"] < best["threshold_days"]
    print(f"  using the strongest threshold, {best['label']}")
    top = legal["decile"] == 10
    print(f"    flagged and in the model's top decile : "
          f"{int((flag & top).sum()):,}")
    print(f"    flagged, NOT in the top decile        : {int((flag & ~top).sum()):,}")
    if int((flag & ~top).sum()):
        print(f"      of those, sanctioned                : "
              f"{pct(legal.loc[flag & ~top, 'sanctioned'].mean())} against a "
              f"{pct(base)} base rate")
    print(f"    top decile, not flagged               : {int((~flag & top).sum()):,}")
    rho, p = stats.pointbiserialr(flag.astype(int), legal["score"])
    print(f"    correlation between the flag and the model score: r = {rho:+.4f}, p = {p:.3g}")

    res = pd.DataFrame(out)
    res.to_csv(EDR / "registration_timing_results.csv", index=False)
    legal[["edrpou", "decile", "score", "reg_dt", "first_bid", "gap", "n_lotbids",
           "sanctioned"]].to_csv(EDR / "registration_gaps.csv", index=False)
    print(f"\nwrote registration_timing_results.csv and registration_gaps.csv")
    print("\nCaveat: the window opens 2019-12-31, so for a firm registered before then the")
    print("gap is left-censored, we see its first bid in the window rather than its first bid")
    print("ever. The 'registered after 2019-12-31' rows in T1 are the uncensored comparison.")


if __name__ == "__main__":
    main()
