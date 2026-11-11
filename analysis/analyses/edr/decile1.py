# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Why is decile 1 elevated? Test the dormant-firm / holding-structure hypothesis."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, ROOT, SCRATCH, require  # noqa: E402

import pandas as pd, numpy as np
from collections import defaultdict
from pathlib import Path

EDR = EDR
SP  = SCRATCH
REPO = ROOT / "Prozorro-Research-Project" / "prozorro-v6_50Charts" / "data" / "processed"

own = pd.read_csv(require(EDR/"edr_owners.csv"), dtype=str); own["edrpou"]=own["edrpou"].str.strip()
ent = pd.read_csv(require(EDR/"edr_entities.csv"), dtype=str, usecols=["edrpou","reg_date","stan"])
ent["edrpou"]=ent["edrpou"].str.strip()

sc = pd.read_parquet(SP/"sc_M0_activity.parquet")
sc["edrpou"]=sc["edrpou"].astype(str).str.strip()
sc = sc[sc["edrpou"].isin(set(own["edrpou"]))].copy()
sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False)+1

# activity: how many lots did each firm actually win?
sup = pd.concat([pd.read_parquet(REPO/f"suppliers_{s}.parquet", columns=["supplier_code","lot_id","lot_announce_date"]) for s in ("train","val","test")])
sup["code"]=sup["supplier_code"].astype(str).str.strip().str.replace(r"\.0$","",regex=True)
act = sup.groupby("code").agg(n_lots=("lot_id","nunique"), first=("lot_announce_date","min")).reset_index()

sc = sc.merge(act, left_on="edrpou", right_on="code", how="left")
sc = sc.merge(ent, on="edrpou", how="left")
sc["reg"] = pd.to_datetime(sc["reg_date"], errors="coerce")
sc["first_dt"] = pd.to_datetime(sc["first"], errors="coerce")
sc["age_at_first"] = (sc["first_dt"]-sc["reg"]).dt.days

print(f"{'dec':<5}{'n':>7}{'median lots':>13}{'mean lots':>11}{'% 1 lot only':>14}{'median age@1st(d)':>19}{'% terminated':>14}")
print("-"*84)
for d in range(1,11):
    b = sc[sc["decile"]==d]
    print(f"{d:<5}{len(b):>7,}{b['n_lots'].median():>13.0f}{b['n_lots'].mean():>11.1f}"
          f"{(b['n_lots']==1).mean():>13.1%}{b['age_at_first'].median():>19,.0f}"
          f"{(b['stan']!='зареєстровано').mean():>13.1%}")
