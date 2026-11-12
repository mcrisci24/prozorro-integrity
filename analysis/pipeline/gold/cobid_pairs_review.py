# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Q7 follow-up: dump the pairs that survive the strictest name cap, for reading by hand.

`cobid_ownership_test.py` established that recurring co-bidders share an owner 24 times
more often than a random re-pairing of the same firms. Under the strictest national cap,
owner names attached to 10 firms or fewer, 188 pairs remain. That is small enough to read
one by one, which is the step that turns a rate into named companies.

For each pair this writes out both firms' EDRPOU, registered name, registration date and
status, the owner names they share and how rare each name is nationally, how many lots
they met on, and whether either firm appears in the AMCU bid-rigging register.

The one judgement the script makes for you is name relatedness. Two firms called
"ALFA" and "ALFA-PLUS" sharing a founder is an openly disclosed group and is not news;
two firms with nothing in common sharing a founder while bidding against each other on
the same lots forty times is the interesting case. The `name_overlap` column is the
Jaccard of the two firms' name tokens after stripping legal forms, so the file can be
sorted to put the interesting cases first.

Read-only, local. Inputs: cobid_rings.csv, edr_owners.csv, edr_entities.csv,
amcu_decisions_court.csv.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD, SILVER, require  # noqa: E402


import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# THE SINGLE MOST IMPORTANT NUMBER IN THIS PROJECT.
#
# CAP is the national name-frequency cap: we only treat two firms as sharing an owner
# if that owner's name appears on at most CAP companies in the whole country. Above
# that it is a common name, not a tycoon.
#
# This is not a knob to turn casually. It already cost us one published claim: an
# early 3.06x ownership enrichment that was common names rather than common control,
# withdrawn in C2. At a cap of 10 we get 188 pairs; uncapped we get 308 and most of
# the extras are Ukrainian equivalents of John Smith.
#
# Run studies/2_shared_owners/shared_officer_count.py to see the count at eight different caps
# before you change this.
CAP = 10
# Company statuses meaning the firm is dead or dying: terminated, in termination,
# bankruptcy proceedings opened. Flagged on the output so a reader knows whether a
# pair is still active or is historical.
DEAD = ("припинено", "в стані припинення", "порушено справу про банкрутство")

# Legal forms and filler that carry no identifying information.
# Words that carry no identifying information in a Ukrainian company name: legal
# forms (LLC, private enterprise), and filler like "firm" or "company". Stripped
# before comparing two names, otherwise every pair of LLCs looks related.
STOP = {
    "тов", "тзов", "пп", "пат", "прат", "дп", "кп", "фоп", "ат", "тдв", "вп", "ск",
    "фірма", "компанія", "група", "груп", "плюс", "україна", "украина", "ltd", "llc",
    "виробничо", "торгово", "торгівельна", "будівельна", "будівельно", "сервіс",
    "центр", "торговий", "дім", "підприємство", "приватне", "комунальне",
}


def norm_tokens(name: str) -> set:
    """Company name -> set of meaningful words, for the name-overlap check.

    Used to answer: do these two firms share part of their NAME as well as an owner?
    That matters a lot for interpretation. 146 of the 188 pairs share a name token,
    which means they are mostly OPENLY related companies rather than concealed ones.
    A screen that only finds openly related firms is a floor on the real number, not
    an estimate of it, and the write-ups have to say so.
    """
    """Tokens of a firm name, legal forms removed.

    Hyphens split. Keeping them joined was a bug: ETALON-BUDPROEKT and
    ETALON-BUDINZHYNIRYNH came out as one token each and scored as unrelated names
    when they obviously share a root.
    """
    s = unicodedata.normalize("NFKC", str(name)).upper()
    s = re.sub(r"[^0-9A-ZА-ЯЇІЄҐ']+", " ", s)
    return {t for t in s.split() if len(t) > 2 and t.lower() not in STOP}


