# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""How many firms genuinely share an officer or owner? Matt says hundreds, we said more.

Matt ran this test himself and found "several hundred", and warned that many of those
may be distinct people who happen to share a name. He is right to warn about it: the
same error already bit this project once, when a 3.06x ownership enrichment turned out
to be common names rather than common control.

So the disagreement is probably not about who is correct. It is about which number each
of us quoted, because "firms sharing an owner" has at least six defensible definitions
and they differ by two orders of magnitude. This prints all of them side by side so the
team can agree on one.

The axes that matter:

  NAME CAP. A name attached to 400 firms nationally is a common name, not a tycoon.
  Capping by national frequency is the single biggest lever on the count.

  CO-BIDDING. Two firms sharing an owner is ordinary. Two firms sharing an owner AND
  repeatedly bidding against each other on the same lots is the thing worth looking at.

  CORPORATE VS NATURAL. A parent company owning two subsidiaries is disclosed group
  structure. A natural person on two ownership records is the interesting case.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, EDR, require  # noqa: E402

import re

import pandas as pd

RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?)\b")
CAPS = [None, 100, 50, 20, 10, 5, 3, 2]


def main() -> None:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2].copy()
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    own["is_corp"] = own["party_norm"].map(lambda s: bool(RE_CORP.search(s)))
    nat = own.groupby("person")["edrpou"].nunique()
    print(f"owner register: {len(own):,} rows, {nat.size:,} distinct owner names, "
          f"{own['edrpou'].nunique():,} firms")

    rings = pd.read_csv(AMCU / "cobid_rings.csv", dtype={"firm_a": str, "firm_b": str})
    rings["firm_a"] = rings["firm_a"].str.strip()
    rings["firm_b"] = rings["firm_b"].str.strip()
    pairset = set(map(tuple, rings[["firm_a", "firm_b"]].to_numpy()))
    pairset |= {(b, a) for a, b in pairset}
    print(f"recurring co-bidding pairs (3+ shared lots): {len(rings):,}\n")

    print(f"{'name cap':<12}{'people on 2+ firms':>20}{'firms they touch':>19}"
          f"{'...of which natural':>21}{'co-bidding pairs':>19}")
    rows = []
    for cap in CAPS:
        sub = own if cap is None else own[own["person"].map(nat) <= cap]
        g = sub.groupby("person")["edrpou"].apply(set)
        multi = g[g.map(len) >= 2]
        firms = set().union(*multi) if len(multi) else set()

        # natural persons only: no corporate token on any row carrying that name
        corp_any = sub.groupby("person")["is_corp"].any()
        n_nat = int((~corp_any.reindex(multi.index).fillna(False)).sum())

        # co-bidding pairs linked by one of these people. A name on more than 60 firms
        # is a collision, not a person, so it is not expanded: one common name would
        # otherwise dominate the count through its own quadratic blow-up.
        linked = set()
        for fs in multi.values:
            if len(fs) > 60:
                continue
            fl = sorted(fs)
            for i in range(len(fl)):
                for j in range(i + 1, len(fl)):
                    if (fl[i], fl[j]) in pairset:
                        linked.add((fl[i], fl[j]))

        lab = "none" if cap is None else f"<= {cap}"
        print(f"{lab:<12}{len(multi):>20,}{len(firms):>19,}{n_nat:>21,}{len(linked):>19,}")
        rows.append({"name_cap": cap, "people_2plus_firms": len(multi),
                     "firms_touched": len(firms), "natural_people": n_nat,
                     "cobidding_pairs_linked": len(linked)})

    pd.DataFrame(rows).to_csv(EDR / "shared_officer_counts.csv", index=False)

    print(f"\n{'=' * 78}\nRECONCILING THE TWO NUMBERS\n{'=' * 78}")
    strict = [r for r in rows if r["name_cap"] == 10][0]
    none = [r for r in rows if r["name_cap"] is None][0]
    print(f"  with no cap at all      : {none['people_2plus_firms']:,} people link "
          f"{none['firms_touched']:,} firms")
    print(f"  at a 10-firm cap        : {strict['people_2plus_firms']:,} people link "
          f"{strict['firms_touched']:,} firms")
    print(f"  of those, actually co-bidding against each other: "
          f"{strict['cobidding_pairs_linked']:,} distinct pairs")
    print("\n  The headline 24x result and the 188 pairs use the LAST line, not the")
    print("  first. If a number in the thousands was quoted for linked officers, it")
    print("  came from an uncapped count of people on two or more ownership records,")
    print("  which is a different and much weaker object: it includes every common")
    print("  name and every ordinary parent company with two subsidiaries.")
    print("\n  Matt's several hundred and our 188 are probably the same finding counted")
    print("  at different strictness. The thing to agree on is the definition before")
    print("  anyone quotes a count.")


if __name__ == "__main__":
    main()
