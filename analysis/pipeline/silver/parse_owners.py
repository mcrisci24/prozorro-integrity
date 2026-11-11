# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""BRONZE -> SILVER: pull every owner, director and signatory out of the EDR dump.

This is the script that makes the whole ownership half of the project possible, so it
is worth understanding properly.

WHAT GOES IN: data/bronze/edr/UO.zip, which is the legal-entities half of Ukraine's
company register as downloaded from data.gov.ua. Inside the zip is a single XML file,
UO.xml, about 3.1 GB uncompressed. One <SUBJECT> element per company.

WHAT COMES OUT: data/silver/edr_owners.csv, roughly 6.26 million rows of
(edrpou, role, party_norm). One row per person per role per company.

    edrpou,role,party_norm
    14359609,founder,НУР АХМАД
    14359609,signer,НУР АХМАД КЕРІВНИК

THE THING TO KNOW ABOUT THIS DATA: party_norm is a PERSON, written as a full
three-part Ukrainian name (surname, given name, patronymic). It is the only identifier
the register gives us. There is no tax number, no date of birth, no address on the
ownership row. Every argument we have about whether two companies really share an owner
or just share a common name comes back to this one limitation. See C9b.

WHY iterparse AND NOT ET.parse: a 3.1 GB XML file will not fit in memory as a tree.
iterparse streams it element by element, and el.clear() at the bottom of the loop
throws away each company once we are done with it. Without that clear() this script
eats all your RAM and dies about a third of the way through.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_EDR, SILVER  # noqa: E402

import csv
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

SOURCE = BRONZE_EDR / "UO.zip"
OUTPUT = SILVER / "edr_owners.csv"

# Three kinds of person are attached to a company in the register. We keep all three
# because any of them is a route to control:
#   FOUNDER      whoever set the company up or holds a stake
#   BENEFICIARY  the ultimate beneficial owner, which is the one the law cares about
#   SIGNER       whoever can sign on the company's behalf, usually the director
ROLES = (("founder", "FOUNDER"),
         ("beneficiary", "BENEFICIARY"),
         ("signer", "SIGNER"))

# Shorter than this and it is not a usable name. Catches initials, stray punctuation
# and the handful of rows where the name field holds something like "-".
MIN_NAME_LENGTH = 8


def norm(s: str) -> str:
    """Make two spellings of the same name match.

    Three things happen here and each one matters for the matching later:

    1. NFKC normalisation. Cyrillic can be encoded more than one way, and composed
       versus decomposed forms of the same letter will not compare equal. NFKC puts
       everything in one canonical form.
    2. Uppercase. The register is inconsistent about case.
    3. Strip punctuation and collapse whitespace. Apostrophes in particular appear as
       three different characters across the file, and double spaces are everywhere.

    What this deliberately does NOT do is try to be clever about word order or
    transliteration. Every extra normalisation step is another way to accidentally
    merge two different people, and we would rather miss a match than invent one.
    """
    s = unicodedata.normalize("NFKC", (s or "")).upper()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return " ".join(s.split())


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(
            f"{SOURCE} is not here. Run pipeline/bronze/fetch_edr.py first; it is a "
            f"772 MB download from data.gov.ua and takes a few minutes.")
    SILVER.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    n_subjects = 0          # companies seen
    n_rows = 0              # person rows written

    with zipfile.ZipFile(SOURCE) as z, \
            OUTPUT.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["edrpou", "role", "party_norm"])

        with z.open("UO.xml") as fh:
            # events=("end",) means we get each element once it is fully read, which
            # is what we want: by then all its children are populated.
            for _, el in ET.iterparse(fh, events=("end",)):
                if el.tag != "SUBJECT":
                    continue                    # not a company, skip it
                n_subjects += 1

                code = (el.findtext("EDRPOU") or "").strip()
                if code:
                    # A company can list the same person twice, e.g. somebody who is
                    # both founder and director, and some entries are duplicated
                    # outright in the source. This set keeps one row per
                    # (company, role, person) so downstream counts are not inflated.
                    seen = set()

                    for role, tag in ROLES:
                        for node in el.iter(tag):
                            # The text of these nodes is often a name followed by an
                            # address or a stake size, comma or semicolon separated.
                            # We only want the leading name part.
                            raw = (node.text or "").split(",")[0].split(";")[0]
                            person = norm(raw)

                            if len(person) >= MIN_NAME_LENGTH and \
                                    (code, role, person) not in seen:
                                seen.add((code, role, person))
                                writer.writerow([code, role, person])
                                n_rows += 1

                # Critical for memory. Without this the parser keeps every company it
                # has ever seen and the process dies partway through a 3.1 GB file.
                el.clear()

                if n_subjects % 500_000 == 0:
                    print(f"  {n_subjects:,} companies, {n_rows:,} people, "
                          f"{time.time() - t0:.0f}s", flush=True)

    print(f"DONE  {n_subjects:,} companies -> {n_rows:,} person rows in "
          f"{time.time() - t0:.0f}s")
    print(f"      wrote {OUTPUT}")


if __name__ == "__main__":
    main()
