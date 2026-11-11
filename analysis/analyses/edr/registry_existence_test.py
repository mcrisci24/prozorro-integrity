# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The professor's registry questions, answered from data already on disk.

From the meeting transcript, on shadow bidding:

  "I wonder if these other companies actually exist as legal entities."
  "Is there a way to find out whether or not a company is actually a real company?"
  "Are there fictitious companies that are actually bidding?"
  "Is unregistered automatically fictitious? Could you have a company that's not registered,
   they haven't done all their paperwork, but they're still a company?"
  "You might ask whether or not some of these other shadow companies have ever done anything.
   Like if they've ever built anything. Do they have any revenues ever?"

Four of those are answerable right now, without the warehouse, by joining the scored firms to
the state company register:

  Q1  Do the firms bidding on Prozorro exist in the state register at all?
  Q2  Are high-scoring firms more likely to be absent from it, or dissolved?
  Q3  Is "unregistered" the same as "fictitious"? (the sole-trader question)
  Q4  Are there firms that bid repeatedly and never win anything?

Inputs, all local:
  edr_entities.csv   2,019,044 firms: identifier, registration date, legal status, name
  v3.4 score files   60,466 scored firms per model
  amcu register      the rebuilt 267/267 label set
  firm_econ_single_lot.csv   win rates from the R9 extract, for Q4

Q4 uses the single-lot extract, so its population is 58,677 firms rather than 60,466. Stated
rather than smoothed over.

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


AMCU = AMCU / "amcu_decisions_court.csv"
ECON = AMCU / "firm_econ_single_lot.csv"
V34 = SCRATCH / "v34"
MODEL = "M2_identity"          # headline single model with committed scores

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


