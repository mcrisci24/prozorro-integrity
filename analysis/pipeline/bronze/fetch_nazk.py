# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Download the NAZK register of adjudicated corruption offences from data.gov.ua.

Єдиний державний реєстр осіб, які вчинили корупційні або пов'язані з корупцією
правопорушення: the state register of persons who committed corruption or
corruption-related offences, maintained by NAZK.

  dataset  560e5f5d-0b8b-491e-a0b1-72eb08602edc
  licence  Creative Commons Attribution
  live API https://corruptinfo.nazk.gov.ua/ep/1.0/corrupt/getAllData

Why this register matters here. Everything this project has labelled so far is either a
DASU monitoring, which is an auditor finding a buyer broke a procurement rule, or an
AMCU decision, which is an adjudicated finding of concerted action between firms.
Neither is a criminal conviction, and the question of whether any of our labels
correspond to criminal corruption has been open since the first meeting. This register
is the first source encountered that records court decisions against named individuals,
and it separates them from disciplinary sanctions in its own data.

What it does not contain, checked rather than assumed: no EDRPOU, no RNOKPP, no tax
number, no place of work, and no legal entities at all. Every record is a natural
person identified by a three-part name. Any join is therefore a name join, with all the
collision risk that implies. See C9b for why that is survivable and how far.

    py -3.12 analysis/run.py fetch_nazk
    py -3.12 analysis/run.py fetch_nazk --live    try the live API instead

The live API is slow and has timed out here; the dated snapshots on data.gov.ua are the
reliable path.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DATA  # noqa: E402

import argparse
import json
import ssl
import urllib.request

NAZK = DATA / "nazk"
DATASET = "560e5f5d-0b8b-491e-a0b1-72eb08602edc"
API = f"https://data.gov.ua/api/3/action/package_show?id={DATASET}"
LIVE = "https://corruptinfo.nazk.gov.ua/ep/1.0/corrupt/getAllData"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def ctx():
    """data.gov.ua's certificate chain is intermittently incomplete, so verification
    is relaxed here. Acceptable because we are downloading a public register and
    checking nothing secret; not a pattern to copy into anything that authenticates.
    """
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    return c


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--live", action="store_true", help="hit the NAZK API directly")
    ap.add_argument("--list", action="store_true", help="show resources, download none")
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()

    NAZK.mkdir(parents=True, exist_ok=True)
    c = ctx()

    if a.live:
        print(f"GET {LIVE}")
        rq = urllib.request.Request(LIVE, headers={"User-Agent": UA})
        with urllib.request.urlopen(rq, timeout=a.timeout, context=c) as r:
            b = r.read()
        out = NAZK / "nazk_live.json"
        out.write_bytes(b)
        print(f"  {len(b) / 1048576:.1f} MB -> {out}")
        return

    rq = urllib.request.Request(API, headers={"User-Agent": UA})
    meta = json.load(urllib.request.urlopen(rq, timeout=120, context=c))["result"]
    print(f"dataset : {meta['title'][:88]}")
    print(f"licence : {meta.get('license_title')}\n")

    # The dataset carries several formats; we want JSON. Sorting by modification
    # date and taking the last one gives the most recent snapshot the portal holds.
    #
    # Worth knowing: the live API and the dated snapshots DISAGREE. The API returns
    # about 31k records running to the present, the 2024 snapshot about 50k. Neither
    # is a superset. nazk_join.py therefore unions every file in data/bronze/nazk and
    # deduplicates on the register's own record id, so download both.
    js = [r for r in meta["resources"] if (r.get("format") or "").upper() == "JSON"]
    js.sort(key=lambda r: r.get("last_modified") or r.get("created") or "")
    if a.list:
        for r in meta["resources"]:
            print(f"  {(r.get('format') or '?'):<5} "
                  f"{(r.get('last_modified') or r.get('created') or '')[:10]}  "
                  f"{(r.get('name') or '')[:44]}")
        return
    if not js:
        print("  no JSON resource found; run with --list")
        return

    r = js[-1]
    stamp = (r.get("last_modified") or r.get("created") or "undated")[:10]
    out = NAZK / f"nazk_{stamp}.json"
    if out.exists():
        print(f"  have {out.name}  {out.stat().st_size / 1048576:.1f} MB")
    else:
        print(f"  get  {out.name} ...", end="", flush=True)
        rq = urllib.request.Request(r["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(rq, timeout=a.timeout, context=c) as resp:
            b = resp.read()
        out.write_bytes(b)
        print(f" {len(b) / 1048576:.1f} MB")

    (NAZK / "SOURCE.json").write_text(json.dumps(
        {"dataset_id": DATASET, "api": API, "live_api": LIVE,
         "licence": meta.get("license_title"),
         "snapshot": out.name, "resource_id": r["id"], "url": r["url"],
         "upstream_modified": r.get("last_modified")},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nwrote {NAZK / 'SOURCE.json'}")
    print("next: analysis/nazk/nazk_join.py")


if __name__ == "__main__":
    main()
