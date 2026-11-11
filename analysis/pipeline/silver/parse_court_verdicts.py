# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""BRONZE -> SILVER: read every criminal verdict and pull out the non-personal facts.

Input: the verdict texts from fetch_court_texts.py, already redacted by the state.
Output, with no text and no personal data in either file:

  silver/court_verdicts.csv          one row per verdict
      doc_id, year, case, court, date, category
      procurement   does the verdict concern public procurement?
      outcome       convicted / acquitted / released / other
      articles      Criminal Code articles cited, e.g. "191|364"
      n_edrpou, n_tender_ids

  silver/court_verdict_entities.csv  one row per entity found in a verdict
      doc_id, kind (edrpou | tender_id | company), value, role_hint

WHAT IS DELIBERATELY NOT EXTRACTED. Individuals are redacted in the published texts
(ОСОБА_1, ОСОБА_2) and this script makes no attempt to work out who they are. Sole
traders (ФОП) are skipped even when named, because a sole trader's name is a person's
name. Only legal entities, their codes, and tender identifiers are kept.

HOW EACH FIELD IS DECIDED, all by explicit rules so they can be checked by reading:

  procurement  the text mentions public procurement, a tender, Prozorro, or quotes a
               Prozorro tender id (UA-2021-03-15-001234-a). A verdict can mention a
               tender in passing, so this over-includes slightly; the tender-id and
               company joins downstream are the precise links.
  outcome      "визнати ... винуват" -> convicted (this also covers plea agreements,
               which end in the same finding); "виправдат" -> acquitted; release from
               criminal liability (statute of limitations, amnesty) -> released.
  role_hint    for each company code, the nearest of "замовник" (the buyer) or
               "учасник/переможець/постачальник/підрядник" (a bidder or supplier)
               within 200 characters. A hint, not a fact: verdicts are not written
               to a template.

    py -3.12 analysis/pipeline/silver/parse_court_verdicts.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_COURT, SILVER  # noqa: E402

import csv
import gzip
import json
import re

TEXTS = BRONZE_COURT / "texts"

RE_PROCURE = re.compile(
    r"(публічн\w*\s+закупівл|закупівл[іяею]\w*|тендер\w*|Prozorro|ProZorro|Прозорро|"
    r"електронн\w+\s+систем\w+\s+закупівель)", re.I)
RE_TENDER_ID = re.compile(r"\bUA-\d{4}-\d{2}-\d{2}-\d{6}(?:-[a-z])?\b")
# Ukrainian verdicts word a conviction as "визнати ОСОБА_1 винним", "ОСОБА_1 визнати
# винною", "визнати винуватим" and so on: the name can sit on either side of the verb,
# and the adjective takes several endings. "невинуват" is excluded explicitly.
#   Some older verdicts are in Russian ("признать ... виновным"), and "виним" is a common
#   misspelling of "винним", so both are accepted.
RE_GUILTY = re.compile(r"(?:визнати|признать)\s+(?:\S+\s+){0,3}?(?<!не)"
                       r"(?:винн|виним|винуват|виновн)\w*", re.I)
# "особа вважається невинуватою" is the constitutional presumption of innocence, quoted
# in the reasoning of almost every verdict, so it must not count as an acquittal
RE_ACQUIT = re.compile(r"(?<!вважається )невинуват\w*|виправдати|невиновн\w*|оправдать",
                       re.I)
# The decision is in the operative part, after the court's resolution heading. Reading
# the whole text would pick up "виправдання" from the reasoning of a conviction.
RE_OPERATIVE = re.compile(r"(У\s*Х\s*В\s*А\s*Л\s*И\s*В|З\s*А\s*С\s*У\s*Д\s*И\s*В|"
                          r"П\s*О\s*С\s*Т\s*А\s*Н\s*О\s*В\s*И\s*В)")
RE_RELEASE = re.compile(r"звільнити\s+\S+\s+від\s+кримінальної\s+відповідальності", re.I)
RE_ARTICLE = re.compile(r"(?:ст\.|статт\w+)\s*(\d{3}(?:-\d)?)\s*(?:КК|Кримінального)", re.I)
# an 8-digit code with a label in front of it, so ordinary 8-digit numbers are not
# mistaken for company codes
RE_EDRPOU = re.compile(
    r"(?:ЄДРПОУ|код\w*\s+за\s+ЄДРПОУ|ідентифікаційн\w+\s+код\w*|код\w*\s+ЄДР)"
    r"[^0-9]{0,25}(\d{8})\b")
