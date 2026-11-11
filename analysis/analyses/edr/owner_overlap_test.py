# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do firms that cartel-screening scores highly actually share owners?

Test: within each score decile of the scored firm population, how dense are
shared-party links? Computed from an inverted party -> firms index, so no pairwise
blow-up. Common parties (state bodies, municipalities) are capped out.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402

import pandas as pd, numpy as np
from collections import defaultdict
from pathlib import Path

EDR = EDR
SCORES = SCRATCH / "scores.parquet"
MAX_FIRMS_PER_PARTY = 50   # above this, the party is an institution, not a tie

sc = pd.read_parquet(SCORES)
sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
print(f"scored firms                  : {len(sc):,}")

own = pd.read_csv(require(EDR/"edr_owners.csv"), dtype=str)
own["edrpou"] = own["edrpou"].str.strip()

joinable = set(own["edrpou"])
sc["has_owner"] = sc["edrpou"].isin(joinable)
print(f"  with >=1 registry party     : {sc['has_owner'].sum():,} ({sc['has_owner'].mean():.1%})")
print(f"  (the rest are sole traders / foreign / unmatched)")

sc = sc[sc["has_owner"]].copy()
own = own[own["edrpou"].isin(set(sc["edrpou"]))]

# drop institutional parties
sizes = own.groupby("party_norm")["edrpou"].nunique()
keep = set(sizes[sizes <= MAX_FIRMS_PER_PARTY].index)
dropped = len(sizes) - len(keep)
own = own[own["party_norm"].isin(keep)]
print(f"  parties kept                : {len(keep):,}  (dropped {dropped:,} linked to >{MAX_FIRMS_PER_PARTY} firms)")

sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
dec = dict(zip(sc["edrpou"], sc["decile"]))

party_firms = defaultdict(list)
for code, p in zip(own["edrpou"], own["party_norm"]):
    party_firms[p].append(code)

within = defaultdict(int)
for p, firms in party_firms.items():
    if len(firms) < 2:
        continue
    counts = defaultdict(int)
    for f in set(firms):
        counts[dec[f]] += 1
    for d, k in counts.items():
        if k >= 2:
            within[d] += k * (k - 1) // 2

print(f"\n{'decile':<8}{'firms':>8}{'shared-party pairs':>22}{'pairs per 1k firms':>22}{'mean score':>12}")
print("-" * 74)
rates = {}
for d in range(1, 11):
    n = int((sc["decile"] == d).sum())
    pairs = within.get(d, 0)
    rate = pairs / (n / 1000) if n else 0
    rates[d] = rate
    ms = sc.loc[sc["decile"] == d, "score"].mean()
    print(f"{d:<8}{n:>8,}{pairs:>22,}{rate:>22,.1f}{ms:>12.4f}")

lo = np.mean([rates[d] for d in (1, 2, 3, 4, 5)])
hi = rates[10]
print("-" * 74)
print(f"top decile vs bottom-half mean : {hi:,.1f} vs {lo:,.1f}  -> ratio {hi/lo if lo else float('nan'):.2f}x")

# ---- confound check: does party count per firm vary by decile? ----
pc = own.groupby("edrpou").size().rename("n_parties")
sc2 = sc.merge(pc, left_on="edrpou", right_index=True, how="left")
print(f"\n{'decile':<8}{'mean parties/firm':>20}{'median':>10}{'pairs per 1k':>15}{'pairs per 1k, party-adj':>26}")
print("-" * 80)
for d in range(1, 11):
    blk = sc2[sc2["decile"] == d]
    mp = blk["n_parties"].mean()
    adj = rates[d] / (mp ** 2) if mp else 0     # sharing opportunity scales ~ parties^2
    print(f"{d:<8}{mp:>20.2f}{blk['n_parties'].median():>10.0f}{rates[d]:>15,.1f}{adj:>26,.1f}")

lo_adj = np.mean([rates[d]/ (sc2[sc2['decile']==d]['n_parties'].mean()**2) for d in (1,2,3,4,5)])
hi_adj = rates[10] / (sc2[sc2['decile']==10]['n_parties'].mean()**2)
print("-" * 80)
print(f"party-adjusted top vs bottom-half: {hi_adj:,.1f} vs {lo_adj:,.1f} -> ratio {hi_adj/lo_adj if lo_adj else float('nan'):.2f}x")