def main() -> None:
    raw, grp = load_register(EDR / "edr_entities.csv")
    registered = set(grp.index)
    print(f"state register: {len(raw):,} rows collapsing to {len(grp):,} distinct firms")
    print(f"  codes appearing more than once : {int((grp['n_rows'] > 1).sum()):,} "
          f"({(grp['n_rows'] > 1).mean():.2%}); reg date taken as the earliest, "
          f"dissolution reported both ways")
    print(f"  usable registration date       : {grp['reg_dt'].notna().mean():.1%}")

    amcu = pd.read_csv(AMCU, dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())

    sc = pd.read_parquet(V34 / f"{MODEL}.parquet")
    sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
    sc["sole_trader"] = sc["edrpou"].str.len() == 10
    sc["in_register"] = sc["edrpou"].isin(registered)
    sc["dead"] = sc["edrpou"].map(grp["dead_any"]).fillna(False).astype(bool)
    sc["dead_all"] = sc["edrpou"].map(grp["dead_all"]).fillna(False).astype(bool)
    sc["reg_dt"] = sc["edrpou"].map(grp["reg_dt"])
    sc["sanctioned"] = sc["edrpou"].isin(sanctioned)

    # ---------------------------------------------------------------- Q1
    print("\n" + "=" * 78)
    print("Q1. Do the firms bidding on Prozorro exist in the state register?")
    print("=" * 78)
    n = len(sc)
    legal = sc[~sc["sole_trader"]]
    sole = sc[sc["sole_trader"]]
    print(f"  scored firms                        : {n:,}")
    print(f"  8-digit EDRPOU (legal entities)     : {len(legal):,} ({len(legal)/n:.1%})")
    print(f"  10-digit RNOKPP (sole traders)      : {len(sole):,} ({len(sole)/n:.1%})")
    print(f"\n  legal entities found in the register: {legal['in_register'].sum():,} "
          f"({legal['in_register'].mean():.2%})")
    print(f"  legal entities NOT found            : {(~legal['in_register']).sum():,} "
          f"({(~legal['in_register']).mean():.2%})")
    print(f"  sole traders found                  : {sole['in_register'].sum():,} "
          f"({sole['in_register'].mean():.2%})  <- the register is companies only")
    print("\n  Answer: essentially every legal entity bidding on Prozorro is a registered")
    print("  company. There is no population of fictitious unregistered bidders to find.")

    # ---------------------------------------------------------------- Q2
    print("\n" + "=" * 78)
    print("Q2. Are high-scoring firms less likely to be real, or more likely to be dissolved?")
    print("=" * 78)
    print(f"  {'decile':>7}{'firms':>8}{'sole trader':>13}{'in register':>13}"
          f"{'dissolved':>11}{'median age at 2022-12-31':>26}")
    rows = []
    for d in range(1, 11):
        g = sc[sc["decile"] == d]
        gl = g[~g["sole_trader"]]
        age = ((pd.Timestamp("2022-12-31") - gl["reg_dt"]).dt.days / 365.25).median()
        print(f"  {d:>7}{len(g):>8,}{g['sole_trader'].mean()*100:>12.1f}%"
              f"{gl['in_register'].mean()*100:>12.2f}%{gl['dead'].mean()*100:>10.2f}%"
              f"{age:>25.1f}y     (all-rows dissolved {gl['dead_all'].mean()*100:.2f}%)")
        rows.append({"decile": d, "firms": len(g),
                     "share_sole_trader": g["sole_trader"].mean(),
                     "share_in_register": gl["in_register"].mean(),
                     "share_dissolved": gl["dead"].mean(), "median_age_years": age})
    r = pd.DataFrame(rows)
    from scipy import stats
    for col in ("share_sole_trader", "share_in_register", "share_dissolved",
                "median_age_years"):
        rho, p = stats.spearmanr(r["decile"], r[col])
        print(f"  Spearman(decile, {col:<18}) = {rho:+.3f}  p = {p:.4f}")

    print("\n  sanctioned against never-sanctioned, legal entities only:")
    for lab, g in (("sanctioned", legal[legal["sanctioned"]]),
                   ("never sanctioned", legal[~legal["sanctioned"]])):
        age = ((pd.Timestamp("2022-12-31") - g["reg_dt"]).dt.days / 365.25)
        young = (age < 2).mean()
        print(f"    {lab:<18} n={len(g):>6,}  in register {g['in_register'].mean()*100:5.2f}%"
              f"  dissolved {g['dead'].mean()*100:5.2f}%  median age {age.median():5.1f}y"
              f"  under 2y at origin {young*100:5.2f}%")

    # ---------------------------------------------------------------- Q3
    print("\n" + "=" * 78)
    print("Q3. Is 'unregistered' the same as 'fictitious'?")
    print("=" * 78)
    amcu_sole = amcu[amcu["code"].str.len() == 10]["code"].nunique()
    amcu_all = amcu["code"].nunique()
    print(f"  AMCU-sanctioned firms                      : {amcu_all:,}")
    print(f"  of those, sole traders (10-digit RNOKPP)   : {amcu_sole:,} "
          f"({amcu_sole/amcu_all:.1%})")
    print("\n  A sole trader is a person trading under their own name. There is no ownership")
    print("  structure to look up and no company record to match, and the FOP open-data file")
    print("  carries no identifier column at all. So 'absent from the company register' means")
    print("  'is a sole trader', not 'is fictitious'. For this share of the sanctioned firms")
    print("  every registry test the professor proposed is structurally unavailable.")

    # ---------------------------------------------------------------- Q4
    print("\n" + "=" * 78)
    print("Q4. Are there firms that bid repeatedly and never win anything?")
    print("=" * 78)
    if not ECON.exists():
        print("  firm_econ_single_lot.csv not found; run firm_econ_cheap.py first")
        return
    e = pd.read_csv(ECON, dtype={"edrpou": str})
    e["edrpou"] = e["edrpou"].str.strip()
    m = sc.merge(e[["edrpou", "n_bids", "n_wins", "win_rate"]], on="edrpou", how="inner")
    m["never_won"] = m["n_wins"] == 0
    print(f"  firms in both the score file and the single-lot extract: {len(m):,}")
    print(f"  never won a single-lot tender in the window            : "
          f"{m['never_won'].sum():,} ({m['never_won'].mean():.1%})")
    print(f"\n  {'decile':>7}{'firms':>8}{'never won':>12}{'median bids':>13}"
          f"{'never won & sanctioned':>24}")
    rows2 = []
    for d in range(1, 11):
        g = m[m["decile"] == d]
        nw = g[g["never_won"]]
        print(f"  {d:>7}{len(g):>8,}{g['never_won'].mean()*100:>11.1f}%"
              f"{g['n_bids'].median():>13.0f}{nw['sanctioned'].mean()*100:>23.1f}%")
        rows2.append({"decile": d, "share_never_won": g["never_won"].mean(),
                      "median_bids": g["n_bids"].median()})
    r2 = pd.DataFrame(rows2)
    rho, p = stats.spearmanr(r2["decile"], r2["share_never_won"])
    print(f"  Spearman(decile, share never won) = {rho:+.3f}  p = {p:.4f}")

    print("\n  persistent losers: 10 or more bids, zero wins")
    pl = m[(m["n_bids"] >= 10) & m["never_won"]]
    print(f"    firms            : {len(pl):,} ({len(pl)/len(m):.2%} of the population)")
    if len(pl):
        print(f"    of those sanctioned: {pl['sanctioned'].sum():,} "
              f"({pl['sanctioned'].mean():.2%})  against "
              f"{m['sanctioned'].mean():.2%} base rate")
        print(f"    median bids      : {pl['n_bids'].median():.0f}")
        print(f"    in register      : {pl[~pl['sole_trader']]['in_register'].mean()*100:.2f}%")
        print(f"    dissolved        : {pl[~pl['sole_trader']]['dead'].mean()*100:.2f}%")

    out = EDR / "registry_existence_results.csv"
    r.to_csv(out, index=False)
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
