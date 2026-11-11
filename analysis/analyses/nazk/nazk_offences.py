# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""What is Ukraine actually convicting people of when it convicts them of corruption?

This needs no join, which is the point. The name join to company ownership fails (see
nazk_join.py and C10), but the register answers the question the professor asked in the
first meeting directly, on its own: are corruption labels criminal corruption, or
administrative paperwork?

Two distinctions matter and they are easy to conflate:

  PUNISHMENT TYPE. The register splits court decisions from disciplinary sanctions.
  94.8% are court decisions, which looks overwhelmingly criminal.

  WHICH CODE. It is not. A Ukrainian court also hears administrative offences under the
  Code of Administrative Offences (КУпАП). A КУпАП ruling is a court decision and is not
  a criminal conviction. The Criminal Code (КК) is the criminal one. The register does
  not carry a clean flag for this, so it is recovered from the punishment text and the
  offence wording.

The headline, which matters for how this project describes every label it holds: the
single commonest entry in Ukraine's national corruption-offenders register is LATE
FILING OF AN ASSET DECLARATION. Before anyone writes that a figure represents
corruption, they should know that the state's own corruption register is mostly
paperwork too.

    py -3.12 analysis/run.py nazk_offences

Rule 8 applies: no individual is named in any output. Counts and rates only.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DATA  # noqa: E402

import argparse
import json
import re
from collections import Counter

import pandas as pd

NAZK = DATA / "nazk"

# Offence families, matched against the offence name. Order matters: the first hit
# wins, so the specific patterns come before the general ones.
FAMILY = [
    ("declaration paperwork",
     r"(несвоєчасн\w*\s+подання|неподання|декларац)"),
    ("failure to report conflict of interest",
     r"(неповідомлення|не\s*повідом).*(конфлікт|реальн\w*\s+конфлікт|майнов)"),
    ("conflict of interest, acting on it",
     r"(конфлікт\w*\s+інтерес|вчинення дій.*конфлікт)"),
    ("bribery: offering or giving",
     r"(пропозиц\w*|обіцянк\w*).*(неправомірн\w*\s+вигод)"),
    ("bribery: accepting",
     r"(прийняття|одержанн\w*).*(неправомірн\w*\s+вигод)"),
    ("trading in influence",
     r"зловживання\s+впливом"),
    ("embezzlement or misappropriation",
     r"(привласненн|розтрат|заволодінн)"),
    ("abuse of office",
     r"(зловживанн\w*\s+(службов|владою)|перевищенн\w*\s+влад)"),
    ("restrictions on gifts, business or employment",
     r"(обмежень\s+щодо|подарунк|сумісництв|одержання\s+подарунк)"),
    ("illicit enrichment",
     r"незаконн\w*\s+збагаченн"),
]

# A Criminal Code citation vs an administrative one. КК = Criminal Code,
# КУпАП = Code of Ukraine on Administrative Offences.
RE_CRIMINAL = re.compile(r"\bКК\b|Кримінальн\w*\s+кодекс", re.I)
RE_ADMIN = re.compile(r"КУпАП|Кодекс\w*\s+Україн\w*\s+про\s+адміністративн", re.I)

# Does the offence text mention procurement at all?
RE_PROCURE = re.compile(
    r"(закупівл|тендер|торг(и|ів|ах)\b|держзакупівл|публічн\w*\s+закупівл)", re.I)


def classify(name: str) -> str:
    s = str(name or "")
    for lab, rx in FAMILY:
        if re.search(rx, s, re.I):
            return lab
    return "other"


