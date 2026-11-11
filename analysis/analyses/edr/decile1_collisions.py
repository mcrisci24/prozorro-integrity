# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Decile-1 anomaly, fourth hypothesis: are the shared owners real, or name collisions?

Rejected so far:
  dormant shells        - decile-1 firms are older at first award, median 10 won lots
  holding groups        - their shared-owner clusters are smaller than the top decile's
  owner-count artefact  - mean registry parties per firm is flat across deciles
                          (2.56-3.13, Spearman +0.115, p = 0.751); `decile1_composition.py`

`party_norm` is a normalised person-name string, so two unrelated people with the same name are
one party. The guard drops any party attached to more than 50 firms *within the scored subset*,
which removes institutional founders but leaves ordinary common names intact. Small, peripheral
firms - which is what the bottom decile mostly is - are more likely to be owned by a single named
individual than by a corporate parent, so they are the population most exposed to name collision.

Test: for each score decile, look at the parties that generate its within-decile pairs and ask
how common those names are NATIONALLY, across all 1.83M firms in the register rather than just
the scored subset. If decile-1 pairs come disproportionately from names that recur widely in
Ukraine, its enrichment is a measurement artefact. If decile-1 parties are as rare nationally as
top-decile parties, collision is ruled out too.

Also reported: how concentrated each decile's pairs are in a handful of parties, since a single
mid-frequency name can manufacture dozens of pairs on its own.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402


from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

V34 = SCRATCH / "v34"

CAP = 50
MODELS = ["M0_activity", "M1_lr", "M3b_no_identity", "M2_identity", "M1c_cri"]


def main() -> None:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    print(f"owners: {len(own):,} rows, {own['edrpou'].nunique():,} firms, "
          f"{own['party_norm'].nunique():,} distinct party names")

    # national frequency of every party name, over the WHOLE register
    nat = own.groupby("party_norm")["edrpou"].nunique()
    print(f"national party frequency: median {nat.median():.0f}, p99 {nat.quantile(0.99):.0f}, "
          f"max {nat.max():,}")

    rows = []
    for m in MODELS:
        p = V34 / f"{m}.parquet"
        if not p.exists():
            continue
        sc = pd.read_parquet(p)
        sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
        sc = sc[sc["edrpou"].isin(set(own["edrpou"]))].copy()
        sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
        dec = dict(zip(sc["edrpou"], sc["decile"]))

        o = own[own["edrpou"].isin(set(sc["edrpou"]))]
        sizes = o.groupby("party_norm")["edrpou"].nunique()
        o = o[o["party_norm"].isin(set(sizes[sizes <= CAP].index))]

        pf = defaultdict(set)
        for c, q in zip(o["edrpou"], o["party_norm"]):
            pf[q].add(c)

        # pairs per decile, attributed to the party that produced them
        pairs_by_dec = defaultdict(int)
        party_pairs = defaultdict(lambda: defaultdict(int))
        for party, firms in pf.items():
            if len(firms) < 2:
                continue
            cnt = defaultdict(int)
            for f in firms:
                cnt[dec[f]] += 1
            for d, k in cnt.items():
                if k >= 2:
                    n = k * (k - 1) // 2
                    pairs_by_dec[d] += n
                    party_pairs[d][party] += n

        print(f"\n=== {m} ===  n = {len(sc):,}")
        print(f"  {'dec':>3}{'pairs':>8}{'pairs/1k':>10}{'nat freq med':>14}"
              f"{'nat freq p90':>14}{'top-5 party share':>19}")
        for d in range(1, 11):
            g = sc[sc["decile"] == d]
            pp = party_pairs[d]
            tot = pairs_by_dec[d]
            if not tot:
                continue
            # pair-weighted national frequency of the generating party names
            w = np.array([nat.get(q, 1) for q in pp], float)
            cts = np.array([pp[q] for q in pp], float)
            order = np.argsort(w)
            cw = np.cumsum(cts[order]) / cts.sum()
            med = float(w[order][np.searchsorted(cw, 0.5)])
            p90 = float(w[order][min(len(w) - 1, np.searchsorted(cw, 0.9))])
            top5 = float(np.sort(cts)[::-1][:5].sum() / cts.sum())
            print(f"  {d:>3}{tot:>8,}{tot / max(1, len(g)) * 1000:>10.1f}"
                  f"{med:>14.0f}{p90:>14.0f}{top5 * 100:>18.1f}%")
            rows.append({"model": m, "decile": d, "pairs": tot,
                         "pairs_per_1k": tot / max(1, len(g)) * 1000,
                         "nat_freq_median": med, "nat_freq_p90": p90,
                         "top5_party_share": top5,
                         "n_generating_parties": len(pp)})

    df = pd.DataFrame(rows)
    out = EDR / "decile1_collisions.csv"
    df.to_csv(out, index=False)
    print(f"\nwrote {out.name}")

    g = df.groupby("decile").agg(pairs_per_1k=("pairs_per_1k", "mean"),
                                 nat_med=("nat_freq_median", "mean"),
                                 nat_p90=("nat_freq_p90", "mean"),
                                 top5=("top5_party_share", "mean"),
                                 parties=("n_generating_parties", "mean")).reset_index()
    print("\n=== pooled across models ===")
    print(f"  {'dec':>3}{'pairs/1k':>10}{'nat freq med':>14}{'nat freq p90':>14}"
          f"{'top-5 share':>13}{'parties':>9}")
    for _, r in g.iterrows():
        print(f"  {int(r['decile']):>3}{r['pairs_per_1k']:>10.1f}{r['nat_med']:>14.1f}"
              f"{r['nat_p90']:>14.1f}{r['top5'] * 100:>12.1f}%{r['parties']:>9.0f}")

    from scipy import stats
    rho, pv = stats.spearmanr(g["nat_med"], g["pairs_per_1k"])
    print(f"\n  Spearman(pair-weighted national name frequency, pairs/1k) = "
          f"{rho:+.3f}  p = {pv:.3f}")
    d1 = g[g["decile"] == 1].iloc[0]
    d10 = g[g["decile"] == 10].iloc[0]
    print(f"  decile 1  : median national frequency {d1['nat_med']:.1f}, "
          f"top-5 parties generate {d1['top5'] * 100:.1f}% of its pairs")
    print(f"  decile 10 : median national frequency {d10['nat_med']:.1f}, "
          f"top-5 parties generate {d10['top5'] * 100:.1f}% of its pairs")
    print("  If decile 1's pairs come from names that are common nationally, or from a very few")
    print("  parties, the bump is a collision artefact. If its names are as rare as decile 10's")
    print("  and spread as widely, collision is ruled out and the anomaly stands unexplained.")


if __name__ == "__main__":
    main()
