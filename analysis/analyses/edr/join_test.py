# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Join Prozorro suppliers to the EDR registry and test the registration-age signal."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, ROOT  # noqa: E402

import pandas as pd, numpy as np
from pathlib import Path

REPO = ROOT / "Prozorro-Research-Project" / "prozorro-v6_50Charts" / "data" / "processed"
EDR  = EDR / "edr_entities.csv"

parts = [pd.read_parquet(REPO/f"suppliers_{s}.parquet",
                         columns=["supplier_code","supplier_name","lot_announce_date","lot_id","organizer_code"])
         for s in ("train","val","test")]
sup = pd.concat(parts, ignore_index=True)
print(f"supplier-lot rows            : {len(sup):,}")

sup["code"] = sup["supplier_code"].astype(str).str.strip().str.replace(r"\.0$","",regex=True)
sup = sup[sup["code"].str.len() > 0]
codes = sup["code"].drop_duplicates()
print(f"distinct supplier codes      : {len(codes):,}")
print("  code length distribution:")
for L, n in codes.str.len().value_counts().sort_index().head(8).items():
    print(f"    {L:>2} chars {n:>9,}")

edr = pd.read_csv(EDR, dtype={"edrpou":str}, usecols=["edrpou","reg_date","stan"])
edr["edrpou"] = edr["edrpou"].str.strip()
print(f"\nEDR entities                 : {len(edr):,}")
print(f"  with a parsed reg_date     : {edr['reg_date'].notna().sum():,} "
      f"({edr['reg_date'].notna().mean():.1%})")

edr = edr.drop_duplicates("edrpou")
m = codes.to_frame("code").merge(edr, left_on="code", right_on="edrpou", how="left")
hit = m["edrpou"].notna()
print(f"\n=== JOIN ON DISTINCT SUPPLIER CODES ===")
print(f"  matched                    : {hit.sum():,} / {len(m):,}  ({hit.mean():.1%})")

# 8-char codes are legal entities (UO). Shorter/longer are other schemes.
is8 = m["code"].str.len() == 8
print(f"  8-char codes matched       : {(hit & is8).sum():,} / {is8.sum():,}  "
      f"({(hit[is8]).mean():.1%})")
print(f"  non-8-char matched         : {(hit & ~is8).sum():,} / {(~is8).sum():,}  "
      f"({(hit[~is8]).mean():.1%})   <- sole traders live in FOP.zip, not UO.zip")

# Registration age at first award
sup["date"] = pd.to_datetime(sup["lot_announce_date"], errors="coerce")
first = sup.groupby("code", as_index=False)["date"].min().rename(columns={"date":"first_award"})
j = first.merge(edr, left_on="code", right_on="edrpou", how="inner")
j["reg"] = pd.to_datetime(j["reg_date"], errors="coerce")
j = j[j["reg"].notna() & j["first_award"].notna()]
j["age_days"] = (j["first_award"] - j["reg"]).dt.days
j = j[j["age_days"].between(-3650, 40000)]

print(f"\n=== REGISTRATION AGE AT FIRST AWARD (n={len(j):,}) ===")
for q in (1, 5, 10, 25, 50, 75):
    print(f"  p{q:<3} {j['age_days'].quantile(q/100):>8,.0f} days")
for cut in (0, 30, 90, 180, 365):
    n = (j["age_days"] < cut).sum()
    print(f"  first award < {cut:>3}d after registration : {n:>7,}  ({n/len(j):.2%})")

print(f"\n=== STATUS MIX AMONG MATCHED SUPPLIERS ===")
for s, n in j["stan"].value_counts().head(5).items():
    print(f"  {s:<24} {n:>8,}  ({n/len(j):.1%})")
