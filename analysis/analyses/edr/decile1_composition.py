# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The decile-1 anomaly: is it coordination, or just firms with a lot of owners each?

`docs/cartel/C2_ownership_validation.md` reports shared-owner pair density per 1,000 firms by
score decile. It rises to 341-421 in the top decile, falls to ~135 across deciles 2-5, and then
rises again to 192-278 in decile 1 in every model. `M1c_cri`'s decile 1 exceeds its own top
decile, so it is a property of the low-score population rather than of any one model. Two
explanations were tested and rejected: dormant shells (those firms are older at first award,
median 10 won lots) and holding groups (their shared-owner clusters are smaller than the top
decile's).

This tests a third, purely mechanical explanation that nothing so far has ruled out.

The statistic is PAIRS per 1,000 firms. Pairs grow combinatorially in the number of firms a party
is attached to, and the existing guard caps a party at 50 firms but never caps the number of
PARTIES attached to a firm. An entity type with many registered co-owners - a cooperative, an
association, a condominium owners' association (ОСББ) - therefore contributes many pairs on its
own, with no coordination of any kind. Such entities also bid rarely and in small amounts, which
puts them at the bottom of any activity-weighted score.

If decile 1 holds disproportionately many high-owner-count entities, the anomaly is a composition
artefact of the denominator, not a signal, and the right fix is to report pair density per firm
PAIR at risk rather than per firm.

Read-only, local. Needs `edr_owners.csv`, `edr_entities.csv`, and the v3.4 score files.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402


import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

V34 = SCRATCH / "v34"

CAP = 50
MODELS = ["M0_activity", "M1_lr", "M1_screens", "M2_identity", "M3b_no_identity", "M1c_cri"]

# legal forms whose registered membership is intrinsically large
MANY_OWNER_FORMS = {
    "ОСББ": re.compile(r"ОБ.?ЄДНАНН\w+\s+СПІВВЛАСНИК|^ОСББ|\bОСББ\b", re.I),
    "cooperative": re.compile(r"КООПЕРАТИВ", re.I),
    "association/union": re.compile(r"АСОЦІАЦІ|СПІЛКА|ОБ.?ЄДНАНН", re.I),
    "collective/communal": re.compile(r"КОЛЕКТИВН|КОМУНАЛЬН", re.I),
}


def main() -> None:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    ent = pd.read_csv(require(EDR / "edr_entities.csv"), dtype=str)
    ent["edrpou"] = ent["edrpou"].str.strip()
    name_of = dict(zip(ent["edrpou"], ent["name"].fillna("")))
    stan_of = dict(zip(ent["edrpou"], ent["stan"].fillna("")))
    print(f"owners {len(own):,} rows · entities {len(ent):,} rows")

    joinable = set(own["edrpou"])
    rows = []

    for m in MODELS:
        p = V34 / f"{m}.parquet"
        if not p.exists():
            continue
        sc = pd.read_parquet(p)
        sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
        sc = sc[sc["edrpou"].isin(joinable)].copy()
        sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1

        o = own[own["edrpou"].isin(set(sc["edrpou"]))]
        sizes = o.groupby("party_norm")["edrpou"].nunique()
        o = o[o["party_norm"].isin(set(sizes[sizes <= CAP].index))]

        # parties per firm, after the same CAP filter the enrichment statistic uses
        ppf = o.groupby("edrpou")["party_norm"].nunique()
        sc["n_parties"] = sc["edrpou"].map(ppf).fillna(0)

        dec = dict(zip(sc["edrpou"], sc["decile"]))
        pf = defaultdict(set)
        for c, q in zip(o["edrpou"], o["party_norm"]):
            pf[q].add(c)

        within = defaultdict(int)
        for firms in pf.values():
            if len(firms) < 2:
                continue
            cnt = defaultdict(int)
            for f in firms:
                cnt[dec[f]] += 1
            for d, k in cnt.items():
                if k >= 2:
                    within[d] += k * (k - 1) // 2

        print(f"\n=== {m} ===  n = {len(sc):,} joinable scored firms")
        print(f"  {'dec':>3}{'firms':>8}{'pairs/1k':>10}{'parties/firm':>14}"
              f"{'p90 parties':>13}{'many-owner %':>14}{'terminated %':>14}")
        for d in range(1, 11):
            g = sc[sc["decile"] == d]
            dens = within.get(d, 0) / max(1, len(g)) * 1000
            names = g["edrpou"].map(name_of).fillna("")
            many = np.mean([bool(any(r.search(n) for r in MANY_OWNER_FORMS.values()))
                            for n in names]) if len(g) else float("nan")
            term = (g["edrpou"].map(stan_of).fillna("").str.contains("припинен").mean()
                    if len(g) else float("nan"))
            print(f"  {d:>3}{len(g):>8,}{dens:>10.1f}{g['n_parties'].mean():>14.2f}"
                  f"{g['n_parties'].quantile(0.90):>13.0f}{many * 100:>13.1f}%{term * 100:>13.1f}%")
            rows.append({"model": m, "decile": d, "firms": len(g), "pairs_per_1k": dens,
                         "mean_parties": float(g["n_parties"].mean()),
                         "p90_parties": float(g["n_parties"].quantile(0.90)),
                         "share_many_owner_form": float(many),
                         "share_terminated": float(term)})

        # the decisive comparison: does pair density survive normalising by owner count?
        d1, mid, d10 = [sc[sc["decile"] == d] for d in (1, 5, 10)]
        print(f"  decile 1 vs 5 vs 10 mean parties/firm : "
              f"{d1['n_parties'].mean():.2f} / {mid['n_parties'].mean():.2f} / "
              f"{d10['n_parties'].mean():.2f}")

    out = EDR / "decile1_composition.csv"
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    print(f"\nwrote {out.name}")

    print("\n=== across models: does mean parties/firm explain pair density by decile? ===")
    g = df.groupby("decile").agg(pairs=("pairs_per_1k", "mean"),
                                 parties=("mean_parties", "mean"),
                                 many=("share_many_owner_form", "mean"),
                                 term=("share_terminated", "mean")).reset_index()
    print(f"  {'dec':>3}{'pairs/1k':>10}{'parties/firm':>14}{'many-owner %':>14}{'terminated %':>14}")
    for _, r in g.iterrows():
        print(f"  {int(r['decile']):>3}{r['pairs']:>10.1f}{r['parties']:>14.2f}"
              f"{r['many'] * 100:>13.1f}%{r['term'] * 100:>13.1f}%")
    from scipy import stats
    rho, pv = stats.spearmanr(g["parties"], g["pairs"])
    print(f"  Spearman(parties/firm, pairs/1k) across the 10 deciles = {rho:+.3f}  p = {pv:.3f}")
    print("  A strong positive rho with a U-shaped parties/firm profile would mean the decile-1")
    print("  bump is a denominator artefact. A flat parties/firm profile rules that out and")
    print("  leaves the anomaly unexplained.")


if __name__ == "__main__":
    main()
