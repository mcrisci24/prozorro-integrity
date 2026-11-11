# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""INGEST -> BRONZE: download the full text of every relevant criminal verdict.

The yearly court archives (fetch_court.py) hold metadata only: case number, court,
offence category and a link to the decision text. To find out whether a criminal case
involved public procurement, and which companies it names, we need the text itself.

WHICH VERDICTS. Criminal verdicts (justice kind 2, judgment form 1, вирок) from 2016,
when Prozorro became mandatory, in the offences procurement crime is prosecuted under
when it is prosecuted at all:

    fraud (Art. 190)                     embezzlement / misappropriation (Art. 191)
    offering or taking a bribe (368-369)  trading in influence (369-2)
    abuse of office (364, 364-1)          official forgery (366)
    official negligence (367)             illicit enrichment (368-5)

Bid rigging itself is never in this list: Ukraine handles it through AMCU, not the
criminal courts (C11). These are the related crimes it can overlap with.

That is 48,422 verdicts. Most are not about procurement at all (fraud especially is
mostly consumer fraud), so the procurement filter happens in silver, on the text.

WHAT IS STORED. One gzipped JSON-lines file per year in data/bronze/court/texts/, one
record per verdict: id, case number, court, date, category, and the text. The texts are
exactly as the state publishes them, with every individual already redacted to ОСОБА_n.
Nothing here tries to undo that redaction, and nothing downstream does either.

RESUMABLE. Already-downloaded ids are skipped, so an interrupted run just continues.

    py -3.12 analysis/pipeline/bronze/fetch_court_texts.py              ~3 hours
    py -3.12 analysis/pipeline/bronze/fetch_court_texts.py --year 2022  one year
    py -3.12 analysis/pipeline/bronze/fetch_court_texts.py --count      size it only
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_COURT  # noqa: E402

import argparse
import csv
import gzip
import io
import json
import re
import ssl
import threading
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

from striprtf.striprtf import rtf_to_text

OUT = BRONZE_COURT / "texts"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
FIRST_YEAR = 2016

# offence categories, matched against the register's own category names
RE_OFFENCE = re.compile(
    r"(Шахрайство|Привласнення, розтрата|Зловживання владою або службовим|"
    r"Зловживання повноваженнями|неправомірної вигоди|Зловживання впливом|"
    r"Службове підроблення|Службова недбалість|[Нн]езаконне збагачення)")

_ctx = ssl.create_default_context()
_ctx.check_hostname = False          # the court host's chain is intermittently incomplete
_ctx.verify_mode = ssl.CERT_NONE


def candidates(year: str) -> list[dict]:
    """Every target verdict in one year's archive, with its text URL."""
    z = zipfile.ZipFile(BRONZE_COURT / f"edrsr_{year}.zip")

    def tsv(name):
        return csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8",
                                           errors="replace"), delimiter="\t")

    cats = {r[0]: r[1] for r in tsv("cause_categories.csv") if len(r) >= 2}
    want = {k for k, v in cats.items() if RE_OFFENCE.search(v)}
    rows = tsv("documents.csv")
    ix = {c: i for i, c in enumerate(next(rows))}
    out = []
    for r in rows:
        if len(r) <= ix["doc_url"]:
            continue
        if (r[ix["justice_kind"]] == "2" and r[ix["judgment_code"]] == "1"
                and r[ix["category_code"]] in want
                and r[ix["doc_url"]].startswith("http")):
            out.append({"doc_id": r[ix["doc_id"]], "year": year,
                        "case": r[ix["cause_num"]], "court": r[ix["court_code"]],
                        "date": r[ix["adjudication_date"]].strip('"')[:10],
                        "category": cats[r[ix["category_code"]]],
                        "url": r[ix["doc_url"]]})
    return out


def fetch(rec: dict) -> dict | None:
    for attempt in range(3):
        try:
            req = urllib.request.Request(rec["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60, context=_ctx) as r:
                raw = r.read()
            text = rtf_to_text(raw.decode("cp1251", errors="replace"), errors="ignore")
            rec = {k: v for k, v in rec.items() if k != "url"}
            rec["text"] = " ".join(text.split())
            return rec
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def done_ids(path: _Path) -> set[str]:
    if not path.exists():
        return set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return {json.loads(line)["doc_id"] for line in f}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    years = [a.year] if a.year else sorted(
        p.stem.split("_")[1] for p in BRONZE_COURT.glob("edrsr_*.zip")
        if int(p.stem.split("_")[1]) >= FIRST_YEAR)

    grand = 0
    for y in years:
        cand = candidates(y)
        path = OUT / f"verdicts_{y}.jsonl.gz"
        have = done_ids(path)
        todo = [c for c in cand if c["doc_id"] not in have]
        grand += len(cand)
        print(f"{y}: {len(cand):,} verdicts, {len(have):,} already here, "
              f"{len(todo):,} to fetch", flush=True)
        if a.count or not todo:
            continue

        lock = threading.Lock()
        ok = fail = 0
        t0 = time.time()
        with gzip.open(path, "at", encoding="utf-8") as out, \
                ThreadPoolExecutor(max_workers=a.threads) as ex:
            futures = [ex.submit(fetch, c) for c in todo]
            for i, fut in enumerate(as_completed(futures), 1):
                rec = fut.result()
                with lock:
                    if rec:
                        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        ok += 1
                    else:
                        fail += 1
                if i % 500 == 0:
                    rate = i / (time.time() - t0)
                    print(f"   {y}: {i:,}/{len(todo):,}  ok={ok:,} fail={fail}  "
                          f"{rate:.1f}/s", flush=True)
        print(f"   {y} done: ok={ok:,} fail={fail}", flush=True)
    print(f"\ntotal target verdicts: {grand:,}")


if __name__ == "__main__":
    main()
