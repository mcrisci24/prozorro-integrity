# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""BRONZE -> SILVER: one row per company out of the EDR dump.

Sister script to parse_owners.py. Same input file, same streaming approach, but this
one pulls the COMPANY attributes rather than the people attached to it.

WHAT GOES IN: data/bronze/edr/UO.zip, 3.1 GB of XML once unpacked.

WHAT COMES OUT: data/silver/edr_entities.csv, one row per company:

    edrpou,reg_date,stan,name
    14359609,2001-03-14,зареєстровано,ТОВ "..."

WHAT EACH COLUMN IS FOR, because none of this is obvious from the name:

    edrpou    the 8-digit company code. This is the join key for the entire project:
              Prozorro bids, AMCU decisions and the owner register all key on it.
    reg_date  when the company was registered. We use this to test whether sanctioned
              owners spin up fresh companies after being caught (the successor
              question in C3). Needs care: a company registered after our data window
              closes looks "new" purely because of when we took the snapshot, which
              is the right-censoring problem that moved one result from 0.58x to
              0.88x once it was handled.
    stan      the company's legal status, e.g. registered, in liquidation, terminated.
              Lets us separate "this firm stopped bidding because it died" from "this
              firm stopped bidding".
    name      the registered name, truncated to 120 characters. Only used for reading
              output by eye; never joined on, because company names in Ukraine are
              wildly inconsistent in punctuation and legal-form abbreviation.

Same memory discipline as parse_owners: iterparse plus el.clear(), because the full
document will not fit in RAM.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_EDR, SILVER  # noqa: E402

import csv
import re
import time
import xml.etree.ElementTree as ET
import zipfile

SOURCE = BRONZE_EDR / "UO.zip"
OUTPUT = SILVER / "edr_entities.csv"

# Registration dates come through as free text with the date buried in them, in
# Ukrainian day-first format: "14.03.2001" possibly with words around it.
DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")


def first_date(text: str) -> str:
    """Pull the first dd.mm.yyyy out of a free-text field and return it ISO.

    Returns an empty string when there is no date rather than guessing, because a
    wrong registration date silently breaks the successor-company analysis and an
    empty one is at least visible as missing.
    """
    if not text:
        return ""
    m = DATE.search(text)
    # Reorder day.month.year -> year-month-day so it sorts and parses properly.
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(
            f"{SOURCE} is not here. Run pipeline/bronze/fetch_edr.py first.")
    SILVER.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    n = 0

    with zipfile.ZipFile(SOURCE) as z, \
            OUTPUT.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["edrpou", "reg_date", "stan", "name"])

        with z.open("UO.xml") as fh:
            for _, el in ET.iterparse(fh, events=("end",)):
                if el.tag != "SUBJECT":
                    continue

                def field(tag: str) -> str:
                    """Text of a child tag, or empty string if it is missing."""
                    return (el.findtext(tag) or "").strip()

                code = field("EDRPOU")
                if code:                       # no company code, no usable row
                    writer.writerow([
                        code,
                        first_date(field("REGISTRATION")),
                        field("STAN"),
                        field("NAME")[:120],   # keep the CSV readable
                    ])
                    n += 1

                el.clear()                     # free the element or we run out of RAM

                if n and n % 250_000 == 0:
                    print(f"  {n:,} companies  {time.time() - t0:.0f}s", flush=True)

    print(f"DONE  {n:,} companies in {time.time() - t0:.0f}s")
    print(f"      wrote {OUTPUT}")


if __name__ == "__main__":
    main()
