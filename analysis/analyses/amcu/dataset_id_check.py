# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Which data.gov.ua dataset is the AMCU register, and does it explain the early-2018 gap?

`C1_register_rebuild.md` section 2 records a gap running against the rebuild: the paper's label
range starts 2018-01-08, the rebuild starts 2018-04-24. The rebuild is otherwise strictly wider
(265 of 265 snapshots against 144 of 264), so this one difference has to be explained before the
coverage claim can be stated cleanly.

The obvious candidate is that the two are not the same dataset. The study config names
`2d328664-7603-4a6e-acf2-15afb4e47c15`; the rebuild pulled
`1b98d102-0b52-44ba-882f-5f6a559ff81c`. This asks the catalogue which is which, and compares
the resource lists: count, title, and the date range implied by each resource's own name.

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

API = "https://data.gov.ua/api/3/action/package_show?id={}"
UA = {"User-Agent": "curl/8.7.1"}
IDS = {
    "study.yaml (papers/cartel-screening/config)": "2d328664-7603-4a6e-acf2-15afb4e47c15",
    "rebuild (data/amcu/fetch_amcu.py)": "1b98d102-0b52-44ba-882f-5f6a559ff81c",
}
DATE_IN_NAME = re.compile(r"(\d{2})[.\-/](\d{2})[.\-/](\d{4})")


def get(url: str, tries: int = 6) -> dict:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == tries - 1:
                raise
            time.sleep(min(120, 10 * 2 ** i))
    raise RuntimeError("unreachable")


def main() -> None:
    summary = {}
    for label, pid in IDS.items():
        print(f"\n=== {label} ===\n  id {pid}")
        try:
            d = get(API.format(pid))
        except Exception as e:                       # noqa: BLE001
            print(f"  FAILED: {type(e).__name__}: {e}")
            summary[label] = None
            continue
        if not d.get("success"):
            print(f"  catalogue returned success=false: {str(d)[:200]}")
            summary[label] = None
            continue
        res = d["result"]
        resources = res.get("resources", [])
        dates = []
        for r in resources:
            m = DATE_IN_NAME.search(r.get("name", "") or "")
            if m:
                dates.append(f"{m.group(3)}-{m.group(2)}-{m.group(1)}")
        dates.sort()
        print(f"  title       : {res.get('title', '')[:150]}")
        print(f"  notes       : {(res.get('notes') or '')[:200]}")
        print(f"  modified    : {res.get('metadata_modified')}")
        print(f"  resources   : {len(resources)}")
        if dates:
            print(f"  snapshot names span : {dates[0]} .. {dates[-1]}  ({len(dates)} dated)")
        summary[label] = {
            "id": pid, "title": res.get("title", ""), "n_resources": len(resources),
            "first_dated": dates[0] if dates else None,
            "last_dated": dates[-1] if dates else None,
        }

    a, b = list(summary.values())
    print("\n=== verdict ===")
    if a is None or b is None:
        print("  One id did not resolve, so this cannot be settled from the catalogue alone.")
        return
    if a["id"] != b["id"] and a["title"].strip() == b["title"].strip():
        print("  Same title, different ids: the register has been republished under a new")
        print("  dataset id. Whichever id a run used, the resource lists must be compared")
        print("  rather than assumed equivalent.")
    elif a["title"].strip() != b["title"].strip():
        print("  DIFFERENT DATASETS. The study config and the rebuild are not pulling the same")
        print("  register, so neither coverage figure is comparable to the other until the")
        print("  resource lists are reconciled. This is the first candidate explanation for")
        print("  the 2018-01-08 vs 2018-04-24 difference in label range.")
    print(f"  study id  : {a['n_resources']} resources, names span "
          f"{a['first_dated']} .. {a['last_dated']}")
    print(f"  rebuild id: {b['n_resources']} resources, names span "
          f"{b['first_dated']} .. {b['last_dated']}")


if __name__ == "__main__":
    main()
