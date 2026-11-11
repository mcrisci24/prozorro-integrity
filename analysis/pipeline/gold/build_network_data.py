# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Build the company-to-owner bipartite graph, with enforcement history attached.

This is the data layer behind network.html. The shape is the same as a compound-to-microbe
plot: two columns of nodes, one line per relationship. Here the left column is companies,
the right column is the people who own them, and a line means that person is on that
company's ownership record.

What makes it worth looking at rather than just pretty is what is attached to each node:

  * whether AMCU found the company committed bid rigging, and when
  * whether a court later upheld or annulled that finding
  * whether the company was still entering new co-bidding relationships after its
    decision date, which is the "are they still bidding" question
  * whether the company was registered AFTER one of its owners was sanctioned elsewhere,
    which is the "are they forming new companies" question

The last one is the point. Article 17 of the procurement law makes a bid-rigging finding
in the previous three years a mandatory ground for refusing a bidder, so a sanctioned firm
is supposed to be out. A new company registered by the same person after that date, which
then bids, is the obvious way around it. This script flags those as successor candidates.
It does not call them evasion, because a person starting another company is ordinary and
the register cannot see intent.

Scope. The graph is seeded from the 367 firms in the 188 strict-cap pairs, then extended to
every other company those same people own, which is what makes successor companies visible.
Going wider than that produces a hairball nobody can read.

Read-only, local. Writes network_data.json next to network.html.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

HERE = AMCU
EDR = EDR
OUT = HERE / "network_data.json"
CAP = 10                 # national frequency cap on an owner name
MAX_OTHER = 14           # cap on extra companies pulled in per person
DEAD = ("припинено", "в стані припинення", "порушено справу про банкрутство")
RE_CORP = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?)\b")
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_PUBLIC = re.compile(
    r"(ДЕРЖАВНЕ ПІДПРИЄМСТВО|КОМУНАЛЬНЕ |КОМУНАЛЬНА |ОБЛАВТОДОР|РАЙОННА ЛІКАРНЯ|"
    r"ЦЕНТРАЛЬНА РАЙОННА|МІСЬКА ЛІКАРНЯ|СЛУЖБА ЄДИНОГО ЗАМОВНИКА|РАЙОННИЙ |"
    r"МІЖГОСПОДАРСЬКИЙ|ТЕПЛОЕНЕРГО|ВОДОКАНАЛ|МІСЬКОЇ ОРГАНІЗАЦІЇ|ОБЛАСНОЇ РАДИ|"
    r"МІСЬКОЇ РАДИ|СІЛЬСЬКОЇ РАДИ|СЕЛИЩНОЇ РАДИ|ДЕРЖАВНА |АКАДЕМІЇ НАУК|УНІВЕРСИТЕТ|"
    r"ЛІЦЕЙ|ШКОЛА)")
LEGAL = re.compile(
    r"^(ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ|ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|"
    r"ПУБЛІЧНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПРИВАТНЕ ПІДПРИЄМСТВО|ДЕРЖАВНЕ ПІДПРИЄМСТВО|"
    r"ДОЧІРНЄ ПІДПРИЄМСТВО|КОМУНАЛЬНЕ ПІДПРИЄМСТВО|МАЛЕ ПРИВАТНЕ ПІДПРИЄМСТВО|"
    r"ПРИВАТНЕ МАЛЕ ПІДПРИЄМСТВО|НАУКОВО-ВИРОБНИЧЕ ПІДПРИЄМСТВО|КОЛЕКТИВНЕ ПІДПРИЄМСТВО)\s+")


def short(name: str) -> str:
    """Drop the legal form so a label fits on screen."""
    s = unicodedata.normalize("NFKC", str(name)).strip().strip('"')
    s = LEGAL.sub("", s.upper()).strip().strip('"')
    return (s[:38] + "...") if len(s) > 41 else s


