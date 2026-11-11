# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Identify Ukrainian firms with a foreign owner, tightly enough to put in a visual.

The first pass at this matched any owner name containing Latin letters or a foreign legal
form and reported 31,294 rows. It was wrong often enough to be unusable: it fired on
`ЛІЦЕНЗІЯ АБ No`, where `АБ` is part of a licence number, and on `ТОВАРИСТВО ... ТРИ STAR`,
a Ukrainian company with an English word in its brand.

Three changes make it usable.

1. SUFFIX POSITION. A foreign legal form appears at the END of a company name, the way
   `LIMITED` does in `AMARINGO LIMITED`. Requiring it in the last two tokens removes the
   licence-number class of error outright.
2. AMBIGUOUS FORMS ARE DROPPED. `АБ`, `ОЮ`, `СА` and `АТ` are each either a foreign form
   or an ordinary Ukrainian abbreviation depending on context, and no amount of regex
   fixes that. They are excluded, which loses some Scandinavian and French entities and
   is the right trade.
3. JURISDICTION IS INFERRED, not assumed. `ГМБХ` means Germany or Austria, `Б.В.` means
   the Netherlands, `ОЮ` Finland. Forms that name no jurisdiction, chiefly `ЛТД` and
   `ЛІМІТЕД`, are marked `unspecified` rather than guessed at.

A deliberate limitation. This finds owners that are foreign LEGAL ENTITIES. It cannot
find a Ukrainian-registered holding company whose own owner is abroad, and it cannot find
a foreign natural person, because the register writes personal names the same way whatever
the passport. Everything here is a floor.

Writes foreign_owned_firms.csv: one row per Ukrainian firm with a foreign corporate owner.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import re
import unicodedata
from pathlib import Path

import pandas as pd

HERE = EDR
# Foreign legal forms that are unambiguous in Ukrainian register text, with the
# jurisdiction each implies. Cyrillic renderings first, Latin second.
FORMS = {
    "ГМБХ": "DE/AT", "GMBH": "DE/AT", "ГМБГ": "DE/AT", "МБХ": "DE/AT",
    "ЛІМІТЕД": "unspecified", "ЛИМИТЕД": "unspecified", "LIMITED": "unspecified",
    "ЛТД": "unspecified", "LTD": "unspecified",
    "ІНК": "US", "ИНК": "US", "INC": "US", "КОРП": "US", "CORP": "US",
    "ЛЛС": "US", "LLC": "US",
    "БВ": "NL", "Б В": "NL", "BV": "NL", "НВ": "BE/NL", "N V": "BE/NL",
    "ПЛС": "UK", "PLC": "UK",
    "САРЛ": "FR", "SARL": "FR", "СРЛ": "IT", "SRL": "IT", "SPA": "IT",
    "СРО": "CZ", "SRO": "CZ", "S R O": "CZ",
    "АПС": "DK", "APS": "DK", "ОУ": "EE", "OU": "EE",
    "ЗОО": "PL", "SP Z OO": "PL", "ZOO": "PL",
    "АГ": "DE/CH", "AG": "DE/CH", "КФТ": "HU", "KFT": "HU",
    "ДОО": "RS/SI", "DOO": "RS/SI", "АД": "BG", "ООО": "RU/BY", "ОАО": "RU",
    "ЗАО": "RU", "ТОО": "KZ",
}
# Forms deliberately excluded: each is also an ordinary Ukrainian abbreviation and the
# false-positive rate is unacceptable. АБ (акціонерний банк, and licence numbering),
# ОЮ, СА, АТ, АБ, ПП, КО.
EXCLUDED = {"АБ", "ОЮ", "СА", "АТ", "ПП", "КО", "SA", "AB", "OY"}

RE_WS = re.compile(r"\s+")
RE_PUNCT = re.compile(r"[^0-9A-Za-zА-ЯЇІЄҐа-яїієґ' ]+")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s)).upper()
    return RE_WS.sub(" ", RE_PUNCT.sub(" ", s)).strip()


