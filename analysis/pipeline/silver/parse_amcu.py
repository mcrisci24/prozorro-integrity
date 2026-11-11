# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Parse every AMCU register snapshot into one deduplicated decision x firm table.

Each weekly snapshot shows a rolling window, so the union across snapshots recovers
decisions that have since aged out. Column names vary across the 2021-2026 range, so
headers are matched by normalised name with a Ukrainian fallback.

Identifier discipline: 8-digit EDRPOU (legal entities) and 10-digit RNOKPP (sole traders)
are different namespaces and are never coerced into one another. Leading zeros preserved.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import glob
import re
import unicodedata
from pathlib import Path

import pandas as pd

HERE = AMCU
SNAPS = HERE / "snapshots"
OUT = HERE / "amcu_decisions.csv"

CANON = {
    "decisionnumber": "decision_number",
    "dateofdecision": "decision_date",
    "structuralunit": "amcu_body",
    "theentitythatcommittedtheviolation": "firm_name",
    "identifier": "code",
    "courtcasenumber": "court_case",
    "thenameofthecourt": "court_name",
    "dateofcourtdecision": "court_date",
    "thecontentofthecourtdecision": "court_outcome",
    "notes": "notes",
    # Ukrainian-headed variants seen in older snapshots
    "номеррішення": "decision_number",
    "датарішення": "decision_date",
    "субєктгосподарювання": "firm_name",
    "ідентифікатор": "code",
    "кодєдрпоу": "code",
}


def norm_header(h) -> str:
    s = unicodedata.normalize("NFKC", str(h)).lower()
    return re.sub(r"[^a-zа-яіїєґ0-9]", "", s)


def clean_code(v) -> str:
    """Digits only, leading zeros preserved. Floats from Excel are truncated, not rounded."""
    if pd.isna(v):
        return ""
    s = str(v).strip()
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    s = re.sub(r"\D", "", s)
    if not s:
        return ""
    # Excel drops leading zeros from numeric cells; 7-digit codes are 8-digit EDRPOU.
    if len(s) == 7:
        s = "0" + s
    return s


frames, bad = [], []
files = sorted(glob.glob(str(SNAPS / "*.xls*")))
print(f"snapshots on disk: {len(files)}", flush=True)

for i, f in enumerate(files, 1):
    try:
        df = pd.read_excel(f, dtype=str)
    except Exception as e:  # noqa: BLE001 - a few files are malformed
        bad.append((Path(f).name, type(e).__name__))
        continue
    ren = {c: CANON[norm_header(c)] for c in df.columns if norm_header(c) in CANON}
    if "code" not in ren.values():
        bad.append((Path(f).name, "no_identifier_column"))
        continue
    df = df.rename(columns=ren)
    keep = [c for c in ("decision_number", "decision_date", "amcu_body", "firm_name",
                        "code", "court_case", "court_outcome") if c in df.columns]
    df = df[keep].copy()
    df["src"] = Path(f).name
    frames.append(df)
    if i % 50 == 0:
        print(f"  parsed {i}/{len(files)}", flush=True)

all_rows = pd.concat(frames, ignore_index=True)
print(f"\nraw rows across snapshots : {len(all_rows):,}")

all_rows["code"] = all_rows["code"].map(clean_code)
all_rows = all_rows[all_rows["code"] != ""]
# format="mixed" forces per-element parsing. Without it pandas infers ONE format from the
# first element and applies it strictly: on a concat whose first value is an ISO string,
# dayfirst=True makes it infer %Y-%d-%m, which silently NaTs every date with day > 12.
# Verified: dayfirst=True alone turns "05.08.2021" into NaT; with format="mixed" it is
# 5 August 2021, and ISO strings stay correct either way.
all_rows["decision_date"] = pd.to_datetime(all_rows["decision_date"], errors="coerce",
                                           dayfirst=True, format="mixed")

# Normalise the AMCU office name before it is used as part of the key: the register
# carries dozens of spellings of the same body (referee issue R2).
def norm_body(v) -> str:
    s = unicodedata.normalize("NFKC", str(v) if pd.notna(v) else "").lower()
    s = s.replace("ʼ", "'").replace("’", "'")
    s = re.sub(r"[^a-zа-яіїєё1-9 ]", " ", s)
    return " ".join(s.split())

all_rows["body_norm"] = all_rows["amcu_body"].map(norm_body) if "amcu_body" in all_rows else ""

# decision_number alone is NOT unique: regional offices reuse numbering across years.
# Measured on the full register: 736 of 1,774 numbers carry more than one decision date
# and 274 more than one office. Keying on it alone merges genuinely distinct decisions.
key = ["decision_number", "decision_date", "body_norm", "code"]
dedup = (all_rows.sort_values("decision_date")
                 .drop_duplicates(subset=key, keep="first")
                 .reset_index(drop=True))

loose = all_rows.drop_duplicates(subset=["decision_number", "code"])
print("\nkey sensitivity (referee R2):")
print(f"  dedup on (number, code) only          : {len(loose):,}")
print(f"  dedup on (number, date, office, code) : {len(dedup):,}")
print(f"  decisions merged away by the loose key: {len(dedup) - len(loose):,}")
if "amcu_body" in all_rows:
    print(f"  amcu_body spellings raw / normalised  : "
          f"{all_rows['amcu_body'].nunique():,} / {all_rows['body_norm'].nunique():,}")

print(f"rows with a usable code  : {len(all_rows):,}")
print(f"unique decision x firm   : {len(dedup):,}")
print(f"distinct decision events : {dedup.groupby(['decision_number','decision_date','body_norm']).ngroups:,}")
print(f"distinct firms           : {dedup['code'].nunique():,}")
print(f"distinct decisions       : {dedup['decision_number'].nunique():,}")
d = dedup["decision_date"].dropna()
print(f"decision dates           : {d.min():%Y-%m-%d} to {d.max():%Y-%m-%d}")

ln = dedup["code"].str.len().value_counts().sort_index()
print("\ncode lengths (8 = EDRPOU legal entity, 10 = RNOKPP sole trader):")
for L, n in ln.items():
    print(f"  {L:>2} chars {n:>8,}")

if "court_outcome" in dedup.columns:
    has = dedup["court_outcome"].notna() & (dedup["court_outcome"].astype(str).str.strip() != "")
    print(f"\nrows with a court outcome recorded: {has.sum():,} ({has.mean():.1%})")

dedup.to_csv(OUT, index=False, encoding="utf-8")
print(f"\nwrote {OUT}")
if bad:
    print(f"unparsed files: {len(bad)}")
    for n, why in bad[:8]:
        print(f"  {n}  {why}")
