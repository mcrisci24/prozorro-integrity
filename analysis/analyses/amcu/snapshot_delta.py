# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Two AMCU snapshots were published after the rebuild. Measure the delta without disturbing it.

The rebuild in `C1_register_rebuild.md` is complete as of 2026-09-28, 265 of 265 snapshots. The
catalogue now lists **267**, with new files dated 2026-10-05 and 2026-10-12.

Re-running `parse_amcu.py` would overwrite `amcu_decisions.csv` and `amcu_decisions_court.csv`,
which every analysis in `docs/cartel/` depends on, so every documented figure would silently go
stale. Instead this fetches only the new files, parses them in isolation, and reports the delta
against the committed register:

  * new decision-firm rows, and how many fall **on or before 2026-09-21** (the F1 test label end)
    which is the only way a new snapshot can change a published result;
  * new or changed court outcomes on decisions already in the register, which is the other
    mutable field and the one that drives the annulled count;
  * whether the 2026-09-21 label-window figures move at all.

Nothing is overwritten. Read-only with respect to the committed artifacts.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import re
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

HERE = AMCU
NEW_DIR = HERE / "snapshots_new"
API = ("https://data.gov.ua/api/3/action/package_show"
       "?id=1b98d102-0b52-44ba-882f-5f6a559ff81c")
UA = {"User-Agent": "curl/8.7.1"}
CUTOFF = pd.Timestamp("2026-09-28")        # the rebuild's last snapshot
LABEL_END = pd.Timestamp("2026-09-21")     # F1 test label window end
NAME_RE = re.compile(r"(\d{2})[._\-/](\d{2})[._\-/](\d{4})")

CANON = {
    "decisionnumber": "decision_number", "dateofdecision": "decision_date",
    "structuralunit": "amcu_body", "theentitythatcommittedtheviolation": "firm_name",
    "identifier": "code", "courtcasenumber": "court_case",
    "thecontentofthecourtdecision": "court_outcome", "notes": "notes",
    "номеррішення": "decision_number", "датарішення": "decision_date",
    "субєктгосподарювання": "firm_name", "ідентифікатор": "code", "кодєдрпоу": "code",
}


def norm_header(h) -> str:
    s = unicodedata.normalize("NFKC", str(h)).lower()
    return re.sub(r"[^a-zа-яіїєґ0-9]", "", s)


def clean_code(v) -> str:
    if pd.isna(v):
        return ""
    s = str(v).strip()
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    s = re.sub(r"\D", "", s)
    if not s:
        return ""
    return "0" + s if len(s) == 7 else s


def norm_body(v) -> str:
    s = unicodedata.normalize("NFKC", str(v) if pd.notna(v) else "").lower()
    s = s.replace("ʼ", "'").replace("’", "'")
    s = re.sub(r"[^a-zа-яіїєё1-9 ]", " ", s)
    return " ".join(s.split())


def get(url: str, tries: int = 6) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                        timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == tries - 1:
                raise
            time.sleep(min(180, 12 * 2 ** i))
    raise RuntimeError("unreachable")


