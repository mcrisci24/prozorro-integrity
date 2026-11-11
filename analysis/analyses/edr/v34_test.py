# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""v3.4 re-run, plus the test that distinguishes holding groups from pairwise ties."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402

import pandas as pd, numpy as np
from collections import defaultdict
from pathlib import Path

EDR = EDR
V34 = SCRATCH / "v34"
CAP = 50

own_all = pd.read_csv(require(EDR/"edr_owners.csv"), dtype=str)
own_all["edrpou"] = own_all["edrpou"].str.strip()
ALL = set(own_all["edrpou"])

def run(path, label, show_cluster=False):
    sc = pd.read_parquet(path)
    sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
    sc = sc[sc["edrpou"].isin(ALL)].copy()
    own = own_all[own_all["edrpou"].isin(set(sc["edrpou"]))]
    sizes = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].isin(set(sizes[sizes <= CAP].index))]
    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False)+1
    dec = dict(zip(sc["edrpou"], sc["decile"]))

    pf = defaultdict(set)
    for c,p in zip(own["edrpou"], own["party_norm"]): pf[p].add(c)

    within = defaultdict(int); clus = defaultdict(list)
    for firms in pf.values():
        if len(firms) < 2: continue
        cnt = defaultdict(int)
        for f in firms: cnt[dec[f]] += 1
        for d,k in cnt.items():
            if k >= 2:
                within[d] += k*(k-1)//2
                clus[d].append(k)
    rates = {d: within.get(d,0)/max(1,(sc['decile']==d).sum())*1000 for d in range(1,11)}
    lo = np.mean([rates[d] for d in (1,2,3,4,5)])
    print(f"  {label:<16} n={len(sc):>6,}  top={rates[10]:>6.1f}  bot5={lo:>6.1f}  ratio={rates[10]/lo:>5.2f}x   d1={rates[1]:>6.1f}")
    if show_cluster:
        print(f"\n  cluster size = firms sharing one owner, within decile")
        print(f"  {'dec':<5}{'clusters':>10}{'mean size':>11}{'% size==2':>11}{'% size>=5':>11}{'max':>6}")
        for d in range(1,11):
            a = np.array(clus[d]) if clus[d] else np.array([0])
            print(f"  {d:<5}{len(clus[d]):>10,}{a.mean():>11.2f}{(a==2).mean():>10.1%}{(a>=5).mean():>10.1%}{a.max():>6}")
    return rates

print("v3.4 CURRENT scores (was v3.3 archived before):")
for m in ("M0_activity","M1_screens","M1_lr","M1c_cri","M3b_no_identity","M2_identity"):
    p = V34/f"{m}.parquet"
    if p.exists(): run(p, m)

print("\n\nHolding-group vs pairwise-tie test, on M0_activity:")
run(V34/"M0_activity.parquet", "M0_activity", show_cluster=True)
