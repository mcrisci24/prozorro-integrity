# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""INGEST -> BRONZE: download every weekly snapshot of the AMCU bid-rigging register.

WHY THIS SCRIPT HAS TO EXIST AT ALL, which is the interesting part.

AMCU is Ukraine's Anti-Monopoly Committee. When they rule that firms rigged a tender,
that decision goes into a published register. The problem: AMCU only publishes a
ROLLING WINDOW of roughly the last three years. There is no archive, no "give me
everything since 2018" endpoint. If you download their file today you get 2023 onward
and the earlier decisions are simply gone from the page.

But data.gov.ua keeps every WEEKLY snapshot they ever published, each one a separate
resource with its own URL. So the history is recoverable: download all ~300 weekly
files and stack them. Overlapping weeks repeat the same decisions, which
pipeline/silver/parse_amcu.py then deduplicates.

That is how we ended up with a register spanning 2018-04 to 2026-09 instead of the
three years AMCU will hand you. It is also why, when somebody in the meeting said the
three-year limit "really screws us", the answer was that it was already solved.

Dataset: data.gov.ua 1b98d102-0b52-44ba-882f-5f6a559ff81c
  "Зведені відомості про рішення органів Комітету про визнання вчинення суб'єктами
   господарювання ... спотворення результатів торгів"
  (Consolidated information on Committee decisions finding distortion of tender results)

WHY IT IS DELIBERATELY SLOW. An earlier attempt got 144 of 264 snapshots and lost 84
to data.gov.ua throttling. Hammering the server does not work. This version sleeps
between every request, backs off exponentially on a 429, and writes a per-file status
to a manifest so an interrupted run resumes instead of starting over.

OUTPUT:
  data/bronze/amcu/snapshots/   one .xlsx per weekly snapshot, named by URL hash
  data/bronze/amcu/manifest.json  url -> {status, filename, bytes, sha256, date}

The manifest is the provenance record. Every row in the final register can be traced
back to the exact file it came from and that file checked against its hash. Do not
delete it.

    py -3.12 analysis/run.py fetch_amcu

NOTE: this needs scratch/amcu_resources.json, the listing of all ~300 resource URLs
from the data.gov.ua API, which is not committed. The finished register IS committed,
so you only need to run this if you are refreshing the data.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_AMCU, SCRATCH  # noqa: E402

import hashlib
import json
import random
import time
import urllib.error
import urllib.request

RAW = BRONZE_AMCU / "snapshots"           # where the .xlsx files land
MANIFEST = BRONZE_AMCU / "manifest.json"  # what we fetched, when, and its hash
RESOURCES = SCRATCH / "amcu_resources.json"   # the list of URLs to go and get

# data.gov.ua returns HTTP 403 to urllib's default User-Agent. Pretending to be a
# browser is the only thing it wants; there is no auth or key involved.
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

BASE_DELAY = 1.6        # seconds to wait between requests, always, not just on error
MAX_RETRIES = 4         # attempts per file before giving up and recording the failure


def safe_name(name: str, url: str) -> str:
    """Turn a URL into a stable, filesystem-safe filename.

    Snapshot names from the portal repeat week to week, contain Cyrillic, and are
    full of punctuation Windows will not accept in a path. Hashing the URL gives a
    name that is unique, stable across runs (so resume works), and safe everywhere.
    """
    h = hashlib.sha1(url.encode()).hexdigest()[:10]
    ext = ".xls" if url.lower().endswith(".xls") else ".xlsx"
    return f"{h}{ext}"


def load_manifest() -> dict:
    """Previous run's record, or empty on a first run."""
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {}


def save_manifest(m: dict) -> None:
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> None:
    if not RESOURCES.exists():
        raise SystemExit(
            f"{RESOURCES} is missing. It is the list of ~300 snapshot URLs from the\n"
            f"data.gov.ua API and it is not committed. The finished register is, so\n"
            f"you only need this if you are refreshing the data.")
    RAW.mkdir(parents=True, exist_ok=True)

    resources = json.loads(RESOURCES.read_text(encoding="utf-8"))
    man = load_manifest()

    # Resume: anything already marked ok in the manifest is skipped. This is what
    # makes it safe to Ctrl-C a run that is being throttled and come back later.
    todo = [r for r in resources if man.get(r["url"], {}).get("status") != "ok"]
    print(f"{len(resources)} snapshots total, "
          f"{len(resources) - len(todo)} already downloaded, {len(todo)} to fetch",
          flush=True)

    ok = fail = 0
    for i, r in enumerate(todo, 1):
        url = r["url"]
        dest = RAW / safe_name(r.get("name") or "", url)

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                body = fetch(url)
                dest.write_bytes(body)
                # Record everything needed to verify this file later: its hash, its
                # size, the portal's own name and publication date.
                man[url] = {
                    "status": "ok", "file": dest.name, "bytes": len(body),
                    "name": r.get("name"), "created": r.get("created"),
                    "sha256": hashlib.sha256(body).hexdigest(),
                }
                ok += 1
                break

            except urllib.error.HTTPError as e:
                # 429 is rate limiting, 5xx is the portal having a bad day. Both are
                # worth retrying with exponential backoff plus a random jitter, so a
                # batch of retries does not all land at the same instant.
                if e.code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                    time.sleep(delay_for(attempt))
                    continue
                # A 404 or a persistent 429 gets recorded and we move on. Recording
                # the failure rather than crashing is the point: you can see at the
                # end exactly which files are missing and why.
                man[url] = {"status": f"http_{e.code}", "name": r.get("name")}
                fail += 1
                break

            except Exception as e:  # noqa: BLE001 - timeouts, resets, DNS, the lot
                if attempt < MAX_RETRIES:
                    time.sleep(delay_for(attempt))
                    continue
                man[url] = {"status": type(e).__name__, "name": r.get("name")}
                fail += 1
                break

        # Checkpoint every ten files so an interrupted run loses almost nothing.
        if i % 10 == 0:
            save_manifest(man)
            print(f"  {i}/{len(todo)}  ok={ok} fail={fail}", flush=True)

        # Polite delay on EVERY request, not just after an error. This is the single
        # change that took the success rate from 144/264 to near complete.
        time.sleep(BASE_DELAY + random.random() * 0.6)

    save_manifest(man)
    done = sum(1 for v in man.values() if v.get("status") == "ok")
    print(f"\nDONE. {done}/{len(resources)} snapshots retrieved "
          f"({done / len(resources):.1%}). This run: ok={ok} fail={fail}", flush=True)

    # If anything failed, say what kind of failure so it is obvious whether to just
    # rerun (throttling) or go and look at the portal (404s).
    bad = {u: v for u, v in man.items() if v.get("status") != "ok"}
    if bad:
        from collections import Counter
        print("failure modes:",
              Counter(v["status"] for v in bad.values()).most_common())
        print("Rerunning picks up only the failures.")


def delay_for(attempt: int) -> float:
    """Exponential backoff with jitter: ~3s, ~6s, ~13s, ~26s."""
    return BASE_DELAY * (2 ** attempt) + random.random()


if __name__ == "__main__":
    main()
