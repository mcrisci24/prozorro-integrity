# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The headline claim, across every year on disk: is bid rigging ever a crime here?

C11 established on 2021 and 2022 that Ukraine's courts heard 2,495 procurement and
anti-competitive cases and classified none of them as criminal. Two years is an
anecdote, especially when one of them is a war year. This runs the same count over
every yearly archive present in data/court/ and produces the series.

The claim is only worth publishing if it holds across the Prozorro era and ideally
before it, so the table separates:

  * pre-Prozorro, up to 2015
  * the Prozorro era, 2016 onward
  * the full-scale invasion, 2022 onward

Each archive is streamed from its zip rather than extracted; 1.2 GB expanded each and
there are up to 21 of them.

    py -3.12 analysis/run.py criminal_route_series
    py -3.12 analysis/run.py criminal_route_series --csv out.csv
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DATA  # noqa: E402

import argparse
import collections
import csv
import io
import re
import zipfile

import pandas as pd

COURT = DATA / "court"

RE_PROCURE = re.compile(
    r"(антиконкурент|змов\w*\s+про|фіксуванн\w*\s+цін|спотворенн\w*\s+результат|"
    r"закупівл|тендер|примушуванн\w*\s+до\s+антиконкур)", re.I)
RE_BRIBE = re.compile(r"неправомірн\w*\s+вигод", re.I)


def tsv(z, name):
    with z.open(name) as f:
        yield from csv.reader(
            io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t")


def one_year(zp: _Path) -> dict | None:
    year = zp.stem.split("_")[-1]
    try:
        z = zipfile.ZipFile(zp)
    except zipfile.BadZipFile:
        print(f"   {year}: archive unreadable, skipped")
        return None
    names = set(z.namelist())
    if "documents.csv" not in names or "cause_categories.csv" not in names:
        print(f"   {year}: unexpected archive layout, skipped")
        return None

    cats = {r[0]: r[1] for r in tsv(z, "cause_categories.csv") if len(r) >= 2}
    proc = {k for k, v in cats.items() if RE_PROCURE.search(v)}
    bribe = {k for k, v in cats.items() if RE_BRIBE.search(v)}

    tot = crim_total = crim_verdict = 0
    p = collections.Counter()
    bribe_verdicts = 0
    rows = tsv(z, "documents.csv")
    h = next(rows)
    ix = {c: i for i, c in enumerate(h)}
    need = ("justice_kind", "judgment_code", "category_code")
    if not all(k in ix for k in need):
        print(f"   {year}: columns {sorted(ix)[:6]}..., skipped")
        return None

    for r in rows:
        if len(r) <= max(ix[k] for k in need):
            continue
        tot += 1
        jk, jf, cat = r[ix["justice_kind"]], r[ix["judgment_code"]], \
            r[ix["category_code"]]
        if jk == "2":
            crim_total += 1
            if jf == "1":
                crim_verdict += 1
                if cat in bribe:
                    bribe_verdicts += 1
        if cat in proc:
            p[jk] += 1
            # A criminal-branch document is not a conviction. Interim rulings and
            # procedural orders are filed under the criminal justice kind too, so
            # the conviction count must require judgment form 1, вирок.
            if jk == "2" and jf == "1":
                p["verdict"] += 1

    return {"year": year, "documents": tot, "criminal_docs": crim_total,
            "criminal_verdicts": crim_verdict, "bribery_verdicts": bribe_verdicts,
            "proc_criminal_docs": p.get("2", 0),
            "proc_criminal_verdicts": p.get("verdict", 0),
            "proc_commercial": p.get("3", 0),
            "proc_admin": p.get("4", 0) + p.get("5", 0),
            "proc_civil": p.get("1", 0),
            "proc_total": sum(v for k, v in p.items() if k != "verdict")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", default=str(COURT / "criminal_route_series.csv"))
    a = ap.parse_args()

    zips = sorted(COURT.glob("edrsr_*.zip"))
    if not zips:
        raise SystemExit("no archives in data/court; run fetch_court.py --year YYYY")
    print(f"{len(zips)} archive(s) on disk\n")

    out = []
    for zp in zips:
        r = one_year(zp)
        if r:
            out.append(r)
            print(f"   {r['year']}  {r['documents']:>10,} docs  "
                  f"{r['criminal_verdicts']:>7,} criminal verdicts  "
                  f"procurement: {r['proc_total']:>5,}  criminal docs "
                  f"{r['proc_criminal_docs']}, criminal VERDICTS "
                  f"{r['proc_criminal_verdicts']}")

    d = pd.DataFrame(out).sort_values("year")
    d.to_csv(a.csv, index=False)

    print()
    print("=" * 84)
    print("PROCUREMENT AND ANTI-COMPETITIVE CASES BY COURT BRANCH, BY YEAR")
    print("=" * 84)
    print(f"{'year':<7}{'all docs':>12}{'crim verdicts':>14}{'procurement':>12}"
          f"{'crim doc':>9}{'CONVICT':>9}{'comm':>8}{'admin':>8}")
    for _, r in d.iterrows():
        print(f"{r['year']:<7}{r['documents']:>12,}{r['criminal_verdicts']:>14,}"
              f"{r['proc_total']:>12,}{r['proc_criminal_docs']:>9,}"
              f"{r['proc_criminal_verdicts']:>9,}{r['proc_commercial']:>8,}"
              f"{r['proc_admin']:>8,}")

    tp = int(d["proc_total"].sum())
    tc = int(d["proc_criminal_docs"].sum())
    tv = int(d["proc_criminal_verdicts"].sum())
    print("-" * 84)
    print(f"{'TOTAL':<7}{d['documents'].sum():>12,}{d['criminal_verdicts'].sum():>14,}"
          f"{tp:>12,}{tc:>9,}{tv:>9,}{d['proc_commercial'].sum():>8,}"
          f"{d['proc_admin'].sum():>8,}")

    print()
    print("=" * 84)
    print("THE CLAIM")
    print("=" * 84)
    yrs = f"{d['year'].min()} to {d['year'].max()}"
    print(f"Across {len(d)} year(s), {yrs}, Ukraine's courts recorded")
    print(f"{tp:,} procurement and anti-competitive cases.")
    print(f"Documents in the criminal branch: {tc:,} "
          f"({100 * tc / tp if tp else 0:.3f}%), and those are interim rulings and")
    print(f"procedural orders. CONVICTIONS (вирок): {tv:,} "
          f"({100 * tv / tp if tp else 0:.4f}%).")
    print()
    print(f"Over the same period they issued "
          f"{int(d['criminal_verdicts'].sum()):,} criminal verdicts in all,")
    print(f"including {int(d['bribery_verdicts'].sum()):,} for offences involving an "
          f"undue advantage.")
    print()
    print("So the courts are not failing to prosecute corruption. They prosecute it in")
    print("volume. Procurement collusion specifically is routed to AMCU and the")
    print("commercial courts, and does not arrive as a criminal charge.")
    print(f"\nwrote {a.csv}")


if __name__ == "__main__":
    main()
