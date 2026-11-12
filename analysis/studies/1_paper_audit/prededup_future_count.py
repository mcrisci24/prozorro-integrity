# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Count future-dated rows BEFORE deduplication, so the 3,198 figure has a denominator.

`labels_amcu` in the shipped run reports `rows_dropped_future_dated = 3198` next to
`decision_firm_rows = 6320`. Those two are not comparable: 6,320 is the count AFTER the union
over snapshots is deduplicated, while 3,198 counts row-snapshot pairs before dedup. Each weekly
snapshot re-lists a rolling ~3-year window, so the pre-dedup total is tens of thousands of rows
and the 3,198 is a much smaller share than a naive 3198/(3198+6320) suggests.

This re-reads the 265 downloaded snapshots and reports, on the same pre-dedup grain:
  total row-snapshot pairs with a usable code and date,
  how many have decision_date > snapshot_date + 7 days,
  and whether the loss concentrates in a few files.

That gives the denominator the pipeline's own metric is missing, and makes the two runs
comparable.

Read-only, local. Re-reads Excel, so it takes a few minutes.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import re

import warnings
from pathlib import Path

import pandas as pd

HERE = AMCU
SNAP = HERE / "snapshots"
NAME_RE = re.compile(r"(\d{2})[._\-/](\d{2})[._\-/](\d{4})")
URL_RE = re.compile(r"/(\d{4})-(\d{2})-(\d{2})_")

warnings.filterwarnings("ignore")

# header map and code cleaning, mirroring data/amcu/parse_amcu.py (which is a script, not a
# module, so it cannot be imported without re-running the whole parse)
CANON = {
    "decisionnumber": "decision_number", "dateofdecision": "decision_date",
    "structuralunit": "amcu_body", "theentitythatcommittedtheviolation": "firm_name",
    "identifier": "code", "courtcasenumber": "court_case",
    "thecontentofthecourtdecision": "court_outcome", "notes": "notes",
    "номеррішення": "decision_number", "датарішення": "decision_date",
    "субєктгосподарювання": "firm_name", "ідентифікатор": "code", "кодєдрпоу": "code",
}


def norm_header(h) -> str:
    import unicodedata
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
    if len(s) == 7:
        s = "0" + s
    return s


def read_snapshot(path: Path) -> pd.DataFrame | None:
    df = pd.read_excel(path, dtype=str)
    ren = {c: CANON[norm_header(c)] for c in df.columns if norm_header(c) in CANON}
    if "code" not in ren.values() or "decision_date" not in ren.values():
        return None
    df = df.rename(columns=ren)
    df = df[[c for c in ("decision_date", "code") if c in df.columns]].copy()
    df["code"] = df["code"].map(clean_code)
    return df[df["code"] != ""]


def snapshot_dates() -> dict[str, pd.Timestamp]:
    man = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    out: dict[str, pd.Timestamp] = {}
    for url, r in man.items():
        if r.get("status") != "ok" or not r.get("file"):
            continue
        d = None
        m = NAME_RE.search(r.get("name") or "")
        if m:
            try:
                d = pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}")
            except ValueError:
                d = None
        if d is None:
            m = URL_RE.search(url)
            if m:
                d = pd.Timestamp(f"{m[1]}-{m[2]}-{m[3]}")
        if d is not None:
            out[r["file"]] = d
    return out


def main() -> None:


    snap = snapshot_dates()
    files = sorted(SNAP.glob("*.xls*"))
    print(f"snapshots on disk: {len(files)}")

    rows = []
    unusable = 0
    for i, f in enumerate(files, 1):
        if i % 40 == 0:
            print(f"  {i}/{len(files)}")
        try:
            df = read_snapshot(f)
        except Exception:                           # noqa: BLE001 - no identifier column
            unusable += 1
            continue
        if df is None or not len(df):
            unusable += 1
            continue
        sd = snap.get(f.name)
        if sd is None:
            continue
        d = pd.to_datetime(df["decision_date"], errors="coerce")
        ok = d.notna()
        rows.append({"src": f.name, "snapshot_date": sd, "rows": int(ok.sum()),
                     "future": int((d[ok] > sd + pd.Timedelta(days=7)).sum()),
                     "max_lag": float((d[ok] - sd).dt.days.max()) if ok.any() else float("nan")})

    by = pd.DataFrame(rows)
    tot, fut = int(by["rows"].sum()), int(by["future"].sum())
    print(f"\nunusable snapshots (no identifier column): {unusable}")
    print("\n=== pre-dedup grain, independent parse of the same register ===")
    print(f"  row-snapshot pairs with code + date : {tot:,}")
    print(f"  decision_date > snapshot_date + 7d  : {fut:,} ({fut / tot:.2%})")
    print("\n=== the shipped pipeline, same grain, its own parse ===")
    print("  rows_dropped_future_dated           : 3,198")
    print("  decision_firm_rows kept (post-dedup): 6,320")
    print("  pre-dedup denominator               : not reported")
    if tot:
        print(f"\n  If the pipeline's 144 snapshots carried pairs at the rate measured here")
        print(f"  ({tot / max(1, len(by)):,.0f} per snapshot), its pre-dedup total would be about")
        print(f"  {tot / max(1, len(by)) * 144:,.0f}, making 3,198 roughly "
              f"{3198 / (tot / max(1, len(by)) * 144):.1%} of its rows against "
              f"{fut / tot:.2%} here.")

    print("\n=== does the loss concentrate? ===")
    bad = by[by["future"] > 0]
    print(f"  snapshots with any future-dated row : {len(bad)} of {len(by)}")
    if len(bad):
        print(f"  worst file: {bad.sort_values('future', ascending=False).iloc[0].to_dict()}")

    out = HERE / "prededup_future_by_snapshot.csv"
    by.to_csv(out, index=False, encoding="utf-8")
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