# An owner row can be a parent company rather than a person. That is the cleanest form of
# common control and should not be mixed in with shared individuals.
RE_CORPORATE = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?)\b")
# Register rows sometimes repeat a person with a role word appended, so the same human
# counts twice. Strip the role before deduplicating.
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")


# Reading the pairs by hand turned up a category the summary statistics do not show: a
# state, municipal or budget-funded body co-bidding with a private firm it shares a person
# with. That is a different and more serious story than two private firms in one group, so
# it is classified rather than left to the eye.
RE_PUBLIC = re.compile(
    r"(ДЕРЖАВНЕ ПІДПРИЄМСТВО|КОМУНАЛЬНЕ |КОМУНАЛЬНА |ОБЛАВТОДОР|РАЙОННА ЛІКАРНЯ|"
    r"ЦЕНТРАЛЬНА РАЙОННА|МІСЬКА ЛІКАРНЯ|СЛУЖБА ЄДИНОГО ЗАМОВНИКА|"
    r"РАЙОННИЙ |МІЖГОСПОДАРСЬКИЙ|ТЕПЛОЕНЕРГО|ВОДОКАНАЛ|МІСЬКОЇ ОРГАНІЗАЦІЇ|"
    r"ОБЛАСНОЇ РАДИ|МІСЬКОЇ РАДИ|СІЛЬСЬКОЇ РАДИ|СЕЛИЩНОЇ РАДИ|"
    r"ДЕРЖАВНА |АКАДЕМІЇ НАУК|УНІВЕРСИТЕТ|ЛІЦЕЙ|ШКОЛА)")


def is_public(name: str) -> bool:
    return bool(RE_PUBLIC.search(str(name).upper()))


def is_corporate(owner: str) -> bool:
    """Is this "owner" actually another company rather than a person?

    A parent company owning two subsidiaries is ordinary disclosed group structure.
    A natural person on two ownership records is the interesting case. Counting
    corporate parents as people was the second of the three hand-review bugs: it
    inflated the shared-owner count with holding structures nobody is hiding.
    """
    return bool(RE_CORPORATE.search(owner))


def person_key(owner: str) -> str:
    """Strip a trailing role word so the same human matches across roles.

    The register writes the same person as "IVANOV IVAN IVANOVYCH" under founder and
    "IVANOV IVAN IVANOVYCH KERIVNYK" (director) under signer. Without stripping that
    suffix the same person looks like two people and the overlap count is wrong.
    This was one of three bugs found when the 188 pairs were read by hand.
    """
    return RE_ROLE.sub("", owner).strip()


