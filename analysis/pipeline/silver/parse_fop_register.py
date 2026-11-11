# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Match Prozorro's sole traders (ФОП) to the state register of sole traders, by full name.

Prozorro identifies a sole trader by a 10-digit personal tax number (РНОКПП); the open EDR
sole-trader file (data/bronze/edr/FOP.zip, 5.35 GB XML, from data.gov.ua via fetch_edr)
does not publish that number, but it does publish the full three-part name, the status
(зареєстровано / припинено / скасовано), the registration date and the termination date
with its reason. So the link is by name. A name that appears on exactly one register
record is a confident link; a name on several records (namesakes, or one person who closed
and reopened) is kept but not used for date tests.

What it makes possible: sole traders registered days before their first bid, sole traders
still winning after their registration was terminated, and sole traders that close soon
after winning.

Writes data/silver/fop_register_match.csv and loads the same rows into
PROZORRO.DEV.MC_FOP_REGISTER_V20261106 for in-warehouse joins.

    py -3.12 analysis/run.py parse_fop_register      about 10 minutes, reads FOP.zip once
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import SILVER  # noqa: E402

import re
import time
import zipfile
from collections import defaultdict
from datetime import datetime

import pandas as pd
import snowflake.connector

ROOT = _Path(__file__).resolve().parents[3]
FOP_ZIP = ROOT / "data" / "bronze" / "edr" / "FOP.zip"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
TABLE = "MC_FOP_REGISTER_V20261106"
OUT = SILVER / "fop_register_match.csv"

PREFIX = re.compile(r"^\s*(ФОП|Ф\.?\s*О\.?\s*П\.?|ФО-П|ФІЗИЧНА\s+ОСОБА[\s\-–]*ПІДПРИЄМЕЦЬ"
                    r"|ФІЗИЧНА\s+ОСОБА)\s*", re.I)


def norm(name: str | None) -> str | None:
    """Upper-case full name, prefix and punctuation gone; None unless three or more words."""
    if not name:
        return None
    s = PREFIX.sub("", name.upper().replace("’", "'").replace("`", "'"))
    s = re.sub(r"[^A-ZА-ЯІЇЄҐ'\- ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s.split()) >= 3 else None


def first_date(field: str | None):
    m = re.search(r"(\d{2}\.\d{2}\.\d{4})", field or "")
    return datetime.strptime(m.group(1), "%d.%m.%Y").date() if m else None


SQL = f"""
SELECT edrpou, ANY_VALUE(bidder_name) AS bidder_name, MIN(event_date) AS first_bid,
       MAX(event_date) AS last_bid, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins
FROM {LB} WHERE REGEXP_LIKE(edrpou, '^[0-9]{{10}}$') GROUP BY 1
"""

REC = re.compile(r"<SUBJECT>.*?</SUBJECT>", re.S)
TAG = {k: re.compile(rf"<{k}>([^<]*)</{k}>") for k in ("NAME", "STAN", "REGISTRATION",
                                                       "TERMINATED_INFO")}


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_fop_register")
    try:
        cur = conn.cursor()
        t0 = time.perf_counter()
        cur.execute(SQL)
        p = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        print(f"[prozorro sole traders] qid={cur.sfqid} {time.perf_counter() - t0:.1f}s "
              f"rows={len(p):,}", flush=True)
        p["name_norm"] = p["bidder_name"].map(norm)
        want = set(p["name_norm"].dropna())
        print(f"  {p['name_norm'].notna().sum():,} have a full three-part name "
              f"({len(want):,} distinct)")

        # stream the register once; keep only records whose name is one we want
        t0 = time.perf_counter()
        hits = defaultdict(list)
        total, tail = 0, ""
        with zipfile.ZipFile(FOP_ZIP).open("FOP.xml") as f:
            while True:
                chunk = f.read(64 << 20)
                if not chunk:
                    break
                buf = tail + chunk.decode("windows-1251", errors="replace")
                cut = buf.rfind("</SUBJECT>") + len("</SUBJECT>")
                tail = buf[cut:]
                for m in REC.finditer(buf, 0, cut):
                    total += 1
                    rec = m.group(0)
                    nm = TAG["NAME"].search(rec)
                    n = norm(nm.group(1)) if nm else None
                    if n in want:
                        g = {k: (TAG[k].search(rec).group(1) if TAG[k].search(rec) else None)
                             for k in ("STAN", "REGISTRATION", "TERMINATED_INFO")}
                        hits[n].append((g["STAN"], first_date(g["REGISTRATION"]),
                                        first_date(g["TERMINATED_INFO"])))
        print(f"[register] {total:,} records read in {time.perf_counter() - t0:.0f}s; "
              f"{len(hits):,} wanted names found", flush=True)

        rows = []
        for _, r in p.iterrows():
            recs = hits.get(r["name_norm"], [])
            one = recs[0] if len(recs) == 1 else (None, None, None)
            nn = r["name_norm"] if isinstance(r["name_norm"], str) else None
            rows.append({"EDRPOU": r["edrpou"], "NAME_NORM": nn,
                         "FIRST_BID": r["first_bid"], "LAST_BID": r["last_bid"],
                         "BIDS": int(r["bids"]), "WINS": int(r["wins"]),
                         "N_RECORDS": len(recs),
                         "N_ACTIVE": sum(1 for s, _, _ in recs if s == "зареєстровано"),
                         "STATUS": one[0], "REG_DATE": one[1], "TERM_DATE": one[2]})
        out = pd.DataFrame(rows)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(OUT, index=False, encoding="utf-8")
        print(f"wrote {OUT}: {len(out):,} sole traders, {(out['N_RECORDS'] == 1).sum():,} "
              f"matched to exactly one register record, {(out['N_RECORDS'] == 0).sum():,} "
              f"not found, {(out['N_RECORDS'] > 1).sum():,} on several records")

        cur.execute(f"SHOW TABLES LIKE '{TABLE}' IN SCHEMA PROZORRO.DEV")
        if cur.fetchall():
            print(f"PROZORRO.DEV.{TABLE} exists; not reloading")
        else:
            cur.execute(f"""CREATE TABLE PROZORRO.DEV.{TABLE} (
                EDRPOU STRING, NAME_NORM STRING, N_RECORDS INT, N_ACTIVE INT,
                STATUS STRING, REG_DATE DATE, TERM_DATE DATE)""")
            data = [(r.EDRPOU, r.NAME_NORM, int(r.N_RECORDS), int(r.N_ACTIVE), r.STATUS,
                     r.REG_DATE, r.TERM_DATE) for r in out.itertuples()]
            cur.executemany(f"INSERT INTO PROZORRO.DEV.{TABLE} VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            data)
            print(f"loaded {len(data):,} rows into PROZORRO.DEV.{TABLE} (qid={cur.sfqid})")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