def load() -> pd.DataFrame:
    files = [f for f in sorted(NAZK.glob("*.json")) if f.name != "SOURCE.json"]
    if not files:
        raise SystemExit("no NAZK snapshots; run fetch_nazk.py first")
    seen: dict[int, dict] = {}
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        rows = d if isinstance(d, list) else (d.get("data") or list(d.values())[0])
        for r in rows:
            if r.get("id") is not None:
                seen.setdefault(r["id"], r)
    rows = list(seen.values())

    def arts(r):
        return " | ".join(
            str((a or {}).get("codexArticleName") or "")
            for a in (r.get("codexArticles") or []) if a)

    return pd.DataFrame({
        "id": [r.get("id") for r in rows],
        "ptype": [(r.get("punishmentType") or {}).get("name") for r in rows],
        "offense": [r.get("offenseName") or "" for r in rows],
        "punishment": [r.get("punishment") or "" for r in rows],
        "articles": [arts(r) for r in rows],
        "date": [r.get("sentenceDate") or r.get("decreeDate") for r in rows],
    })


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.parse_args()
    out: list[str] = []

    def say(s=""):
        print(s)
        out.append(s)

    d = load()
    n = len(d)
    d["family"] = d["offense"].map(classify)
    blob = d["punishment"] + " " + d["articles"] + " " + d["offense"]
    d["criminal_code"] = blob.str.contains(RE_CRIMINAL)
    d["admin_code"] = blob.str.contains(RE_ADMIN)
    d["procurement"] = blob.str.contains(RE_PROCURE)

    say("=" * 78)
    say("WHAT UKRAINE'S CORRUPTION REGISTER ACTUALLY CONTAINS")
    say("=" * 78)
    say(f"records, union of all snapshots, deduplicated on id : {n:,}")
    yr = pd.to_datetime(d["date"], errors="coerce").dt.year
    ok = yr.between(2000, 2026)
    say(f"dated between 2000 and 2026                         : {int(ok.sum()):,} "
        f"({yr[ok].min():.0f} to {yr[ok].max():.0f})")
    say("")
    say("1. PUNISHMENT TYPE, as the register labels it")
    for k, v in Counter(d["ptype"]).most_common():
        say(f"   {str(k)[:44]:<46}{v:>8,}{100 * v / n:>7.1f}%")
    say("")
    say("   Read naively that says 95% criminal. It does not mean that: a Ukrainian")
    say("   court also hears administrative offences under the КУпАП, and a КУпАП")
    say("   ruling is a court decision without being a criminal conviction.")

    say("")
    say("2. WHICH CODE WAS ACTUALLY APPLIED")
    crim = int((d["criminal_code"] & ~d["admin_code"]).sum())
    adm = int((d["admin_code"] & ~d["criminal_code"]).sum())
    both = int((d["admin_code"] & d["criminal_code"]).sum())
    neither = n - crim - adm - both
    for lab, v in [("Criminal Code (КК) only", crim),
                   ("Administrative Offences Code (КУпАП) only", adm),
                   ("both cited", both),
                   ("neither identifiable from the text", neither)]:
        say(f"   {lab:<46}{v:>8,}{100 * v / n:>7.1f}%")

    say("")
    say("3. WHAT THE OFFENCE ACTUALLY WAS")
    say(f"   {'family':<46}{'records':>8}{'share':>8}{'KK only':>9}")
    fam = d["family"].value_counts()
    for k, v in fam.items():
        c = int((d["family"].eq(k) & d["criminal_code"] & ~d["admin_code"]).sum())
        say(f"   {k:<46}{v:>8,}{100 * v / n:>7.1f}%{c:>9,}")

    paper = int(d["family"].isin(
        ["declaration paperwork", "failure to report conflict of interest",
         "restrictions on gifts, business or employment"]).sum())
    bribe = int(d["family"].str.startswith("bribery").sum()
                + d["family"].eq("trading in influence").sum())
    say("")
    say(f"   paperwork and disclosure failures : {paper:>8,}  {100 * paper / n:5.1f}%")
    say(f"   bribery and influence             : {bribe:>8,}  {100 * bribe / n:5.1f}%")
    say(f"   embezzlement or abuse of office   : "
        f"{int(d['family'].isin(['embezzlement or misappropriation', 'abuse of office']).sum()):>8,}"
        f"  {100 * d['family'].isin(['embezzlement or misappropriation', 'abuse of office']).mean():5.1f}%")

    say("")
    say("4. HOW MUCH OF IT IS ABOUT PROCUREMENT")
    p = int(d["procurement"].sum())
    say(f"   offence or article text mentions procurement : {p:,} "
        f"({100 * p / n:.2f}%)")
    if p:
        say("   families they fall in:")
        for k, v in d.loc[d["procurement"], "family"].value_counts().head(6).items():
            say(f"      {k:<44}{v:>7,}")

    say("")
    say("=" * 78)
    say("WHAT THIS MEANS FOR OUR LABELS")
    say("=" * 78)
    say("The commonest single entry in the state's own corruption-offenders register")
    say("is late filing of an asset declaration. That does not make the register")
    say("useless, it makes the word 'corruption' in Ukrainian administrative practice")
    say("much broader than the word implies in English.")
    say("")
    say("It is the same pattern already found in the DASU codes in C7, now confirmed")
    say("in an independent register maintained by a different agency for a different")
    say("purpose. Two registers, two agencies, the same finding: what gets recorded")
    say("as corruption is dominated by disclosure and procedure failures, and the")
    say("bribery and embezzlement cases are the minority.")

    NAZK.mkdir(parents=True, exist_ok=True)
    d.drop(columns=["punishment"]).to_csv(
        NAZK / "nazk_offences.csv", index=False, encoding="utf-8-sig")
    (NAZK / "nazk_offences.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nwrote {NAZK / 'nazk_offences.csv'}")


if __name__ == "__main__":
    main()
