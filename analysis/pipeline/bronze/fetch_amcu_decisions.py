# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Fetch the reasoned AMCU bid-rigging decisions, which are the only source of real types.

WHY THIS EXISTS
    The AMCU open-data register is a summary table. Ten columns, no violation type, no
    free text, and a `notes` column filled on 12 of 20,318 rows. There is nothing in it
    to classify, which is why a model cannot be trained to label types of collusion from
    it: there are zero labelled examples and no text to learn from.

    The reasoned decisions are different. Each one explains what the firms actually did,
    and AMCU's own site tags them. The tag `антиконкурентні узгоджені дії`, anti-competitive
    concerted actions, is the bid-rigging tag, and it carries 324 decisions.

HOW IT WORKS
    Three steps, each resumable, because a government site will throttle you and the last
    attempt at this lost 84 of 264 files to exactly that.

      1. page the site's own JSON API for the tag, collecting decision number, date,
         title and page URL
      2. fetch each decision page and pull the PDF link out of it
      3. download the PDFs

    State lives in `amcu_decisions_index.csv`, so interrupting and rerunning picks up
    where it stopped and re-downloads nothing.

WHAT IT IS NOT
    The site tag covers central AMCU decisions. Our register holds 1,774 decisions
    including territorial offices, so this will not cover all of them, and the script
    reports the overlap so the gap is visible rather than assumed.

Polite by construction: one request at a time, a real delay between them, and a browser
user agent because the default urllib one gets a 403.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU  # noqa: E402

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

OUT = AMCU / "decisions"
INDEX = AMCU / "amcu_decisions_index.csv"
BASE = "https://amcu.gov.ua"
TAG = "антиконкурентні узгоджені дії"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
DELAY = 1.5
RE_PDF = re.compile(r'href="(https://amcu\.gov\.ua/static-objects/[^"]+\.pdf)"', re.I)


def get(url: str, tries: int = 3) -> bytes | None:
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Language": "uk,en;q=0.8",
                "X-Requested-With": "XMLHttpRequest"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and i < tries - 1:
                wait = DELAY * (4 ** (i + 1))
                print(f"    {e.code}, backing off {wait:.0f}s", flush=True)
                time.sleep(wait)
                continue
            print(f"    HTTP {e.code} on {url[:70]}")
            return None
        except Exception as e:
            if i < tries - 1:
                time.sleep(DELAY * 3)
                continue
            print(f"    {type(e).__name__} on {url[:70]}")
            return None
    return None


def step_index() -> pd.DataFrame:
    """Page the site's JSON API and collect every decision under the tag."""
    rows, page, last = [], 1, None
    while True:
        url = (f"{BASE}/api/timeline?page={page}&type=acts"
               f"&tag={urllib.parse.quote(TAG)}&lang=uk")
        raw = get(url)
        if raw is None:
            print(f"  page {page} failed, stopping")
            break
        j = json.loads(raw)
        last = last or (j["last_page"][0] if isinstance(j["last_page"], list)
                        else j["last_page"])
        data = j.get("data") or {}
        n_before = len(rows)
        for day, items in data.items():
            for it in items:
                rows.append({
                    "decision_no": it.get("no"), "date": it.get("creation_date"),
                    "title": it.get("title"), "page_url": it.get("url"),
                    "category": it.get("category"),
                    "tags": "|".join(t["name"] for t in it.get("tags", [])),
                    "pdf_url": "", "file": "",
                })
        print(f"  page {page}/{last}: +{len(rows) - n_before} (total {len(rows)})",
              flush=True)
        if page >= last:
            break
        page += 1
        time.sleep(DELAY)
    return pd.DataFrame(rows).drop_duplicates(subset=["page_url"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="stop after N downloads")
    ap.add_argument("--index-only", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    if INDEX.exists():
        df = pd.read_csv(INDEX, dtype=str).fillna("")
        print(f"resuming from {INDEX.name}: {len(df):,} decisions known")
    else:
        print(f"indexing decisions tagged {TAG!r}")
        df = step_index()
        df.to_csv(INDEX, index=False, encoding="utf-8-sig")
        print(f"wrote {INDEX.name}: {len(df):,} decisions")
    if a.index_only:
        return

    # ---- resolve PDF links and download
    todo = df[(df["file"] == "") | (~df["file"].map(lambda f: (OUT / f).exists()
                                                    if f else False))]
    print(f"\n{len(todo):,} still to fetch")
    done = fail = 0
    for i, (idx, r) in enumerate(todo.iterrows(), 1):
        if a.limit and done >= a.limit:
            break
        pdf = r["pdf_url"]
        if not pdf:
            html = get(r["page_url"])
            if html is None:
                fail += 1
                continue
            m = RE_PDF.search(html.decode("utf-8", "replace"))
            if not m:
                print(f"  [{i}] no PDF on {r['page_url'][-50:]}")
                fail += 1
                time.sleep(DELAY)
                continue
            pdf = m.group(1)
            df.at[idx, "pdf_url"] = pdf
            time.sleep(DELAY)

        name = f"{(r['decision_no'] or 'na').replace('/', '_')}_{pdf.rsplit('/', 1)[-1]}"
        path = OUT / name
        if not path.exists():
            blob = get(pdf)
            if blob is None or len(blob) < 1000:
                fail += 1
                time.sleep(DELAY)
                continue
            path.write_bytes(blob)
            time.sleep(DELAY)
        df.at[idx, "file"] = name
        done += 1
        if done % 10 == 0:
            df.to_csv(INDEX, index=False, encoding="utf-8-sig")
            print(f"  [{i}/{len(todo)}] {done} downloaded, {fail} failed", flush=True)

    df.to_csv(INDEX, index=False, encoding="utf-8-sig")
    have = int((df["file"] != "").sum())
    print(f"\ndownloaded {done} this run, {fail} failed")
    print(f"have {have:,} of {len(df):,} decision PDFs in {OUT}")

    # ---- how much of our register does this cover?
    reg = pd.read_csv(AMCU / "amcu_decisions_court.csv", dtype=str)
    site_nos = set(df["decision_no"].dropna().str.strip())
    reg_nos = set(reg["decision_number"].dropna().str.strip())
    print(f"\ncoverage against the register we hold:")
    print(f"  decisions in the register : {len(reg_nos):,}")
    print(f"  decisions on the site tag : {len(site_nos):,}")
    print(f"  numbers appearing in both : {len(site_nos & reg_nos):,}")
    print("  The site tag carries central AMCU decisions. The register also holds")
    print("  territorial office decisions, which is why the overlap is partial.")
    print("\nNext: analysis/run.py classify_decisions")


if __name__ == "__main__":
    main()