# A Ukrainian legal form at the START of the name settles it: the entity is registered in
# Ukraine whatever its brand ends with. `TOV ... HUMA KO LTD` and `TZOV FIRMA OREST LTD`
# are Ukrainian companies using LTD as styling, and matching the suffix alone counted them
# as foreign. Note that `PRYVATNA KOMPANIYA Z OBMEZHENOYU VIDPOVIDALNISTYU` is NOT in this
# list: it is the phrase the register uses to translate a foreign form such as a Dutch BV,
# not a Ukrainian form.
RE_UA_FORM = re.compile(
    r"^(ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ|ТОВ|ТЗОВ|ТДВ"
    r"|ПРИВАТНЕ ПІДПРИЄМСТВО|ПП"
    r"|ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПРАТ|ПУБЛІЧНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПАТ"
    r"|ВІДКРИТЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ВАТ|ЗАКРИТЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ЗАТ"
    r"|ДЕРЖАВНЕ ПІДПРИЄМСТВО|ДП|КОМУНАЛЬНЕ ПІДПРИЄМСТВО|КП|ДОЧІРНЄ ПІДПРИЄМСТВО"
    r"|НАУКОВО ВИРОБНИЧЕ ПІДПРИЄМСТВО|НВП|МАЛЕ ПРИВАТНЕ ПІДПРИЄМСТВО"
    r"|КОЛЕКТИВНЕ ПІДПРИЄМСТВО|ФЕРМЕРСЬКЕ ГОСПОДАРСТВО|ФОП|СЕЛЯНСЬКЕ)\b")


def classify(name: str):
    """Return (is_foreign, jurisdiction, matched_form) for an owner name."""
    n = norm(name)
    if not n:
        return False, None, None
    if RE_UA_FORM.match(n):
        return False, None, None
    toks = n.split()
    if len(toks) < 2:
        return False, None, None
    # The form must sit at the end. A trailing company-number fragment is tolerated by
    # looking at the last two tokens, but nothing deeper.
    tail = toks[-2:]
    for t in reversed(tail):
        if t in EXCLUDED:
            continue
        if t in FORMS:
            return True, FORMS[t], t
    # Two-token forms such as "SP Z OO" and "S R O".
    joined = " ".join(toks[-3:])
    for form, juris in FORMS.items():
        if " " in form and joined.endswith(form):
            return True, juris, form
    return False, None, None


def main() -> None:
    own = pd.read_csv(require(HERE / "edr_owners.csv"), dtype=str)
    own["party_norm"] = own["party_norm"].fillna("")
    own["edrpou"] = own["edrpou"].str.strip()
    uniq = own["party_norm"].drop_duplicates()
    print(f"owner rows {len(own):,}, distinct owner names {len(uniq):,}")

    res = {p: classify(p) for p in uniq}
    flag = {p: r[0] for p, r in res.items()}
    own["foreign"] = own["party_norm"].map(flag)
    f = own[own["foreign"]].copy()
    f["jurisdiction"] = f["party_norm"].map(lambda p: res[p][1])
    f["form"] = f["party_norm"].map(lambda p: res[p][2])

    print(f"\nowner rows with a foreign corporate owner : {len(f):,} "
          f"({len(f) / len(own):.3%})")
    print(f"distinct foreign owner names              : {f['party_norm'].nunique():,}")
    print(f"distinct Ukrainian firms they own         : {f['edrpou'].nunique():,}")

    print(f"\n{'jurisdiction':<16}{'owner names':>13}{'firms':>9}")
    g = f.groupby("jurisdiction").agg(names=("party_norm", "nunique"),
                                      firms=("edrpou", "nunique")).sort_values(
        "firms", ascending=False)
    for k, r in g.iterrows():
        print(f"{k:<16}{r['names']:>13,}{r['firms']:>9,}")

    print(f"\n{'form':<12}{'owner names':>13}")
    for k, v in f["form"].value_counts().head(12).items():
        print(f"{k:<12}{v:>13,}")

    print("\nsample matches, check these by eye:")
    for s in f["party_norm"].drop_duplicates().head(14):
        print(f"   {s[:84]}")

    out = f.groupby("edrpou").agg(
        n_foreign_owners=("party_norm", "nunique"),
        jurisdictions=("jurisdiction", lambda s: "|".join(sorted(set(s)))),
        foreign_owners=("party_norm", lambda s: " | ".join(sorted(set(s))[:3])),
    ).reset_index()
    out.to_csv(HERE / "foreign_owned_firms.csv", index=False, encoding="utf-8-sig")
    print(f"\nwrote foreign_owned_firms.csv ({len(out):,} firms)")
    print("\nThis finds foreign LEGAL ENTITIES on the ownership record. It cannot see a")
    print("Ukrainian holding company whose own owner is abroad, and it cannot see a")
    print("foreign natural person, because the register writes personal names the same")
    print("way whatever the passport. Treat every count as a floor.")


if __name__ == "__main__":
    main()
