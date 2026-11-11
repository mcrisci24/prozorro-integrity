# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Name the people convicted in the court verdicts, from the NAZK register, by case number.

The court register redacts personal names by law. NAZK's register of people who committed
corruption or corruption-related offences publishes, by law, each person's full name at the
moment of the offence together with the court case number and sentencing date. Joining the
two on the case number names the convicted person in a verdict without guessing: only
people NAZK itself publishes are named. Nobody else in a verdict (victims, witnesses,
acquitted or unconvicted people) is identified.

Then the named people are checked against two other public lists in the warehouse: the
contact officers on Prozorro tenders (MC_TENDER_OFFICERS_V20261107) and the founders and
directors in the company register (MC_EDR_OWNERS_V20260929), both by full name.

Inputs: data/bronze/nazk/*.json (fetch_nazk), data/silver/court_verdicts.csv
(parse_court_verdicts). Outputs: data/gold/court_named_convictions.csv,
data/gold/court_names.txt.

    py -3.12 analysis/run.py court_names
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import BRONZE_NAZK, GOLD, SILVER  # noqa: E402

import json
import re
import time

import pandas as pd
import snowflake.connector

OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
OWN = "PROZORRO.DEV.MC_EDR_OWNERS_V20260929"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"


def case_key(s) -> str:
    return re.sub(r"\s+", "", str(s or "")).upper()


def name_key(s: str) -> str:
    return re.sub(r"[^A-ZА-ЯІЇЄҐ]", "", s.upper())


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    recs = {}
    for f in sorted(BRONZE_NAZK.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for r in d if isinstance(d, list) else next(iter(d.values())):
            if isinstance(r, dict) and r.get("id") is not None:
                recs[r["id"]] = r
    nz = pd.DataFrame(recs.values())
    nz["person"] = (nz["indLastNameOnOffenseMoment"].fillna("") + " " +
                    nz["indFirstNameOnOffenseMoment"].fillna("") + " " +
                    nz["indPatronymicOnOffenseMoment"].fillna("")).str.strip()
    nz["case_key"] = nz["courtCaseNumber"].map(case_key)
    nz = nz[nz["case_key"] != ""]

    v = pd.read_csv(SILVER / "court_verdicts.csv", dtype=str)
    v["case_key"] = v["case"].map(case_key)
    proc = v["procurement"].astype(str).str.lower().isin(["true", "1", "yes"])
    say("=" * 78)
    say("NAMING THE CONVICTED PEOPLE IN THE VERDICTS, FROM THE NAZK REGISTER")
    say("=" * 78)
    say(f"NAZK records with a court case number: {len(nz):,} ({nz['person'].nunique():,} people)")
    say(f"verdicts: {len(v):,}; about procurement: {int(proc.sum()):,}")
    say(f"outcome values: {v['outcome'].value_counts().to_dict()}")

    j = v.merge(nz[["case_key", "person", "offenseName", "codexArticles", "punishment",
                    "punishmentType", "sentenceDate", "courtName"]],
                on="case_key", how="inner")
    named_cases = j["doc_id"].nunique()
    pj = j[j["procurement"].astype(str).str.lower().isin(["true", "1", "yes"])]
    say(f"verdicts whose case number is in the NAZK register: {named_cases:,} "
        f"({named_cases / len(v):.1%}); people named: {j['person'].nunique():,}")
    for oc, g in v[proc].groupby("outcome"):
        k = pj[pj["outcome"] == oc]["doc_id"].nunique()
        say(f"  procurement verdicts, outcome {oc}: {len(g):,}, named {k:,} ({k / max(len(g), 1):.1%})")

    # the named people against tender officers and company founders/directors
    keys = sorted({name_key(p) for p in pj["person"] if len(p.split()) >= 3})
    hits = pd.DataFrame(columns=["name_key", "officer_tenders", "officer_buyers",
                                 "companies", "companies_bidding"])
    if keys:
        vals = ", ".join(f"('{k}')" for k in keys)
        sql = f"""
        WITH k (name_key) AS (SELECT * FROM VALUES {vals}),
        o AS (SELECT officer_key AS name_key, COUNT(DISTINCT tid) AS officer_tenders,
                     COUNT(DISTINCT buyer_id) AS officer_buyers
              FROM {OFF} WHERE is_person AND officer_key IN (SELECT name_key FROM k) GROUP BY 1),
        w AS (SELECT REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''),
                                    '[^А-ЯІЇЄҐA-Z]', '') AS name_key, edrpou FROM {OWN}),
        c AS (SELECT w.name_key, COUNT(DISTINCT w.edrpou) AS companies,
                     COUNT(DISTINCT b.edrpou) AS companies_bidding
              FROM w JOIN k ON k.name_key = w.name_key
              LEFT JOIN (SELECT DISTINCT edrpou FROM {LB}) b ON b.edrpou = w.edrpou
              GROUP BY 1)
        SELECT k.name_key, COALESCE(o.officer_tenders, 0), COALESCE(o.officer_buyers, 0),
               COALESCE(c.companies, 0), COALESCE(c.companies_bidding, 0)
        FROM k LEFT JOIN o ON o.name_key = k.name_key LEFT JOIN c ON c.name_key = k.name_key
        """
        conn = snowflake.connector.connect(connection_name="prozorro",
                                           application="mark_court_names")
        try:
            cur = conn.cursor()
            t0 = time.perf_counter()
            cur.execute(sql)
            hits = pd.DataFrame(cur.fetchall(), columns=list(hits.columns))
            print(f"[officers and owners] qid={cur.sfqid} {time.perf_counter() - t0:.1f}s")
        finally:
            conn.close()
    pj = pj.assign(name_key=pj["person"].map(name_key)).merge(hits, on="name_key", how="left")
    for c in ("officer_tenders", "officer_buyers", "companies", "companies_bidding"):
        pj[c] = pd.to_numeric(pj[c]).fillna(0).astype(int)
    people = pj.drop_duplicates("name_key")
    say(f"\nthe {len(people):,} people named in procurement verdicts:")
    say(f"  same full name as a contact officer on Prozorro tenders: "
        f"{int((people['officer_tenders'] > 0).sum()):,}")
    say(f"  same full name as a founder or director in the company register: "
        f"{int((people['companies'] > 0).sum()):,} (of a company that bid in Prozorro: "
        f"{int((people['companies_bidding'] > 0).sum()):,})")
    say("  (name matches; a common name can belong to two people, so each needs checking)")

    out = pj[["doc_id", "case", "court", "date", "outcome", "articles", "person",
              "offenseName", "punishment", "sentenceDate", "officer_tenders", "officer_buyers",
              "companies", "companies_bidding"]]
    out.to_csv(GOLD / "court_named_convictions.csv", index=False, encoding="utf-8")
    (GOLD / "court_names.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote court_named_convictions.csv ({len(out):,} rows), court_names.txt in {GOLD}")


if __name__ == "__main__":
    main()