def main() -> None:
    # ----------------------------------------------------------------- inputs
    pairs = pd.read_csv(HERE / "cobid_pairs_cap10_DETAIL.csv", dtype=str)
    seeds = set(pairs["edrpou_a"]) | set(pairs["edrpou_b"])
    print(f"seed firms from the strict-cap pairs: {len(seeds):,}")

    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].map(nat) <= CAP].copy()
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    own["is_corp"] = own["party_norm"].map(lambda s: bool(RE_CORP.search(s)))

    # The people who connect the seed firms, then every other firm they own.
    people = set(own.loc[own["edrpou"].isin(seeds), "person"])
    sub = own[own["person"].isin(people)]
    firms = set(sub["edrpou"])
    print(f"people linking them: {len(people):,}; firms they touch in total: {len(firms):,}")

    # Foreign corporate owners, from the tightened detector in data/edr. A firm is
    # flagged when a foreign LEGAL ENTITY appears on its ownership record. It cannot see
    # a foreign natural person, nor a Ukrainian holding whose own owner is abroad, so the
    # flag is a floor.
    fo = {}
    fp = EDR / "foreign_owned_firms.csv"
    if fp.exists():
        f = pd.read_csv(fp, dtype=str)
        fo = {r["edrpou"].strip(): (r["jurisdictions"], r["foreign_owners"])
              for _, r in f.iterrows()}
        print(f"foreign-owned firms on file: {len(fo):,}")

    ent = pd.read_csv(require(EDR / "edr_entities.csv"), dtype=str)
    ent["edrpou"] = ent["edrpou"].str.strip()
    ent = ent[ent["edrpou"].isin(firms)]
    ent["reg_dt"] = pd.to_datetime(ent["reg_date"], errors="coerce")
    ent.loc[(ent["reg_dt"] < "1991-01-01") | (ent["reg_dt"] > "2026-12-31"), "reg_dt"] = pd.NaT
    ent["dead"] = ent["stan"].fillna("").str.startswith(DEAD)
    einfo = ent.groupby("edrpou").agg(name=("name", "first"), reg=("reg_dt", "min"),
                                      dead=("dead", "max")).to_dict("index")

    amcu = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    amcu["dt"] = pd.to_datetime(amcu["decision_date"], errors="coerce",
                                format="mixed", dayfirst=True)
    amcu["code"] = amcu["code"].str.strip()
    ainfo = amcu.groupby("code").agg(
        first_dec=("dt", "min"), last_dec=("dt", "max"),
        n_dec=("decision_number", "nunique"),
        statuses=("court_status", lambda s: sorted(set(s.dropna()) - {"none"}))
    ).to_dict("index")

    # Firm-level bidding economics. win_rate and share_single_bid are the local stand-in
    # for the cover-bidding test until cover_bidding.py returns per-lot outcomes. A pair
    # where one firm wins often and the other almost never, while the two keep meeting on
    # the same lots, is what staged competition looks like from the outside.
    econ = pd.read_csv(HERE / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    econ["edrpou"] = econ["edrpou"].str.strip()
    # Blank codes collapse to one index value and break set_index, so drop them first.
    econ = econ[econ["edrpou"].notna() & (econ["edrpou"] != "")].drop_duplicates("edrpou")
    ec = econ.set_index("edrpou")[["n_bids", "n_wins", "win_rate", "mean_bidders",
                                   "share_single_bid", "won_value", "n_buyers"]
                                  ].to_dict("index")

    rings = pd.read_csv(HERE / "cobid_rings.csv", dtype={"firm_a": str, "firm_b": str})
    rings["firm_a"] = rings["firm_a"].str.strip()
    rings["firm_b"] = rings["firm_b"].str.strip()
    rings["ft"] = pd.to_datetime(rings["first_together"], errors="coerce")
    inscope = rings[rings["firm_a"].isin(firms) | rings["firm_b"].isin(firms)]
    # Latest date each firm was seen entering a co-bidding relationship.
    last_seen, cobid_deg = {}, {}
    for _, r in inscope.iterrows():
        for f in (r["firm_a"], r["firm_b"]):
            if f in firms:
                if pd.notna(r["ft"]) and (f not in last_seen or r["ft"] > last_seen[f]):
                    last_seen[f] = r["ft"]
                cobid_deg[f] = cobid_deg.get(f, 0) + 1

    # ----------------------------------------------------------- company nodes
    # Keep every seed, plus other companies of the same people up to a cap, so one
    # prolific owner cannot swamp the picture.
    keep = set(seeds)
    for person, grp in sub.groupby("person"):
        extras = [e for e in grp["edrpou"].unique() if e not in seeds]
        extras.sort(key=lambda e: cobid_deg.get(e, 0), reverse=True)
        keep.update(extras[:MAX_OTHER])

    companies, n_succ = [], 0
    for f in sorted(keep):
        info = einfo.get(f, {})
        a = ainfo.get(f)
        reg = info.get("reg")
        owners = sorted(set(sub.loc[sub["edrpou"] == f, "person"]))
        # Successor candidate: registered after one of its owners was sanctioned at
        # another firm. Compare against the owner's EARLIEST decision anywhere else.
        succ_after = None
        for p in owners:
            for other in sub.loc[sub["person"] == p, "edrpou"].unique():
                if other == f:
                    continue
                oa = ainfo.get(other)
                if oa and pd.notna(oa["first_dec"]) and pd.notna(reg) and reg > oa["first_dec"]:
                    d = oa["first_dec"]
                    if succ_after is None or d < succ_after:
                        succ_after = d
        if succ_after is not None:
            n_succ += 1
        ls = last_seen.get(f)
        e = ec.get(f) or {}
        # Size tier from money won, with bid count as the tiebreak. Quartiles of the
        # screened population: p25 97k, median 769k, p75 4.1m, p90 14.5m UAH. A visual
        # that does not separate a 250m road builder from a 50k stationery supplier
        # invites the reader to treat a line between them as comparable to a line
        # between two equals, which it is not.
        wv = e.get("won_value")
        wv = float(wv) if wv == wv and wv is not None else 0.0
        nb = int(e["n_bids"]) if e.get("n_bids") == e.get("n_bids") and e else 0
        if wv >= 14_500_000 or nb >= 61:
            tier, tiern = "large", 4
        elif wv >= 4_000_000 or nb >= 24:
            tier, tiern = "medium", 3
        elif wv >= 97_000 or nb >= 5:
            tier, tiern = "small", 2
        else:
            tier, tiern = "micro", 1
        companies.append({
            "id": f,
            "label": short(info.get("name", f)),
            "full": str(info.get("name", "")),
            "reg": reg.date().isoformat() if pd.notna(reg) else None,
            "dead": bool(info.get("dead", False)),
            "public": bool(RE_PUBLIC.search(str(info.get("name", "")).upper())),
            "seed": f in seeds,
            "sanctioned": a is not None,
            "n_decisions": int(a["n_dec"]) if a else 0,
            "first_dec": a["first_dec"].date().isoformat()
                         if a and pd.notna(a["first_dec"]) else None,
            "court": (a["statuses"] or ["not appealed"])[0] if a else None,
            "cobid_pairs": cobid_deg.get(f, 0),
            "last_cobid": ls.date().isoformat() if ls is not None and pd.notna(ls) else None,
            "bid_after_decision": bool(
                a and ls is not None and pd.notna(ls) and pd.notna(a["first_dec"])
                and ls > a["first_dec"]),
            "successor_after": succ_after.date().isoformat() if succ_after is not None else None,
            "n_bids": nb,
            "won_value": round(wv),
            "n_buyers": int(e["n_buyers"]) if e.get("n_buyers") == e.get("n_buyers") and e else 0,
            "size": tier, "size_n": tiern,
            "foreign": f in fo,
            "foreign_jurisdiction": fo.get(f, ("", ""))[0],
            "foreign_owner": fo.get(f, ("", ""))[1],
            "win_rate": round(float(e["win_rate"]), 3) if e.get("win_rate") == e.get("win_rate") and e else None,
            "mean_bidders": round(float(e["mean_bidders"]), 2) if e.get("mean_bidders") == e.get("mean_bidders") and e else None,
            "owners": owners,
        })

    # ------------------------------------------------------------ people nodes
    cset = {c["id"] for c in companies}
    plinks = sub[sub["edrpou"].isin(cset)]
    persons = []
    for p, grp in plinks.groupby("person"):
        fs = sorted(set(grp["edrpou"]))
        san = [f for f in fs if ainfo.get(f)]
        persons.append({
            "id": p, "label": short(p), "full": p,
            "is_corp": bool(grp["is_corp"].any()),
            "n_firms": len(fs), "n_sanctioned_firms": len(san),
            "national": int(nat.get(p, 0)),
        })

    edges = [{"c": r["edrpou"], "p": r["person"]}
             for _, r in plinks[["edrpou", "person"]].drop_duplicates().iterrows()]

    # Co-bidding edges between companies both on screen, for the optional overlay.
    cob = [{"a": r["firm_a"], "b": r["firm_b"], "n": int(r["n_shared_lots"])}
           for _, r in inscope.iterrows()
           if r["firm_a"] in cset and r["firm_b"] in cset]

    # ---- staged-competition flag on the co-bid edges we can see locally.
    # Both firms known, both bid enough to have a rate, and the win rates are far apart:
    # one wins at least 25% of what it enters while the other wins under 5%. That is the
    # shape of a pair where only one of them is really trying.
    staged = 0
    for k in cob:
        ea, eb = ec.get(k["a"]) or {}, ec.get(k["b"]) or {}
        wa, wb = ea.get("win_rate"), eb.get("win_rate")
        na, nb = ea.get("n_bids", 0) or 0, eb.get("n_bids", 0) or 0
        ok = (wa == wa and wb == wb and wa is not None and wb is not None
              and na >= 5 and nb >= 5)
        k["staged"] = bool(ok and max(wa, wb) >= 0.25 and min(wa, wb) < 0.05)
        k["win_a"] = round(float(wa), 3) if ok else None
        k["win_b"] = round(float(wb), 3) if ok else None
        staged += k["staged"]

    data = {"companies": companies, "people": persons, "edges": edges, "cobid": cob,
            "meta": {"cap": CAP, "n_seed": len(seeds),
                     "n_sanctioned": sum(c["sanctioned"] for c in companies),
                     "n_successor": n_succ,
                     "n_bid_after": sum(c["bid_after_decision"] for c in companies),
                     "n_public": sum(c["public"] for c in companies),
                     "n_foreign": sum(c["foreign"] for c in companies),
                     "n_staged": staged}}
    OUT.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    m = data["meta"]
    print(f"\ncompanies {len(companies):,}  people {len(persons):,}  "
          f"ownership edges {len(edges):,}  co-bid edges {len(cob):,}")
    print(f"  sanctioned by AMCU                          : {m['n_sanctioned']:,}")
    print(f"  still entering co-bids after their decision : {m['n_bid_after']:,}")
    print(f"  registered after an owner was sanctioned    : {m['n_successor']:,}")
    print(f"  public bodies                               : {m['n_public']:,}")
    print(f"  with a foreign corporate owner              : {m['n_foreign']:,}")
    print(f"  co-bid edges with a one-sided win split     : {m['n_staged']:,} "
          f"of {len(cob):,}")
    print(f"\nwrote {OUT.name} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
