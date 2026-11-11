# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Shared-ownership enrichment by score decile, across cartel-screening model variants.

M2_identity uses contact points and addresses, so ownership overlap there is partly
circular. M0_activity / M1_screens / M1c_cri are behaviour-only: if enrichment survives
there, behaviour predicts ownership ties that the model never saw.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402

import pandas as pd, numpy as np
from collections import defaultdict
from pathlib import Path

EDR = EDR
SP  = SCRATCH
MAX_FIRMS_PER_PARTY = 50

own_all = pd.read_csv(require(EDR/"edr_owners.csv"), dtype=str)
own_all["edrpou"] = own_all["edrpou"].str.strip()

def enrichment(path, label):
    sc = pd.read_parquet(path)
    sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
    sc = sc[sc["edrpou"].isin(set(own_all["edrpou"]))].copy()
    if len(sc) < 1000:
        print(f"{label:<14} too few joinable firms"); return
    own = own_all[own_all["edrpou"].isin(set(sc["edrpou"]))]
    sizes = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].isin(set(sizes[sizes <= MAX_FIRMS_PER_PARTY].index))]

    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
    dec = dict(zip(sc["edrpou"], sc["decile"]))

    pf = defaultdict(set)
    for c, p in zip(own["edrpou"], own["party_norm"]):
        pf[p].add(c)
    within = defaultdict(int)
    for firms in pf.values():
        if len(firms) < 2: continue
        cnt = defaultdict(int)
        for f in firms: cnt[dec[f]] += 1
        for d, k in cnt.items():
            if k >= 2: within[d] += k*(k-1)//2

    rates = {d: within.get(d,0)/max(1,(sc['decile']==d).sum())*1000 for d in range(1,11)}
    lo = np.mean([rates[d] for d in (1,2,3,4,5)])
    ratio = rates[10]/lo if lo else float("nan")
    bars = " ".join(f"{rates[d]:.0f}" for d in range(1,11))
    print(f"{label:<14} n={len(sc):>6,}  top={rates[10]:>7.1f}  bot5={lo:>7.1f}  ratio={ratio:>5.2f}x")
    print(f"{'':<14} deciles 1..10: {bars}")

print("uses identity features (contact point / address) -> partly circular:")
enrichment(SP/"scores.parquet", "M2_identity")
print("\nbehaviour-only models -> non-circular test:")
for m in ("M0_activity", "M1_screens", "M1_lr", "M1c_cri"):
    enrichment(SP/f"sc_{m}.parquet", m)
