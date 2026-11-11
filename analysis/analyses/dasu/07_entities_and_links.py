# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 7: pull the names OUT of the findings and link them to the ownership register.

This supersedes the role redaction played in the earlier stages, and the reasoning is worth
stating because I had it the wrong way round.

Redaction was built for one narrow purpose: not shipping personal data to a third-party API in
the LLM classification step, where names add nothing anyway (the classifier does not need to
know who signed a late publication to know it was late). It was never applied destructively, so
the raw `finding` column survives untouched in both extracts. Nothing had to be re-pulled.

But for **linkage**, names are the entire point, and treating them as contamination throws away
the signal. The ownership validation in `C2` is already built on person-name matching and it is
the strongest external result the project has. A director who recurs across audited
procurements is exactly what connects one finding to another.

So this stage does the opposite of stage 2: it extracts every personal name, company name and
identifier from the raw text, normalises names into the key the EDR register uses, and joins
them to 6,262,548 founder, director and beneficial-owner records.

Both name forms are extracted. `Прізвище Ім'я По-батькові` matches the register key directly;
`Прізвище І.Б.` cannot, so it is kept as a surname-plus-initials key and the register side is
collapsed the same way. The first version of this script dropped the initials form, which lost
roughly half the names in the corpus.

Three questions:
  Q1  how many findings name a person, and how many name a person who holds a company position?
  Q2  do the same people recur across audited procurements?
  Q3  do named people connect procurements to each other through shared company positions?

**On outputs.** our data-handling rule 8 forbids naming individual procurement officers in
deliverables. That is a publishing constraint, not an analysis one: names are join keys
throughout and the printed report is aggregate. The per-name table is written only with
`--detail`.

Memory-safe: the name set is collected first, then `edr_owners.csv` (474 MB) is streamed.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import argparse
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

HERE = DASU
EDR = EDR
CHUNK = 500_000

U, L = "А-ЯІЇЄҐ", "а-яіїєґ"
PATR = r"(?:ович|йович|ьович|евич|івна|ївна|іївна|овна)"

RE_FULLNAME = re.compile(
    rf"\b([{U}][{L}'’\-]{{1,}})\s+([{U}][{L}'’\-]{{1,}})\s+([{U}][{L}'’\-]*{PATR})\b")
RE_NAME_FIRST = re.compile(
    rf"\b([{U}][{L}'’\-]{{1,}})\s+([{U}][{L}'’\-]*{PATR})\s+([{U}][{L}'’\-]{{1,}})\b")
RE_INITIALS = re.compile(rf"\b([{U}][{L}'’\-]{{2,}})\s+([{U}])\.\s?([{U}])\.")
RE_INIT_FIRST = re.compile(rf"\b([{U}])\.\s?([{U}])\.\s?([{U}][{L}'’\-]{{2,}})\b")
RE_EDRPOU = re.compile(r"(?<!\d)(\d{8})(?!\d)")
RE_ORG = re.compile(
    rf"\b(ТОВ|ТзОВ|ПП|ПАТ|ПрАТ|ДП|КП|ФОП|АТ|ТДВ)\s*[«\"']([^»\"'\n]{{2,80}})[»\"']")


def nkey(*parts: str) -> str:
    s = unicodedata.normalize("NFKC", " ".join(parts)).upper()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return " ".join(s.split())


