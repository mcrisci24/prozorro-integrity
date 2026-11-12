# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Q7: do firms that repeatedly bid on the same lots share owners more than chance?

The warehouse half is done: `cobid_rings.csv` holds every pair of in-scope firms that
appeared as bidders on 3 or more of the same lots (150,994 pairs out of 775,076 pairs
sharing any lot). This stage joins those pairs to the EDR owner register and asks whether
a shared owner is more common inside a recurring pair than between two firms picked at
random from the same population.

Two controls, because the obvious one is not good enough:
  A. random pairs drawn from all 60,998 firms that cleared the screen window.
  B. random RE-PAIRING of the firms that actually appear in the rings file. Ring firms are
     the busier firms, and busier firms have more owner records, so control A would credit
     the rings with an activity effect. Control B holds the firm population fixed and only
     breaks the co-bidding structure.

Name collisions are the known trap here (C2 Result 3): common Ukrainian names attach to
hundreds of firms nationally and manufacture overlap. Every number is therefore reported
at three national-frequency caps on the owner name.

Read-only, local. Inputs: data/edr/edr_owners.csv, data/amcu/cobid_rings.csv,
data/amcu/firm_entry_dates.csv.
"""
# THE 24x RESULT. This is the script behind the project's strongest finding.
#
# THE QUESTION: firms that repeatedly bid against each other share an owner more
# often than you would expect. But "than you would expect" is doing all the work in
# that sentence, and a number without a control is worthless. Two Ukrainian firms
# might share an owner at some high background rate for ordinary reasons.
#
# SO THERE ARE TWO CONTROLS, not one, because each answers a different objection:
#
#   Control A  pair firms at random from the whole bidding population. Answers:
#              "is sharing an owner just common?" It is not.
#
#   Control B  re-pair the SAME firms that appear in real co-bidding pairs, but
#              shuffled so nobody is matched with their actual partner. Answers the
#              harder objection: "maybe the firms that co-bid a lot are unusual in
#              ways that make shared ownership likely regardless of who they meet."
#              Control B holds the population fixed and varies only the pairing.
#
# Control B is the one that matters. A result that survives it cannot be explained
# by the kind of firm involved, only by which specific firms met which.
#
# The name cap (C9b) applies throughout: an owner name on more than 10 companies
# nationally is a common name and is excluded before any of this runs.

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = AMCU
EDR = EDR
CAPS = [("no cap", None), ("<= 50 firms", 50), ("<= 10 firms", 10)]
SEED = 20261014


def shared_rate(pairs: np.ndarray, owners: dict) -> tuple[int, int]:
    hit = 0
    n = 0
    for a, b in pairs:
        sa = owners.get(a)
        sb = owners.get(b)
        if not sa or not sb:
            continue
        n += 1
        if not sa.isdisjoint(sb):
            hit += 1
    return hit, n


def main() -> None:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    print(f"owner register: {len(own):,} rows, {own['edrpou'].nunique():,} firms, "
          f"{nat.size:,} distinct party names")

    rings = pd.read_csv(HERE / "cobid_rings.csv", dtype={"firm_a": str, "firm_b": str})
    rings["firm_a"] = rings["firm_a"].str.strip()
    rings["firm_b"] = rings["firm_b"].str.strip()
    rings["n_shared_lots"] = pd.to_numeric(rings["n_shared_lots"], errors="coerce")
    ring_pairs = rings[["firm_a", "firm_b"]].to_numpy()
    ring_firms = pd.unique(np.concatenate([rings["firm_a"].values, rings["firm_b"].values]))
    print(f"rings: {len(rings):,} pairs over {len(ring_firms):,} distinct firms, "
          f"shared lots median {rings['n_shared_lots'].median():.0f} "
          f"max {rings['n_shared_lots'].max():.0f}")

    pop = pd.read_csv(HERE / "firm_entry_dates.csv", dtype=str)
    popcol = "edrpou" if "edrpou" in pop.columns else pop.columns[0]
    all_firms = pop[popcol].str.strip().dropna().unique()
    print(f"screen population: {len(all_firms):,} firms")

    seen = set(map(tuple, ring_pairs))
    rng = np.random.default_rng(SEED)

    def random_pairs(universe: np.ndarray, k: int) -> np.ndarray:
        out = []
        while len(out) < k:
            a = rng.choice(universe, k)
            b = rng.choice(universe, k)
            for x, y in zip(a, b):
                if x == y:
                    continue
                if (x, y) in seen or (y, x) in seen:
                    continue
                out.append((x, y))
                if len(out) == k:
                    break
        return np.array(out, dtype=object)

    ctrl_a = random_pairs(all_firms, len(ring_pairs))
    ctrl_b = random_pairs(ring_firms, len(ring_pairs))

    buckets = [("3 lots", 3, 3), ("4-5 lots", 4, 5), ("6-9 lots", 6, 9), ("10+ lots", 10, 10**9)]
    rows = []
    for label, cap in CAPS:
        sub = own if cap is None else own[own["party_norm"].map(nat) <= cap]
        owners = sub.groupby("edrpou")["party_norm"].apply(frozenset).to_dict()
        print(f"\n=== national cap {label} : {len(sub):,} owner rows, "
              f"{len(owners):,} firms with an owner ===")

        rh, rn = shared_rate(ring_pairs, owners)
        ah, an = shared_rate(ctrl_a, owners)
        bh, bn = shared_rate(ctrl_b, owners)
        rr = (rh / rn) if rn else float("nan")
        ra = (ah / an) if an else float("nan")
        rb = (bh / bn) if bn else float("nan")
        oa = stats.fisher_exact([[rh, rn - rh], [ah, an - ah]])
        ob = stats.fisher_exact([[rh, rn - rh], [bh, bn - bh]])
        print(f"  {'set':<34}{'pairs usable':>14}{'shared owner':>14}{'rate':>9}")
        print(f"  {'recurring co-bidders (3+ lots)':<34}{rn:>14,}{rh:>14,}{rr:>8.3%}")
        print(f"  {'control A: random, all firms':<34}{an:>14,}{ah:>14,}{ra:>8.3%}")
        print(f"  {'control B: random, ring firms':<34}{bn:>14,}{bh:>14,}{rb:>8.3%}")
        print(f"  vs A  ratio {rr / ra if ra else float('nan'):>6.2f}x  "
              f"OR {oa[0]:.2f}  p = {oa[1]:.3g}")
        print(f"  vs B  ratio {rr / rb if rb else float('nan'):>6.2f}x  "
              f"OR {ob[0]:.2f}  p = {ob[1]:.3g}")
        rows.append({"cap": label, "ring_n": rn, "ring_hit": rh, "ring_rate": rr,
                     "ctrlA_n": an, "ctrlA_hit": ah, "ctrlA_rate": ra,
                     "ctrlB_n": bn, "ctrlB_hit": bh, "ctrlB_rate": rb,
                     "ratio_vs_A": rr / ra if ra else np.nan,
                     "or_vs_A": oa[0], "p_vs_A": oa[1],
                     "ratio_vs_B": rr / rb if rb else np.nan,
                     "or_vs_B": ob[0], "p_vs_B": ob[1]})

        print(f"  dose response, shared owner rate by how often the pair met:")
        for blab, lo, hi in buckets:
            m = (rings["n_shared_lots"] >= lo) & (rings["n_shared_lots"] <= hi)
            if not m.any():
                continue
            h, n = shared_rate(rings.loc[m, ["firm_a", "firm_b"]].to_numpy(), owners)
            print(f"    {blab:<12}{n:>10,} pairs{h:>9,} shared{(h / n if n else 0):>9.3%}")
            rows.append({"cap": label, "bucket": blab, "ring_n": n, "ring_hit": h,
                         "ring_rate": (h / n) if n else np.nan})

    pd.DataFrame(rows).to_csv(HERE / "cobid_ownership_results.csv", index=False)
    print("\nwrote cobid_ownership_results.csv")


if __name__ == "__main__":
    main()
