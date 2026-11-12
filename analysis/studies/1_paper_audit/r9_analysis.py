# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""R9: does the ranking have a price consequence? Decile analysis of the single-lot extract.

Consumes `firm_econ_single_lot.csv` from `firm_econ_cheap.py` and joins it to the committed v3.4
scores. Reports, by score decile:

  med_rel_won      median winning bid as a fraction of the buyer's own estimate
  share_above_90   share of firms whose median winning bid is >= 90% of the estimate
  win_rate, mean_bidders, share_single_bid
  buyer_hhi, top_buyer_share, n_buyers     - also the decile-1 concentration question

The price claim is the first two rows. A flat profile means the ranking carries no price
information and the paper should say so; a rising profile means the top decile wins at prices
closer to the ceiling, which is the economic consequence R9 asks for.

The decile-1 question from `C2` is answered in the same table: if decile 1 is concentrated on a
handful of buyers, its elevated shared-owner density has a sectoral explanation rather than a
coordination one. (The name-collision diagnosis in `C2` Result 3 already explains it; this is a
cross-check from an independent direction.)

Read-only, local. Needs the warehouse extract to exist first.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd

HERE = AMCU
EXTRACT = HERE / "firm_econ_single_lot.csv"
V34 = SCRATCH / "v34"
AMCU = HERE / "amcu_decisions_court.csv"
MODELS = ["M6_proxy_M2_identity", "M2_identity", "M1_screens", "M3b_no_identity",
          "M1_lr", "M0_activity"]
MIN_WON = 5          # a firm needs this many priced wins for its median to mean anything


def main() -> None:
    if not EXTRACT.exists():
        raise SystemExit(f"{EXTRACT.name} not found - run firm_econ_cheap.py first")
    e = pd.read_csv(EXTRACT, dtype={"edrpou": str})
    e["edrpou"] = e["edrpou"].str.strip()
    print(f"single-lot extract: {len(e):,} firms")
    print(f"  with >= {MIN_WON} priced wins : {int((e['n_won_priced'] >= MIN_WON).sum()):,}")
    print(f"  median winning bid / estimate, pooled : "
          f"{e.loc[e['n_won_priced'] >= MIN_WON, 'med_rel_won'].median():.4f}")

    amcu = pd.read_csv(AMCU, dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())

    rows = []
    for m in [x for x in MODELS if (V34 / f"{x}.parquet").exists()]:
        sc = pd.read_parquet(V34 / f"{m}.parquet")
        sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
        d = sc.merge(e, on="edrpou", how="inner")
        if len(d) < 5000:
            print(f"  {m}: only {len(d):,} firms join the extract - skipped")
            continue
        d["decile"] = pd.qcut(d["score"].rank(method="first"), 10, labels=False) + 1
        d["sanctioned"] = d["edrpou"].isin(sanctioned).astype(int)

        print(f"\n=== {m} ===  {len(d):,} firms in both the score file and the extract")
        print(f"  {'dec':>3}{'firms':>7}{'win%':>7}{'bidders':>8}{'single%':>8}"
              f"{'med rel won':>13}{'>=90%':>8}{'HHI':>7}{'topbuy':>8}{'buyers':>7}{'sanc%':>7}")
        for q in range(1, 11):
            g = d[d["decile"] == q]
            gp = g[g["n_won_priced"] >= MIN_WON]
            med = gp["med_rel_won"].median() if len(gp) else np.nan
            above = (gp["med_rel_won"] >= 0.90).mean() if len(gp) else np.nan
            print(f"  {q:>3}{len(g):>7,}{g['win_rate'].mean() * 100:>6.1f}%"
                  f"{g['mean_bidders'].mean():>8.2f}{g['share_single_bid'].mean() * 100:>7.1f}%"
                  f"{med:>13.4f}{above * 100:>7.1f}%{g['buyer_hhi'].mean():>7.3f}"
                  f"{g['top_buyer_share'].mean():>8.3f}{g['n_buyers'].mean():>7.1f}"
                  f"{g['sanctioned'].mean() * 100:>6.1f}%")
            rows.append({"model": m, "decile": q, "firms": len(g),
                         "n_priced": len(gp),
                         "med_rel_won": med, "share_ge_90": above,
                         "win_rate": g["win_rate"].mean(),
                         "mean_bidders": g["mean_bidders"].mean(),
                         "share_single_bid": g["share_single_bid"].mean(),
                         "buyer_hhi": g["buyer_hhi"].mean(),
                         "top_buyer_share": g["top_buyer_share"].mean(),
                         "n_buyers": g["n_buyers"].mean(),
                         "share_sanctioned": g["sanctioned"].mean()})

        from scipy import stats
        gg = pd.DataFrame([r for r in rows if r["model"] == m]).dropna(subset=["med_rel_won"])
        if len(gg) >= 8:
            rho, pv = stats.spearmanr(gg["decile"], gg["med_rel_won"])
            print(f"  Spearman(decile, median winning bid / estimate) = {rho:+.3f}  p = {pv:.3f}")
            rho2, pv2 = stats.spearmanr(gg["decile"], gg["buyer_hhi"])
            print(f"  Spearman(decile, buyer HHI)                     = {rho2:+.3f}  p = {pv2:.3f}")

        # sanctioned vs not, inside the top decile only - the sharper version of R9
        top = d[(d["decile"] == 10) & (d["n_won_priced"] >= MIN_WON)]
        a = top.loc[top["sanctioned"] == 1, "med_rel_won"].dropna()
        b = top.loc[top["sanctioned"] == 0, "med_rel_won"].dropna()
        if len(a) >= 20 and len(b) >= 20:
            u = stats.mannwhitneyu(a, b, alternative="two-sided")
            print(f"  top decile, sanctioned (n={len(a)}) median {a.median():.4f} vs "
                  f"never-sanctioned (n={len(b)}) median {b.median():.4f}, "
                  f"Mann-Whitney p = {u.pvalue:.4f}")

    out = HERE / "r9_results.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out.name}")
    print("\nReminder on interpretation: a winning bid near the buyer's estimate is weak price")
    print("competition, not proven overpayment, and the estimate is the buyer's own figure.")
    print("Budget minus award is neither savings nor theft.")


if __name__ == "__main__":
    main()