# legal entities only; ФОП (sole trader) is deliberately absent
RE_COMPANY = re.compile(
    r"\b(ТОВ|ТзОВ|ПП|ПрАТ|ПАТ|АТ|ДП|КП|КНП|ТДВ)\s*[«\"“]([^»\"”]{2,80})[»\"”]")
RE_BUYER = re.compile(r"замовник", re.I)
RE_SUPPLIER = re.compile(r"(учасник|переможц|переможець|постачальник|підрядник|виконавц)",
                         re.I)


def role_hint(text: str, pos: int) -> str:
    window = text[max(0, pos - 200): pos + 200]
    b = [m.start() for m in RE_BUYER.finditer(window)]
    s = [m.start() for m in RE_SUPPLIER.finditer(window)]
    if not b and not s:
        return ""
    centre = min(200, pos)
    db = min((abs(x - centre) for x in b), default=10 ** 6)
    ds = min((abs(x - centre) for x in s), default=10 ** 6)
    return "buyer" if db < ds else "supplier"


def operative(text: str) -> str:
    """The part of the verdict after the last resolution heading, where the decision is."""
    heads = list(RE_OPERATIVE.finditer(text))
    return text[heads[-1].start():] if heads else text[-4000:]


def outcome(text: str) -> str:
    text = operative(text)
    # conviction wins: a verdict acquitting on one count and convicting on another is
    # a conviction
    if RE_GUILTY.search(text):
        return "convicted"
    if RE_ACQUIT.search(text):
        return "acquitted"
    if RE_RELEASE.search(text):
        return "released"
    return "other"


def main() -> None:
    files = sorted(TEXTS.glob("verdicts_*.jsonl.gz"))
    if not files:
        raise SystemExit("no verdict texts; run pipeline/bronze/fetch_court_texts.py")
    SILVER.mkdir(parents=True, exist_ok=True)

    vcols = ["doc_id", "year", "case", "court", "date", "category", "procurement",
             "outcome", "articles", "n_edrpou", "n_tender_ids", "text_len"]
    n = nproc = 0
    seen = set()
    with open(SILVER / "court_verdicts.csv", "w", newline="", encoding="utf-8") as fv, \
            open(SILVER / "court_verdict_entities.csv", "w", newline="",
                 encoding="utf-8") as fe:
        wv = csv.DictWriter(fv, vcols); wv.writeheader()
        we = csv.writer(fe); we.writerow(["doc_id", "kind", "value", "role_hint"])
        for path in files:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    if r["doc_id"] in seen:          # resumed runs can repeat a line
                        continue
                    seen.add(r["doc_id"])
                    t = r["text"]
                    tids = sorted(set(RE_TENDER_ID.findall(t)))
                    proc = bool(tids) or bool(RE_PROCURE.search(t))
                    codes = {}
                    for m in RE_EDRPOU.finditer(t):
                        codes.setdefault(m.group(1), role_hint(t, m.start()))
                    for c, role in codes.items():
                        we.writerow([r["doc_id"], "edrpou", c, role])
                    for tid in tids:
                        we.writerow([r["doc_id"], "tender_id", tid, ""])
                    if proc:
                        for m in {m.group(0) for m in RE_COMPANY.finditer(t)}:
                            we.writerow([r["doc_id"], "company", m, ""])
                    wv.writerow({
                        "doc_id": r["doc_id"], "year": r["year"], "case": r["case"],
                        "court": r["court"], "date": r["date"],
                        "category": r["category"], "procurement": proc,
                        "outcome": outcome(t),
                        "articles": "|".join(sorted(set(RE_ARTICLE.findall(t)))),
                        "n_edrpou": len(codes), "n_tender_ids": len(tids),
                        "text_len": len(t)})
                    n += 1; nproc += proc
    print(f"verdicts parsed      : {n:,}")
    print(f"about procurement    : {nproc:,} ({100 * nproc / max(n, 1):.1f}%)")
    print(f"wrote {SILVER / 'court_verdicts.csv'}")
    print(f"wrote {SILVER / 'court_verdict_entities.csv'}")


if __name__ == "__main__":
    main()
