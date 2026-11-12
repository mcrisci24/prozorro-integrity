# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Are commonly-owned pairs staging the bidding, or does everyone look like this?

`cover_bidding.py` returned the per-lot win split for all 150,994 recurring pairs. The
headline from it is a warning, not a finding: among pairs that won three or more of their
shared lots between them, 35.9% are fully one-sided, meaning one firm took every single
one. One-sidedness is ordinary. Markets have strong firms and weak firms.

So the question is not whether the 188 shared-owner pairs look one-sided. It is whether
they look MORE one-sided than comparable pairs that do not share an owner. This script
runs that comparison three ways:

  1. raw, against every other pair
  2. matched on how many lots the pair met on, because pairs that meet more often have
     more chances to produce a lopsided record
  3. matched on the size gap between the two firms, because a large firm paired with a
     small one will beat it whether or not they are connected, and 49 of the 188 span
     two or more size tiers

Three measures are compared: the share of pairs that are fully one-sided, the share of
their shared lots that had exactly two bidders, and the median ratio between the two
firms' bid amounts.

Read-only, local.
"""
# THE PROXY-COMPETITION TEST: is this real competition or theatre?
#
# Mark's question was whether firms set up competing companies that LOOK like
# competition in order to avoid being caught. This compares pairs that share an
# owner against pairs that do not, on three behaviours that would distinguish the
# two if the theatre explanation were right:
#
#   one_sided    does one firm take every single win? 56.4% of commonly-owned pairs
#                against 35.9% of others
#   share_two    how often are they the only two bidders? median 60% against 15.4%
#   asym         how lopsided the win split is
#
# WHAT THIS IS NOT. One firm always winning is the opposite of bid ROTATION, where
# firms take turns. We checked: commonly-owned pairs are LESS likely to alternate
# (23.1% balanced vs 39.1%). So if something is going on here it looks like cover
# bidding, where the loser exists to make the auction look contested, not rotation.
#
# AND THE HONEST CAVEAT: n=117 commonly-owned pairs. Niche markets genuinely have
# two or three capable suppliers, which explains "only two bidders" without anyone
# staging anything. What it does not explain is why one of them wins every time at
# a rate well above comparable pairs. Treat this as a strong screen result, not a
# population estimate.

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = AMCU
MIN_WON = 3          # a pair needs to have won a few lots before a split means anything


def tier(wv: float, nb: int) -> int:
    if wv >= 14_500_000 or nb >= 61:
        return 4
    if wv >= 4_000_000 or nb >= 24:
        return 3
    if wv >= 97_000 or nb >= 5:
        return 2
    return 1


def main() -> None:
    c = pd.read_csv(HERE / "cover_bidding_pairs.csv",
                    dtype={"firm_a": str, "firm_b": str})
    c["firm_a"] = c["firm_a"].str.strip()
    c["firm_b"] = c["firm_b"].str.strip()
    c["wins_pair"] = c["wins_a"] + c["wins_b"]
    c["asym"] = ((c[["wins_a", "wins_b"]].max(axis=1) - c[["wins_a", "wins_b"]].min(axis=1))
                 / c["wins_pair"].replace(0, np.nan))
    c["one_sided"] = c["asym"] == 1
    c["share_two"] = c["n_lots_just_two"] / c["n_shared"]
    print(f"all recurring pairs: {len(c):,}")

    owned = pd.read_csv(HERE / "cobid_pairs_cap10_DETAIL.csv", dtype=str)
    key = set(zip(owned["edrpou_a"], owned["edrpou_b"])) | \
          set(zip(owned["edrpou_b"], owned["edrpou_a"]))
    c["shared_owner"] = [(a, b) in key for a, b in zip(c["firm_a"], c["firm_b"])]
    print(f"of which share a rare owner: {int(c['shared_owner'].sum()):,} "
          f"(expected 188, matched by EDRPOU pair)")

    econ = pd.read_csv(HERE / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    econ["edrpou"] = econ["edrpou"].str.strip()
    econ = econ[econ["edrpou"].notna() & (econ["edrpou"] != "")].drop_duplicates("edrpou")
    econ["tier"] = [tier(float(w) if w == w else 0.0, int(n) if n == n else 0)
                    for w, n in zip(econ["won_value"], econ["n_bids"])]
    tmap = dict(zip(econ["edrpou"], econ["tier"]))
    c["tier_a"] = c["firm_a"].map(tmap)
    c["tier_b"] = c["firm_b"].map(tmap)
    c["size_gap"] = (c["tier_a"] - c["tier_b"]).abs()

    w = c[c["wins_pair"] >= MIN_WON].copy()
    g, o = w[w["shared_owner"]], w[~w["shared_owner"]]
    print(f"\npairs that won {MIN_WON}+ of their shared lots: {len(w):,} "
          f"({len(g)} share an owner, {len(o):,} do not)")

    def compare(a, b, label):
        if len(a) < 5:
            print(f"  {label:<34} too few pairs ({len(a)}) to compare")
            return
        ka, kb = int(a["one_sided"].sum()), int(b["one_sided"].sum())
        pa, pb = ka / len(a), kb / len(b)
        odds, p = stats.fisher_exact([[ka, len(a) - ka], [kb, len(b) - kb]])
        print(f"  {label:<34}{pa:>8.1%}{pb:>10.1%}{pa / pb if pb else float('nan'):>8.2f}x"
              f"{p:>11.3g}   n={len(a):,}")

    print(f"\nFULLY ONE-SIDED, one firm took every lot the pair won")
    print(f"  {'comparison':<34}{'owned':>8}{'other':>10}{'ratio':>8}{'p':>11}")
    compare(g, o, "raw, against all other pairs")

    # Matched on how often they met.
    for lo, hi, lab in ((3, 5, "met on 3 to 5 lots"), (6, 12, "met on 6 to 12 lots"),
                        (13, 10**9, "met on 13+ lots")):
        m = (w["n_shared"] >= lo) & (w["n_shared"] <= hi)
        compare(w[m & w["shared_owner"]], w[m & ~w["shared_owner"]], "  " + lab)

    # Matched on the size gap, the confound that matters most.
    for gap, lab in ((0, "same size tier"), (1, "one tier apart"), (2, "two+ tiers apart")):
        m = (w["size_gap"] == gap) if gap < 2 else (w["size_gap"] >= 2)
        compare(w[m & w["shared_owner"]], w[m & ~w["shared_owner"]], "  " + lab)

    print(f"\nTHIN LOTS, share of the pair's shared lots that had exactly two bidders")
    print(f"  shared owner : mean {g['share_two'].mean():.3f}  "
          f"median {g['share_two'].median():.3f}")
    print(f"  everyone else: mean {o['share_two'].mean():.3f}  "
          f"median {o['share_two'].median():.3f}")
    u = stats.mannwhitneyu(g["share_two"].dropna(), o["share_two"].dropna())
    print(f"  Mann-Whitney p = {u.pvalue:.3g}")

    print(f"\nPRICE GAP, median ratio between the two firms' bid amounts")
    ga, oa = g["med_amount_ratio"].dropna(), o["med_amount_ratio"].dropna()
    print(f"  shared owner : median {ga.median():.3f}  n={len(ga):,}")
    print(f"  everyone else: median {oa.median():.3f}  n={len(oa):,}")
    if len(ga) >= 5:
        u2 = stats.mannwhitneyu(ga, oa)
        print(f"  Mann-Whitney p = {u2.pvalue:.3g}")

    out = w[["firm_a", "firm_b", "n_shared", "wins_a", "wins_b", "wins_other",
             "asym", "one_sided", "share_two", "med_amount_ratio", "mean_bidders",
             "size_gap", "shared_owner"]]
    out.to_csv(HERE / "cover_bidding_compare.csv", index=False)
    print("\nwrote cover_bidding_compare.csv")


if __name__ == "__main__":
    main()
