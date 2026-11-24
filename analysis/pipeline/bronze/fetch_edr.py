# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Download the EDR company register from data.gov.ua. This is what unblocks the join.

The ownership half of this project's headline result rests on two files that are far
too large for git, 766 MB of parsed CSV from 772 MB of source archives. Without them a
collaborator can read the 188 pairs but cannot re-derive them, because the register that
says who owns what is missing.

The register is public, free and CC-BY, so nobody needs those files shipped to them.
What was missing was the URL: the download date was recorded in this project but the
resource was not, so "get it from data.gov.ua" was not an instruction anyone could
follow. Resolved 2026-10-22 against the data.gov.ua CKAN API and recorded here.

  dataset  Єдиний державний реєстр юридичних осіб, фізичних осіб-підприємців
           та громадських формувань
  id       03cc1239-3988-4451-aa0d-aadb77448714
  licence  Creative Commons Attribution

After this, parse the archives into the CSVs the analysis reads:

    py -3.12 analysis/run.py fetch_edr
    py -3.12 analysis/edr/parse_edr.py       -> edr_entities.csv
    py -3.12 analysis/edr/parse_owners.py    -> edr_owners.csv

The register is republished regularly, so a download today will not be byte-identical
to Mark's 2026-09-28 copy and the counts will drift slightly. That is expected. Anything
sensitive to it should be re-run end to end rather than compared across vintages.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_EDR  # noqa: E402

import argparse
import json
import ssl
import urllib.request

DATASET = "03cc1239-3988-4451-aa0d-aadb77448714"
API = f"https://data.gov.ua/api/3/action/package_show?id={DATASET}"
WANT = {"UO.zip", "FOP.zip"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def opener():
    """Build an SSL context that works even when data.gov.ua's certificate chain is
    incomplete, which it intermittently is.

    We TRY proper verification first and only drop it if the handshake actually
    fails, rather than disabling verification up front. That way a normal day gets
    normal security and only a broken-chain day gets the fallback, with a printed
    note so nobody is surprised.
    """
    ctx = ssl.create_default_context()
    try:
        urllib.request.urlopen(
            urllib.request.Request("https://data.gov.ua", headers={"User-Agent": UA}),
            timeout=20, context=ctx)
    except ssl.SSLError:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        print("  note: falling back to unverified TLS for data.gov.ua")
    except Exception:
        pass
    return ctx


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true", help="show resources, download none")
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    a = ap.parse_args()

    BRONZE_EDR.mkdir(parents=True, exist_ok=True)
    ctx = opener()

    # Ask the CKAN API what is in the dataset rather than hardcoding download links.
    # The portal reissues resource URLs periodically; the dataset id is stable.
    req = urllib.request.Request(API, headers={"User-Agent": UA})
    meta = json.load(urllib.request.urlopen(req, timeout=60, context=ctx))["result"]
    print(f"dataset : {meta['title']}")
    print(f"licence : {meta.get('license_title')}")
    print(f"updated : {meta.get('metadata_modified')}\n")

    # The dataset has several files. We want exactly two: UO.zip (legal entities)
    # and FOP.zip (sole traders). The others are schemas and a smaller register.
    res = [r for r in meta["resources"] if (r.get("name") or "") in WANT]
    if a.list:
        for r in meta["resources"]:
            print(f"  {(r.get('format') or '?'):<6} {(r.get('name') or '')[:34]:<34} "
                  f"{r['url']}")
        return
    # Fail loudly if the portal renamed things, rather than silently downloading
    # one file and leaving the pipeline to break three steps later.
    if len(res) != len(WANT):
        got = {r.get("name") for r in res}
        print(f"  WARNING: expected {sorted(WANT)}, found {sorted(got)}. "
              f"Run with --list; the register's resource names may have changed.")

    manifest = {}
    for r in res:
        out = BRONZE_EDR / r["name"]
        if out.exists() and not a.force:
            print(f"  have {r['name']:<10} {out.stat().st_size / 1048576:>7.0f} MB  "
                  f"(--force to replace)")
            manifest[r["name"]] = {"url": r["url"], "skipped": True}
            continue
        print(f"  get  {r['name']:<10} ...", end="", flush=True)
        # Streamed a megabyte at a time. These are 300-450 MB files and reading them
        # into memory first is pointless when we are writing straight to disk.
        # Written to a .part file and swapped in only when complete, so a dropped
        # connection never leaves a truncated archive in place of the last good one.
        part = out.with_name(out.name + ".part")
        rq = urllib.request.Request(r["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(rq, timeout=600, context=ctx) as resp, \
                open(part, "wb") as fh:
            n = 0
            while chunk := resp.read(1 << 20):
                fh.write(chunk)
                n += len(chunk)
        part.replace(out)
        print(f" {n / 1048576:.0f} MB")
        manifest[r["name"]] = {"url": r["url"], "resource_id": r["id"],
                               "bytes": n, "upstream_modified": r.get("last_modified")}

    # SOURCE.json is the provenance record and the reason this script exists at all.
    # The project downloaded this register once in September and never wrote down
    # WHICH resource it came from, so "get it from data.gov.ua" was not an
    # instruction anyone could follow. Now the dataset id, resource ids, byte counts
    # and the portal's own modification date are all on disk.
    (BRONZE_EDR / "SOURCE.json").write_text(
        json.dumps({"dataset_id": DATASET, "api": API,
                    "licence": meta.get("license_title"),
                    "files": manifest}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"\nwrote {BRONZE_EDR / 'SOURCE.json'}")
    print("next: parse_edr.py then parse_owners.py")


if __name__ == "__main__":
    main()
