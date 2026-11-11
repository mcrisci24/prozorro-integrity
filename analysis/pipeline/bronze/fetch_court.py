# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Download the Unified State Register of Court Decisions, one year per archive.

Єдиний державний реєстр судових рішень, published on data.gov.ua as one ZIP per year,
CC-BY. About 240 MB compressed, 1.2 GB expanded, and the expanded part is a single
tab-separated `documents.csv` plus five small reference tables.

It is METADATA, not text: doc id, court, judgment form, justice kind, cause category,
case number, dates, judge, and a URL to the full text. The texts themselves live on
od.reyestr.court.gov.ua as individual RTF files, are not rate-limited in testing, and
come down in about 1.6 seconds each.

Two things established by sampling before anyone invests in a full sweep (see C11):

  * Individual names in published decisions are redacted to ОСОБА_1, ОСОБА_2 and so on,
    in 100% of the criminal verdicts sampled. No person can be identified this way, ever.
  * Legal entities are NOT redacted. Company names appear in 29% of criminal corruption
    verdicts and a parseable EDRPOU in 9%.

    py -3.12 analysis/run.py fetch_court --year 2022
    py -3.12 analysis/run.py fetch_court --list
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DATA  # noqa: E402

import argparse
import json
import ssl
import urllib.parse
import urllib.request

COURT = DATA / "court"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
SEARCH = ("https://data.gov.ua/api/3/action/package_search?q="
          + urllib.parse.quote("Єдиний державний реєстр судових рішень") + "&rows=40")


def ctx():
    c = ssl.create_default_context()
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE
    return c


def catalogue(c):
    """Map year -> the ZIP resource for that year.

    The portal publishes one dataset per year, each titled with the year somewhere
    in the string, so we pull the first four-digit token out of each title rather
    than hardcoding 21 dataset ids that would rot the moment one is reissued.
    """
    d = json.load(urllib.request.urlopen(
        urllib.request.Request(SEARCH, headers={"User-Agent": UA}),
        timeout=120, context=c))["result"]
    out = {}
    for p in d["results"]:
        for ch in p["title"].split():
            # first bare four-digit token in the title is the year
            if ch.isdigit() and len(ch) == 4:
                z = [r for r in p.get("resources", [])
                     if (r.get("format") or "").upper() == "ZIP"]
                if z:
                    out[ch] = z[0]
                break
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year", default="2022")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args()

    COURT.mkdir(parents=True, exist_ok=True)
    c = ctx()
    cat = catalogue(c)

    if a.list:
        print(f"{len(cat)} yearly archives on data.gov.ua:")
        for y in sorted(cat):
            sz = cat[y].get("size")
            print(f"   {y}   {(int(sz) / 1048576):>7.0f} MB" if sz else f"   {y}")
        return

    if a.year not in cat:
        raise SystemExit(f"no archive for {a.year}; --list shows "
                         f"{', '.join(sorted(cat))}")

    r = cat[a.year]
    out = COURT / f"edrsr_{a.year}.zip"
    if out.exists():
        print(f"have {out.name}  {out.stat().st_size / 1048576:.0f} MB")
        return
    # Streamed in 1 MB chunks. Each archive is ~240 MB compressed and expands to
    # about 1.2 GB, and we never unzip it: the analysis scripts read members
    # straight out of the zip so there is only one copy on disk.
    print(f"get {out.name} ...", end="", flush=True)
    rq = urllib.request.Request(r["url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(rq, timeout=a.timeout, context=c) as resp, \
            open(out, "wb") as fh:
        n = 0
        while chunk := resp.read(1 << 20):
            fh.write(chunk)
            n += len(chunk)
    print(f" {n / 1048576:.0f} MB")
    (COURT / f"SOURCE_{a.year}.json").write_text(json.dumps(
        {"year": a.year, "url": r["url"], "resource_id": r.get("id"),
         "bytes": n, "licence": "Creative Commons Attribution"},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("next: analysis/court/court_enforcement_route.py --year " + a.year)


if __name__ == "__main__":
    main()