def jaccard(a: set, b: set) -> float:
    """Overlap between two token sets: shared words over total distinct words.

    0 means the names have nothing in common, 1 means identical. Reported per pair
    as name_overlap so a reader can tell at a glance whether a link is between
    obviously-related firms or two names that look unconnected.
    """
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main() -> None:
    own = pd.read_csv(require(SILVER / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    # nat is how many distinct firms each owner name appears on nationally. Dropping
    # everyone above CAP is what separates "these two firms share a specific person"
    # from "these two firms both have someone called Melnyk".
    capped = own[own["party_norm"].map(nat) <= CAP]
    sets = capped.groupby("edrpou")["party_norm"].apply(set).to_dict()
    print(f"owner register {len(own):,} rows; under a cap of {CAP} firms per name "
          f"{len(capped):,} rows over {len(sets):,} firms")

    ent = pd.read_csv(require(SILVER / "edr_entities.csv"), dtype=str)
    ent["edrpou"] = ent["edrpou"].str.strip()
    ent["reg_dt"] = pd.to_datetime(ent["reg_date"], errors="coerce")
    ent.loc[(ent["reg_dt"] < "1991-01-01") | (ent["reg_dt"] > "2026-12-31"), "reg_dt"] = pd.NaT
    ent["dead"] = ent["stan"].fillna("").str.startswith(DEAD)
    g = ent.groupby("edrpou").agg(name=("name", "first"), reg=("reg_dt", "min"),
                                  dead=("dead", "max"), stan=("stan", "first"))
    info = g.to_dict("index")

    amcu = pd.read_csv(SILVER / "amcu_decisions_court.csv", dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())
    print(f"entity register {len(ent):,} rows over {g.shape[0]:,} firms; "
          f"AMCU register {len(sanctioned):,} sanctioned codes")

    rings = pd.read_csv(GOLD / "cobid_rings.csv",
                        dtype={"firm_a": str, "firm_b": str})
    rings["firm_a"] = rings["firm_a"].str.strip()
    rings["firm_b"] = rings["firm_b"].str.strip()

    rows = []
    for _, r in rings.iterrows():
        a, b = r["firm_a"], r["firm_b"]
        sa, sb = sets.get(a), sets.get(b)
        if not sa or not sb:
            continue
        shared = sa & sb
        if not shared:
            continue
        corp = sorted(o for o in shared if is_corporate(o))
        people = sorted({person_key(o) for o in shared if not is_corporate(o)})
        ia, ib = info.get(a, {}), info.get(b, {})
        na, nb = ia.get("name", ""), ib.get("name", "")
        rows.append({
            "n_shared_lots": int(r["n_shared_lots"]),
            "first_together": r["first_together"],
            "edrpou_a": a, "name_a": na,
            "edrpou_b": b, "name_b": nb,
            "shared_owners": " | ".join(sorted(shared)),
            "shared_people": " | ".join(people),
            "shared_companies": " | ".join(corp),
            "n_shared_people": len(people),
            "n_shared_companies": len(corp),
            "link_type": ("corporate parent" if corp and not people
                          else "person and parent" if corp and people
                          else "shared person"),
            "rarest_name_firms": int(min(nat[o] for o in shared)),
            "name_overlap": round(jaccard(norm_tokens(na), norm_tokens(nb)), 3),
            "a_sole_trader": len(a) == 10, "b_sole_trader": len(b) == 10,
            "a_public": is_public(na), "b_public": is_public(nb),
            "public_private": is_public(na) != is_public(nb),
            "a_sanctioned": a in sanctioned, "b_sanctioned": b in sanctioned,
            "reg_a": ia.get("reg").date() if pd.notna(ia.get("reg")) else "",
            "reg_b": ib.get("reg").date() if pd.notna(ib.get("reg")) else "",
            "dead_a": bool(ia.get("dead", False)), "dead_b": bool(ib.get("dead", False)),
        })

    d = pd.DataFrame(rows).sort_values(
        ["name_overlap", "n_shared_lots"], ascending=[True, False]).reset_index(drop=True)
    # utf-8-sig, not plain utf-8: the BOM is what stops Excel on Windows from
    # mangling every Cyrillic name in this file into mojibake when somebody opens it.
    d.to_csv(GOLD / "cobid_pairs_cap10_DETAIL.csv", index=False, encoding="utf-8-sig")
    print(f"\n{len(d)} pairs share an owner under the cap of {CAP}\n")

    # ------------------------------------------------------------ structure
    firms = pd.unique(np.concatenate([d["edrpou_a"], d["edrpou_b"]]))
    print(f"  distinct firms involved            : {len(firms):,}")
    print(f"  pairs where EITHER firm is in AMCU : "
          f"{int((d['a_sanctioned'] | d['b_sanctioned']).sum())}")
    print(f"  pairs where BOTH firms are in AMCU : "
          f"{int((d['a_sanctioned'] & d['b_sanctioned']).sum())}")
    print(f"  pairs involving a sole trader      : "
          f"{int((d['a_sole_trader'] | d['b_sole_trader']).sum())}")
    print(f"  pairs with a dissolved firm        : "
          f"{int((d['dead_a'] | d['dead_b']).sum())}")

    # The count on its own means nothing without the base rate. The right comparison is not
    # all firms, it is all 150,994 recurring pairs, since those are the pairs this set was
    # drawn from. Doing it both ways also separates two very different claims: that the
    # pair contains a sanctioned firm, which is mostly just a reflection of how much
    # sanctioned firms bid, and that BOTH firms are sanctioned, which is what AMCU
    # adjudicating a pair of co-conspirators actually looks like.
    ra = rings["firm_a"].isin(sanctioned)
    rb = rings["firm_b"].isin(sanctioned)
    base_both, base_either = int((ra & rb).sum()), int((ra | rb).sum())
    n_both = int((d["a_sanctioned"] & d["b_sanctioned"]).sum())
    n_either = int((d["a_sanctioned"] | d["b_sanctioned"]).sum())
    from scipy import stats
    print("\n  AMCU enrichment against all recurring pairs, not against all firms:")
    print(f"    {'':<18}{'this set':>12}{'all pairs':>12}{'ratio':>9}{'p':>12}")
    for lab, k, base in (("both sanctioned", n_both, base_both),
                         ("either sanctioned", n_either, base_either)):
        o, p = stats.fisher_exact([[k, len(d) - k], [base, len(rings) - base]])
        print(f"    {lab:<18}{k / len(d) * 100:>11.2f}%{base / len(rings) * 100:>11.2f}%"
              f"{(k / len(d)) / (base / len(rings)):>8.1f}x{p:>12.2g}")
    print("    Only the first line is a result. The second is what you would expect from")
    print("    sanctioned firms simply being active bidders.")

    pp = d["public_private"]
    print()
    print(f"  pairs pairing a PUBLIC body with a PRIVATE firm : {int(pp.sum())} "
          f"({pp.mean() * 100:.0f}%)")
    print(f"    of those, both names unrelated               : "
          f"{int((pp & (d['name_overlap'] == 0)).sum())}")
    print(f"    of those, either firm in the AMCU register   : "
          f"{int((pp & (d['a_sanctioned'] | d['b_sanctioned'])).sum())}")

    rel = d["name_overlap"] > 0
    print(f"\n  pairs whose names share a token    : {int(rel.sum())} "
          f"({rel.mean() * 100:.0f}%)  <- openly related, a disclosed group")
    print(f"  pairs with NO name overlap         : {int((~rel).sum())} "
          f"({(~rel).mean() * 100:.0f}%)  <- unrelated on their face")

    print(f"\n  shared lots: median {d['n_shared_lots'].median():.0f}, "
          f"p90 {d['n_shared_lots'].quantile(0.9):.0f}, max {d['n_shared_lots'].max():,}")
    print(f"  people shared per pair: median {d['n_shared_people'].median():.0f}, "
          f"max {d['n_shared_people'].max()}")
    print("\n  how the two firms are linked:")
    for k, v in d["link_type"].value_counts().items():
        print(f"    {k:<22}{v:>4} pairs  ({v / len(d) * 100:.0f}%)")

    # Firms appearing in many pairs are hubs: one owner holding several bidders.
    hub = pd.Series(np.concatenate([d["edrpou_a"], d["edrpou_b"]])).value_counts()
    print(f"\n  firms appearing in 3 or more pairs : {int((hub >= 3).sum())}")
    print(f"  largest number of pairs one firm is in: {hub.iloc[0]} "
          f"(EDRPOU {hub.index[0]})")

    # Clusters: connected components over the pair graph are the candidate rings.
    parent = {f: f for f in firms}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, r in d.iterrows():
        ra, rb = find(r["edrpou_a"]), find(r["edrpou_b"])
        if ra != rb:
            parent[ra] = rb
    comp = pd.Series({f: find(f) for f in firms}).value_counts()
    print(f"\n  connected groups of firms          : {len(comp)}")
    print(f"  groups of 3 or more firms          : {int((comp >= 3).sum())}")
    print(f"  largest group                      : {comp.iloc[0]} firms")
    print(f"  size distribution                  : "
          f"{dict(comp.value_counts().sort_index())}")

    print("\nwrote cobid_pairs_cap10_DETAIL.csv  (gitignored; names are for linkage)")
    print("Sorted with the lowest name overlap first, so the pairs that look unrelated")
    print("on their face but share a rare owner are at the top.")


if __name__ == "__main__":
    main()
