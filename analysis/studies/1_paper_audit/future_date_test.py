# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Why does the pipeline throw away a third of its own label rows?

`papers/cartel-screening/results/metrics.json` -> `labels_amcu` records, without comment in the
generated report:

    decision_firm_rows        6320
    rows_dropped_future_dated 3198

So 3,198 of the 9,518 parsed decision-firm rows (33.6%) were discarded by this guard in
`src/cartel/labels.py`:

    future = allrows["decision_date"] > allrows["snapshot_date"] + pd.Timedelta(days=7)

The guard is sound in principle - a decision cannot be listed before it is taken - but it depends
entirely on `snapshot_date` being right, and `snapshot_date` is derived from the resource name:

    m = re.search(r"(\\d{2})[._](\\d{2})[._](\\d{4})", r["name"] + " " + r["url"])
    df["snapshot_date"] = (pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}") if m else
                           pd.to_datetime(r.get("last_modified") or r.get("created")))

Two things can go wrong, and both are checkable against the live catalogue:

  1. the separator. The regex accepts only "." and "_". A name that writes the date with "-" or
     "/" does not match, and the code silently falls back to the portal's `last_modified` /
     `created` timestamp, which the comment one line above calls unreliable.
  2. the first match wins. `name + " " + url` is searched as one string, so a dd_mm_yyyy-looking
     run of digits anywhere in the URL is taken as the snapshot date.

This script resolves every resource in the dataset and reports, per resource, the date the
pipeline's regex would pick, the date a permissive regex picks, and the portal timestamp - then
counts how many resources the pipeline would mis-date and in which direction.

Public read-only API. No credentials, no warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

API = ("https://data.gov.ua/api/3/action/package_show"
       "?id=1b98d102-0b52-44ba-882f-5f6a559ff81c")
UA = {"User-Agent": "curl/8.7.1"}

PIPELINE_RE = re.compile(r"(\d{2})[._](\d{2})[._](\d{4})")          # labels.py, verbatim
PERMISSIVE_RE = re.compile(r"(\d{2})[._\-/](\d{2})[._\-/](\d{4})")   # also accepts - and /


def get(url: str, tries: int = 6) -> dict:
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == tries - 1:
                raise
            time.sleep(min(120, 10 * 2 ** i))
    raise RuntimeError("unreachable")


def as_date(m: re.Match | None) -> pd.Timestamp | None:
    if not m:
        return None
    try:
        return pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}")
    except ValueError:
        return None


def main() -> None:
    pkg = get(API)["result"]
    res = [r for r in pkg["resources"] if str(r.get("format", "")).upper().startswith("XLS")]
    print(f"XLS resources listed: {len(res)}")

    rows = []
    for r in res:
        hay = (r.get("name") or "") + " " + (r.get("url") or "")
        pipe = as_date(PIPELINE_RE.search(hay))
        perm = as_date(PERMISSIVE_RE.search(r.get("name") or ""))
        portal = r.get("last_modified") or r.get("created")
        portal = pd.to_datetime(portal, errors="coerce")
        if portal is not None and getattr(portal, "tz", None) is not None:
            portal = portal.tz_localize(None)
        rows.append({"id": r["id"], "name": (r.get("name") or "")[:80],
                     "pipeline_date": pipe, "name_date": perm, "portal_date": portal})

    df = pd.DataFrame(rows)
    n = len(df)
    no_match = df["pipeline_date"].isna()
    print(f"\n=== does the pipeline's regex find a date in the resource name/url? ===")
    print(f"  matched                        : {n - int(no_match.sum()):>4} of {n}")
    print(f"  NO match -> falls back to the portal timestamp : {int(no_match.sum()):>4}")

    both = df[df["pipeline_date"].notna() & df["name_date"].notna()]
    disagree = both[both["pipeline_date"] != both["name_date"]]
    print(f"\n=== when both regexes match, do they agree? ===")
    print(f"  compared  : {len(both)}")
    print(f"  disagree  : {len(disagree)}")
    if len(disagree):
        print("  the pipeline picked a different date from the one written in the name:")
        for _, r in disagree.head(10).iterrows():
            print(f"    pipeline {r['pipeline_date']:%Y-%m-%d}  name {r['name_date']:%Y-%m-%d}"
                  f"   {r['name']}")

    # how far off is the fallback, where we can tell from the name what the right answer is
    fb = df[no_match & df["name_date"].notna() & df["portal_date"].notna()].copy()
    print(f"\n=== where the fallback is used, is the portal timestamp right? ===")
    if len(fb):
        fb["err_days"] = (fb["portal_date"] - fb["name_date"]).dt.days
        early = int((fb["err_days"] < -7).sum())
        print(f"  resources using the fallback with a checkable name date : {len(fb)}")
        print(f"  portal timestamp EARLIER than the name date by > 7 days : {early}")
        print(f"  median error (portal - name), days                      : "
              f"{fb['err_days'].median():.0f}")
        print("  A portal timestamp earlier than the real snapshot date makes every decision in")
        print("  that file look future-dated, and the guard deletes it.")
    else:
        print("  no resource both falls back and carries a checkable date in its name")

    out = Path(__file__).resolve().parent / "snapshot_date_audit.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"\nwrote {out.name}")

    print("\n=== what this does and does not establish ===")
    print("  Establishes: whether the pipeline's snapshot_date derivation can fail, and how")
    print("  often, on the live catalogue. Does NOT establish that this is the cause of all")
    print("  3,198 dropped rows - that needs the pipeline's own parsed snapshots, which are")
    print("  not in the repository. The independent parse in data/amcu/parse_amcu.py takes the")
    print("  snapshot date from the resource name with the permissive pattern and applies no")
    print("  future-date guard, and its register spans 2018-04-24 to 2026-09-24 with no")
    print("  implausible dates, so no comparable loss occurs there.")


if __name__ == "__main__":
    main()