def main() -> None:
    NEW_DIR.mkdir(exist_ok=True)
    pkg = json.loads(get(API).decode("utf-8"))["result"]
    res = [r for r in pkg["resources"] if str(r.get("format", "")).upper().startswith("XLS")]
    print(f"XLS resources listed: {len(res)}")

    newer = []
    for r in res:
        m = NAME_RE.search(r.get("name") or "")
        if not m:
            continue
        d = pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}")
        if d > CUTOFF:
            newer.append((d, r))
    newer.sort()
    print(f"snapshots published after {CUTOFF:%Y-%m-%d}: {len(newer)}")
    for d, _ in newer:
        print(f"  {d:%Y-%m-%d}")
    if not newer:
        print("nothing new; the rebuild is current")
        return

    frames = []
    for d, r in newer:
        ext = ".xls" if r["url"].lower().endswith(".xls") else ".xlsx"
        dest = NEW_DIR / f"{r['id']}{ext}"
        if not dest.exists():
            dest.write_bytes(get(r["url"]))
            time.sleep(2)
        try:
            df = pd.read_excel(dest, dtype=str)
        except Exception as e:                       # noqa: BLE001
            print(f"  {d:%Y-%m-%d} unreadable: {type(e).__name__}")
            continue
        ren = {c: CANON[norm_header(c)] for c in df.columns if norm_header(c) in CANON}
        if "code" not in ren.values():
            print(f"  {d:%Y-%m-%d} has no identifier column, unusable")
            continue
        df = df.rename(columns=ren)
        keep = [c for c in ("decision_number", "decision_date", "amcu_body", "firm_name",
                            "code", "court_case", "court_outcome") if c in df.columns]
        df = df[keep].copy()
        df["snapshot_date"] = d
        frames.append(df)
        print(f"  {d:%Y-%m-%d} parsed: {len(df):,} rows")

    if not frames:
        print("no usable new snapshot")
        return

    new = pd.concat(frames, ignore_index=True)
    new["code"] = new["code"].map(clean_code)
    new = new[new["code"] != ""]
    new["decision_date"] = pd.to_datetime(new["decision_date"], errors="coerce",
                                      dayfirst=True, format="mixed")
    new = new[new["decision_date"].notna()]
    new["body_norm"] = new["amcu_body"].map(norm_body)
    key = ["decision_number", "decision_date", "body_norm", "code"]
    new = new.drop_duplicates(subset=key)

    old = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    old["decision_date"] = pd.to_datetime(old["decision_date"], errors="coerce")
    old = old[old["decision_date"].notna()]
    old["body_norm"] = old["body_norm"].fillna("")

    def k(df: pd.DataFrame) -> pd.Series:
        return (df["decision_number"].astype(str) + "|"
                + df["decision_date"].dt.strftime("%Y-%m-%d") + "|"
                + df["body_norm"].astype(str) + "|" + df["code"].astype(str))

    new["k"], old["k"] = k(new), k(old)
    seen = set(old["k"])
    added = new[~new["k"].isin(seen)]

    print(f"\n=== delta against the committed register ({len(old):,} rows) ===")
    print(f"  rows in the two new snapshots      : {len(new):,}")
    print(f"  of those, NOT already in the register: {len(added):,}")
    if len(added):
        print(f"  their decision dates               : "
              f"{added['decision_date'].min():%Y-%m-%d} .. "
              f"{added['decision_date'].max():%Y-%m-%d}")
        inwin = added[added["decision_date"] <= LABEL_END]
        print(f"  dated on or before {LABEL_END:%Y-%m-%d} (could change F1): "
              f"**{len(inwin):,}**")
        print(f"  distinct new firms                 : {added['code'].nunique():,}")
        print("\n  new rows by year:")
        print(added["decision_date"].dt.year.value_counts().sort_index().to_string())

    # court outcomes are mutable: did any existing row gain or change one?
    om = old.set_index("k")["court_outcome"].fillna("").astype(str)
    nm = new.set_index("k")["court_outcome"].fillna("").astype(str) if "court_outcome" in new \
        else pd.Series(dtype=str)
    both = [x for x in nm.index if x in om.index]
    gained = [x for x in both if om[x].strip() in ("", "nan") and nm[x].strip() not in ("", "nan")]
    changed = [x for x in both
               if om[x].strip() not in ("", "nan") and nm[x].strip() not in ("", "nan")
               and om[x].strip() != nm[x].strip()]
    print(f"\n=== court outcomes on decisions already in the register ===")
    print(f"  rows present in both                : {len(both):,}")
    print(f"  gained a court outcome              : {len(gained):,}")
    print(f"  court outcome text changed          : {len(changed):,}")

    out = HERE / "snapshot_delta.csv"
    added.drop(columns=["k"]).to_csv(out, index=False, encoding="utf-8")
    print(f"\nwrote {out.name}")
    print("\nNothing committed was overwritten. If the in-window count above is 0, every")
    print("figure in docs/cartel/ stands and the coverage claim becomes 267 of 267.")


if __name__ == "__main__":
    main()