def extract(text: str) -> dict:
    if not isinstance(text, str):
        return {"names": set(), "initials": set(), "orgs": set(), "edrpou": set()}
    names = set()
    for a, b, c in RE_FULLNAME.findall(text):
        names.add(nkey(a, b, c))
    for a, b, c in RE_NAME_FIRST.findall(text):
        names.add(nkey(c, a, b))
    inits = set()
    for sur, i1, i2 in RE_INITIALS.findall(text):
        inits.add(nkey(sur) + "|" + i1.upper() + i2.upper())
    for i1, i2, sur in RE_INIT_FIRST.findall(text):
        inits.add(nkey(sur) + "|" + i1.upper() + i2.upper())
    for n in names:                      # a full name also yields its initials key
        t = n.split()
        if len(t) == 3:
            inits.add(t[0] + "|" + t[1][0] + t[2][0])
    orgs = {nkey(f + " " + n) for f, n in RE_ORG.findall(text)}
    return {"names": names, "initials": inits, "orgs": orgs,
            "edrpou": set(RE_EDRPOU.findall(text))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()

    frames = []
    for f, period in (("train_redacted.csv", "pre-break"),
                      ("target_redacted.csv", "post-break")):
        d = pd.read_csv(HERE / f, dtype=str)
        d["period"] = period
        frames.append(d[["monitoring_id", "tender_id", "conclusion_date", "period", "finding"]])
    df = pd.concat(frames, ignore_index=True)
    df = df[df["finding"].notna()].reset_index(drop=True)
    print(f"conclusions: {len(df):,} "
          f"({(df['period'] == 'pre-break').sum():,} pre, "
          f"{(df['period'] == 'post-break').sum():,} post)")

    ent = df["finding"].map(extract)
    df["names"] = [e["names"] for e in ent]
    df["initials"] = [e["initials"] for e in ent]
    df["orgs"] = [e["orgs"] for e in ent]
    df["edrpou"] = [e["edrpou"] for e in ent]
    df["n_names"] = df["names"].map(len)
    df["n_inits"] = df["initials"].map(len)
    anyname = (df["n_names"] > 0) | (df["n_inits"] > 0)

    print("\n=== Q1: what is actually named in these documents ===")
    print(f"  findings naming a person, full name : "
          f"{int((df['n_names'] > 0).sum()):,} ({(df['n_names'] > 0).mean() * 100:.1f}%)")
    print(f"  findings naming a person, any form  : "
          f"{int(anyname.sum()):,} ({anyname.mean() * 100:.1f}%)")
    print(f"  findings naming a company           : "
          f"{int((df['orgs'].map(len) > 0).sum()):,} "
          f"({(df['orgs'].map(len) > 0).mean() * 100:.1f}%)")
    print(f"  findings quoting an 8-digit EDRPOU  : "
          f"{int((df['edrpou'].map(len) > 0).sum()):,} "
          f"({(df['edrpou'].map(len) > 0).mean() * 100:.1f}%)")
    print(f"  distinct full names                 : "
          f"{len({n for s in df['names'] for n in s}):,}")
    print(f"  distinct person keys (incl initials): "
          f"{len({n for s in df['initials'] for n in s}):,}")
    print(f"  distinct companies named            : "
          f"{len({o for s in df['orgs'] for o in s}):,}")
    print(f"  distinct EDRPOU quoted              : "
          f"{len({c for s in df['edrpou'] for c in s}):,}")
    for p in ("pre-break", "post-break"):
        g = df[df["period"] == p]
        gn = (g["n_names"] > 0) | (g["n_inits"] > 0)
        print(f"    {p:<11} {gn.mean() * 100:5.1f}% name a person, "
              f"{g['orgs'].map(len).mean():.2f} companies per finding")

    # ---------------------------------------------------------------- link
    print("\n=== linking to the ownership register ===")
    want = {n for s in df["names"] for n in s}
    want_i = {n for s in df["initials"] for n in s}
    print(f"  {len(want):,} full-name keys, {len(want_i):,} surname+initials keys")
    hits, hits_i = defaultdict(set), defaultdict(set)
    roles = defaultdict(Counter)
    seen = 0
    for chunk in pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str, chunksize=CHUNK):
        seen += len(chunk)
        pn = chunk["party_norm"].fillna("")
        parts = pn.str.split()
        key3 = parts.str[:3].str.join(" ")
        m = key3.isin(want)
        if m.any():
            for k, code, role in zip(key3[m], chunk.loc[m, "edrpou"], chunk.loc[m, "role"]):
                hits[k].add(code)
                roles[k][role] += 1
        ok = parts.str.len() >= 3
        if ok.any():
            sub = parts[ok]
            pk = (sub.str[0] + "|" + sub.str[1].str[:1] + sub.str[2].str[:1])
            mi = pk.isin(want_i)
            if mi.any():
                for k, code in zip(pk[mi], chunk.loc[pk[mi].index, "edrpou"]):
                    hits_i[k].add(code)
    print(f"  scanned {seen:,} owner rows")
    print(f"  full names matched       : {len(hits):,} of {len(want):,} "
          f"({len(hits) / max(1, len(want)) * 100:.1f}%)")
    print(f"  initials keys matched    : {len(hits_i):,} of {len(want_i):,} "
          f"({len(hits_i) / max(1, len(want_i)) * 100:.1f}%)")

    df["linked_firms"] = [
        (set().union(*[hits[n] for n in a]) if a & hits.keys() else set())
        | (set().union(*[hits_i[n] for n in b]) if b & hits_i.keys() else set())
        for a, b in zip(df["names"], df["initials"])]
    anylink = df["linked_firms"].map(len) > 0
    print(f"  findings with a linked person: {int(anylink.sum()):,} "
          f"({anylink.mean() * 100:.1f}%)")

    # ---------------------------------------------------------------- Q2
    print("\n=== Q2: do the same people recur across audited procurements? ===")
    rec = Counter()
    for b, a_ in zip(df["initials"], df["names"]):
        rec.update(b if b else a_)
    print(f"  distinct person keys            : {len(rec):,}")
    for k in (2, 5, 10, 20):
        print(f"  appearing in {k:>2}+ findings       : "
              f"{sum(1 for c in rec.values() if c >= k):,}")
    if rec:
        print(f"  most frequent appears in {max(rec.values()):,} findings "
              f"(name withheld, rule 8)")
        print(f"  share of mentions from names seen 5+ times: "
              f"{sum(c for c in rec.values() if c >= 5) / sum(rec.values()) * 100:.1f}%")

    # ---------------------------------------------------------------- Q3
    print("\n=== Q3: do named people connect procurements to each other? ===")
    by_name = defaultdict(set)
    for mid, a_, b in zip(df["monitoring_id"], df["names"], df["initials"]):
        for n in (b if b else a_):
            by_name[n].add(mid)
    bridges = {n: ms for n, ms in by_name.items() if len(ms) >= 2}
    linked = {n: ms for n, ms in bridges.items() if n in hits or n in hits_i}
    print(f"  people in 2+ monitorings                    : {len(bridges):,}")
    print(f"  of those, holding a registered position     : {len(linked):,}")
    print(f"  monitoring pairs joined by a shared person  : "
          f"{sum(len(ms) * (len(ms) - 1) // 2 for ms in bridges.values()):,}")
    if linked:
        fp = pd.Series([len(hits.get(n, ())) + len(hits_i.get(n, ())) for n in linked])
        print(f"  companies per linked recurring person: median {fp.median():.0f}, "
              f"p90 {fp.quantile(0.9):.0f}, max {fp.max():,}")
        print(f"  people holding positions in 5+ companies: {int((fp >= 5).sum()):,}")
        print("  NOTE: a very high company count is usually a common-name collision or a")
        print("  professional nominee director, not one person controlling that many firms.")
        print("  C2 Result 3 found the same trap: cap by national name frequency before use.")

    # ------------------------------------------------- the denser path
    print("\n=== the company route is denser than the person route ===")
    print(f"  findings naming a person (any form) : {anyname.mean() * 100:5.1f}%")
    print(f"  findings naming a company           : "
          f"{(df['orgs'].map(len) > 0).mean() * 100:5.1f}%")
    print(f"  findings quoting an EDRPOU          : "
          f"{(df['edrpou'].map(len) > 0).mean() * 100:5.1f}%")
    print("  An EDRPOU joins straight into the 6.26M-row owner table, so finding -> company")
    print("  -> owners -> other companies reaches far more of the corpus than the direct")
    print("  person mentions do. That two-hop route is where the linkage work should go.")

    out = df[["monitoring_id", "tender_id", "conclusion_date", "period",
              "n_names", "n_inits"]].copy()
    out["n_orgs"] = df["orgs"].map(len)
    out["n_edrpou"] = df["edrpou"].map(len)
    out["n_linked_firms"] = df["linked_firms"].map(len)
    out.to_csv(HERE / "entity_counts.csv", index=False)
    print("\nwrote entity_counts.csv (aggregate, no names)")

    edge = [{"monitoring_id": m, "edrpou": c}
            for m, s in zip(df["monitoring_id"], df["edrpou"]) for c in s]
    pd.DataFrame(edge).to_csv(HERE / "finding_edrpou_edges.csv", index=False)
    print(f"wrote finding_edrpou_edges.csv ({len(edge):,} finding-to-company edges)")

    if a.detail:
        rows = [{"name_key": n, "n_findings": rec[n],
                 "n_companies": len(hits.get(n, ())) + len(hits_i.get(n, ())),
                 "roles": "|".join(f"{k}:{v}" for k, v in roles.get(n, {}).items())}
                for n in sorted(rec, key=lambda x: -rec[x])]
        pd.DataFrame(rows).to_csv(HERE / "entity_names_DETAIL.csv", index=False,
                                  encoding="utf-8")
        print("wrote entity_names_DETAIL.csv  <-- contains personal names, linkage use only")


if __name__ == "__main__":
    main()
