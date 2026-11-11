# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does Ukraine ever prosecute bid rigging as a crime? Counted from the court register.

This closes a question the project kept answering by absence. We have no criminal label
for any bidder, and the standing explanation was that the data to build one is withheld:
NAZK does not publish the RNOKPP, so its convictions cannot be joined to company owners
(C10). That explanation is too narrow, and this script is what showed it.

Єдиний державний реєстр судових рішень, the Unified State Register of Court Decisions,
is published on data.gov.ua as one archive per year, CC-BY. It is metadata rather than
text: document id, court, judgment form, justice kind, cause category, case number,
dates, judge, and a URL to the full text. No party names and no EDRPOU, so it cannot be
joined to firms either.

What it can do is settle whether the convictions we are looking for exist at all. Every
case carries a justice kind (civil, criminal, commercial, administrative, administrative
offence) and a cause category, and the category list includes procurement and
anti-competitive conduct. So we can ask directly: when a Ukrainian court handles a bid
rigging or procurement case, which branch hears it?

    py -3.12 analysis/run.py court_enforcement_route
    py -3.12 analysis/run.py court_enforcement_route --year 2021

Archives are ~240 MB each and expand to about 1.2 GB, streamed rather than extracted.
Run analysis/court/fetch_court.py first.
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

JK = {"1": "civil", "2": "CRIMINAL", "3": "commercial",
      "4": "administrative", "5": "admin offence"}
JF = {"1": "verdict", "2": "ruling", "3": "decision", "4": "court order",
      "5": "interim", "7": "supplementary", "10": "dissent"}

# Procurement and anti-competitive conduct categories.
RE_PROCURE = re.compile(
    r"(антиконкурент|змов\w*\s+про|фіксуванн\w*\s+цін|спотворенн\w*\s+результат|"
    r"закупівл|тендер|примушуванн\w*\s+до\s+антиконкур)", re.I)
# Corruption offences generally, for the comparison column.
RE_CORRUPT = re.compile(
    r"(неправомірн\w*\s+вигод|зловживанн\w*\s+влад|привласненн|розтрат|"
    r"зловживанн\w*\s+вплив|незаконн\w*\s+збагач)", re.I)


def tsv(z: zipfile.ZipFile, name: str):
    with z.open(name) as f:
        yield from csv.reader(
            io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year", default="2022")
    a = ap.parse_args()

    zp = COURT / f"edrsr_{a.year}.zip"
    if not zp.exists():
        raise SystemExit(f"{zp} not found; run analysis/court/fetch_court.py --year "
                         f"{a.year}")
    z = zipfile.ZipFile(zp)
    out: list[str] = []

    def say(s=""):
        print(s)
        out.append(s)

    cats = {r[0]: r[1] for r in tsv(z, "cause_categories.csv") if len(r) >= 2}
    proc = {k for k, v in cats.items() if RE_PROCURE.search(v)}
    corr = {k for k, v in cats.items() if RE_CORRUPT.search(v)}

    say("=" * 78)
    say(f"WHICH COURT BRANCH HEARS A BID-RIGGING CASE?  {a.year}")
    say("=" * 78)
    say(f"cause categories in the register        : {len(cats):,}")
    say(f"  procurement or anti-competitive       : {len(proc)}")
    say(f"  corruption offences generally         : {len(corr)}")

    tot = 0
    jk = collections.Counter()
    verdicts = collections.Counter()
    pbyjk = collections.defaultdict(collections.Counter)
    cbyjk = collections.defaultdict(collections.Counter)

    rows = tsv(z, "documents.csv")
    h = next(rows)
    ix = {c: i for i, c in enumerate(h)}
    for r in rows:
        if len(r) < 6:
            continue
        tot += 1
        k, form, cat = r[ix["justice_kind"]], r[ix["judgment_code"]], \
            r[ix["category_code"]]
        jk[k] += 1
        if k == "2" and form == "1":
            verdicts[cat] += 1
        if cat in proc:
            pbyjk[cat][k] += 1
        if cat in corr:
            cbyjk[cat][k] += 1

    say(f"\ndocuments in {a.year}                        : {tot:,}")
    for k, n in jk.most_common():
        say(f"   {JK.get(k, k):<38}{n:>10,}{100 * n / tot:>7.1f}%")
    say(f"\n   criminal VERDICTS (вирок)             {sum(verdicts.values()):>10,}")

    say("")
    say("-" * 78)
    say("PROCUREMENT AND ANTI-COMPETITIVE CASES, BY BRANCH")
    say("-" * 78)
    say(f"   {'category':<48}{'CRIM':>6}{'comm':>7}{'admin':>7}{'civil':>7}")
    t = collections.Counter()
    for cat in sorted(pbyjk, key=lambda c: -sum(pbyjk[c].values())):
        d = pbyjk[cat]
        if not sum(d.values()):
            continue
        for k, n in d.items():
            t[k] += n
        say(f"   {cats.get(cat, cat)[:46]:<48}{d.get('2', 0):>6,}{d.get('3', 0):>7,}"
            f"{d.get('4', 0) + d.get('5', 0):>7,}{d.get('1', 0):>7,}")
    allp = sum(t.values())
    say(f"   {'TOTAL':<48}{t.get('2', 0):>6,}{t.get('3', 0):>7,}"
        f"{t.get('4', 0) + t.get('5', 0):>7,}{t.get('1', 0):>7,}")
    say("")
    say(f"   criminal share of procurement and bid-rigging litigation: "
        f"{t.get('2', 0)} of {allp}")

    say("")
    say("-" * 78)
    say("FOR CONTRAST: CORRUPTION OFFENCES DO GET PROSECUTED CRIMINALLY")
    say("-" * 78)
    tc = collections.Counter()
    for cat in cbyjk:
        for k, n in cbyjk[cat].items():
            tc[k] += n
    say(f"   criminal {tc.get('2', 0):,} of {sum(tc.values()):,} corruption-category "
        f"documents")
    say("   top criminal verdict categories:")
    for cat, n in sorted(((c, verdicts[c]) for c in corr if verdicts.get(c)),
                         key=lambda x: -x[1])[:6]:
        say(f"      {n:>6,}  {cats.get(cat, cat)[:76]}")

    say("")
    say("=" * 78)
    say("READING")
    say("=" * 78)
    say("Ukraine prosecutes bribery and embezzlement criminally in volume. It does not")
    say("appear to prosecute bid rigging or procurement-law breach criminally at all.")
    say("Those cases are heard as commercial disputes, which are appeals against AMCU,")
    say("and as administrative cases. AMCU is the terminal enforcement action.")
    say("")
    say("So the absence of a criminal label on any bidder in this project is not only")
    say("a data-access problem. The convictions largely are not being produced.")

    pd.DataFrame([{"year": a.year, "category": cats.get(c, c),
                   "criminal": pbyjk[c].get("2", 0),
                   "commercial": pbyjk[c].get("3", 0),
                   "administrative": pbyjk[c].get("4", 0) + pbyjk[c].get("5", 0),
                   "civil": pbyjk[c].get("1", 0)}
                  for c in pbyjk if sum(pbyjk[c].values())]).to_csv(
        COURT / f"enforcement_route_{a.year}.csv", index=False, encoding="utf-8-sig")
    (COURT / f"enforcement_route_{a.year}.txt").write_text(
        "\n".join(out), encoding="utf-8")
    print(f"\nwrote {COURT / f'enforcement_route_{a.year}.csv'}")


if __name__ == "__main__":
    main()
