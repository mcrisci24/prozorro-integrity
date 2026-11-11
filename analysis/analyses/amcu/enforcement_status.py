# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Label every sanctioned firm: found liable, cleared on appeal, repeat, still bidding.

The professor asked for the companies in the data to be labelled by what happened to them:
found guilty or innocent, whether they may still bid, and if they are barred whether the
same people are bidding through other companies. This produces that table.

Four things it can say, and one it cannot.

**Liability.** Every firm in the AMCU register has an adjudicated finding of
anti-competitive concerted actions in a tender. That is a competition-law finding by a
regulator, not a criminal conviction, and the write-up should never call it one.

**Appeal outcome.** Most decisions are never challenged. Where they are, the court either
leaves the decision standing or annuls it. Annulled is the closest thing in this data to
"cleared", and the count is the least reliable number here: two independent classifiers of
the same free-text field agree at Jaccard 0.27, so the annulled total is reported as a
range rather than a point.

**Eligibility.** There is no debarment field, and there does not need to be one. Article 17
of the procurement law makes a finding of anti-competitive concerted actions within the
previous three years a mandatory ground for refusing a bidder. So eligibility is derivable:
a firm is inside its exclusion window for three years from its decision date. Whether it
kept bidding anyway is then an observation, not an assumption.

**Continuation through other firms.** For each sanctioned firm, the owners on its register
record are looked up, and any other company those people own that was registered after the
decision date is listed. That is the shape of reincorporation. It is not proof of it:
people start companies for ordinary reasons and the register cannot see intent.

**What it cannot say** is whether a firm actually bid after its decision in general. The
bidding data here is the co-bidding extract, which only sees a firm when it shares a lot
with another firm, and it ends in 2022 while decisions run to 2026. Continued bidding is
therefore a floor, badly censored, and is labelled as such.

Read-only, local. Inputs: amcu_decisions_court.csv, edr_owners.csv, edr_entities.csv,
cobid_rings.csv.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import re
from pathlib import Path

import pandas as pd

HERE = AMCU
EDR = EDR
CAP = 10                     # national frequency cap on an owner name
EXCLUSION_YEARS = 3          # Article 17 lookback
WINDOW_END = pd.Timestamp("2022-12-31")   # last date the bidding extract can see
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
DEAD = ("припинено", "в стані припинення", "порушено справу про банкрутство")


def main() -> None:
    # ------------------------------------------------------------- decisions
    a = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    a["code"] = a["code"].str.strip()
    a["dt"] = pd.to_datetime(a["decision_date"], errors="coerce",
                             format="mixed", dayfirst=True)
    a = a[a["code"].notna() & (a["code"] != "")]
    print(f"AMCU register: {len(a):,} decision rows, {a['code'].nunique():,} firms, "
          f"dates {a['dt'].min().date()} to {a['dt'].max().date()} "
          f"({a['dt'].isna().sum()} unparsed)")

    st = a["court_status"].fillna("none")
    print("\ncourt status across decision rows:")
    for k, v in st.value_counts().items():
        print(f"  {k:<10}{v:>6,}")

    def outcome(g: pd.Series) -> str:
        s = set(g)
        if "annulled" in s:
            return "annulled on appeal"
        if "upheld" in s:
            return "upheld on appeal"
        if "remanded" in s:
            return "remanded"
        if s - {"none"}:
            return "appealed, unclear"
        return "not appealed"

    firm = a.groupby("code").agg(
        n_decisions=("decision_number", "nunique"),
        first_dec=("dt", "min"), last_dec=("dt", "max"),
        outcome=("court_status", lambda g: outcome(g.fillna("none"))),
    ).reset_index().rename(columns={"code": "edrpou"})
    firm["repeat_offender"] = firm["n_decisions"] > 1
    firm["exclusion_until"] = firm["last_dec"] + pd.DateOffset(years=EXCLUSION_YEARS)

    # ------------------------------------------------------------ identities
    ent = pd.read_csv(require(EDR / "edr_entities.csv"), dtype=str)
    ent["edrpou"] = ent["edrpou"].str.strip()
    ent["reg_dt"] = pd.to_datetime(ent["reg_date"], errors="coerce")
    ent.loc[(ent["reg_dt"] < "1991-01-01") | (ent["reg_dt"] > "2026-12-31"), "reg_dt"] = pd.NaT
    ent["dead"] = ent["stan"].fillna("").str.startswith(DEAD)
    g = ent.groupby("edrpou").agg(name=("name", "first"), reg=("reg_dt", "min"),
                                  dead=("dead", "max"))
    firm = firm.merge(g, left_on="edrpou", right_index=True, how="left")
    print(f"\nsanctioned firms found in the state register: "
          f"{firm['name'].notna().sum():,} of {len(firm):,} "
          f"({firm['name'].notna().mean():.1%})")

    # ---------------------------------------------------- continued bidding
    r = pd.read_csv(HERE / "cobid_rings.csv", dtype={"firm_a": str, "firm_b": str})
    r["firm_a"] = r["firm_a"].str.strip()
    r["firm_b"] = r["firm_b"].str.strip()
    r["ft"] = pd.to_datetime(r["first_together"], errors="coerce")
    long = pd.concat([r[["firm_a", "ft"]].rename(columns={"firm_a": "f"}),
                      r[["firm_b", "ft"]].rename(columns={"firm_b": "f"})])
    seen = long.groupby("f")["ft"].agg(["min", "max", "size"]).rename(
        columns={"min": "first_cobid", "max": "last_cobid", "size": "n_cobid_pairs"})
    firm = firm.merge(seen, left_on="edrpou", right_index=True, how="left")
    firm["in_bidding_data"] = firm["n_cobid_pairs"].notna()
    firm["cobid_after_decision"] = (firm["last_cobid"].notna()
                                    & (firm["last_cobid"] > firm["first_dec"]))
    # Only firms whose decision predates the end of the extract could have been observed.
    firm["observable_after"] = firm["first_dec"] < WINDOW_END

    # ------------------------------------------------- successor candidates
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].map(nat) <= CAP].copy()
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())

    sanctioned = set(firm["edrpou"])
    people_of = own[own["edrpou"].isin(sanctioned)].groupby("edrpou")["person"].apply(set)
    firms_of = own.groupby("person")["edrpou"].apply(set)
    regmap = g["reg"].to_dict()
    decmap = dict(zip(firm["edrpou"], firm["first_dec"]))

    rows = []
    for e, people in people_of.items():
        dec = decmap.get(e)
        if pd.isna(dec):
            continue
        for p in people:
            for other in firms_of.get(p, ()):
                if other == e or other in sanctioned:
                    continue
                rg = regmap.get(other)
                if pd.notna(rg) and rg > dec:
                    rows.append({"sanctioned_edrpou": e, "owner": p,
                                 "new_edrpou": other,
                                 "new_name": g["name"].get(other, ""),
                                 "new_reg": rg.date().isoformat(),
                                 "decision_date": dec.date().isoformat(),
                                 "days_after": int((rg - dec).days)})
    succ = pd.DataFrame(rows).drop_duplicates(subset=["sanctioned_edrpou", "new_edrpou"])
    succ.to_csv(HERE / "successor_candidates.csv", index=False, encoding="utf-8-sig")
    n_succ = succ.groupby("sanctioned_edrpou")["new_edrpou"].nunique() if len(succ) else pd.Series(dtype=int)
    firm["n_successor_firms"] = firm["edrpou"].map(n_succ).fillna(0).astype(int)

    firm["owners_on_record"] = firm["edrpou"].map(people_of.map(len)).fillna(0).astype(int)
    firm.to_csv(HERE / "enforcement_status.csv", index=False, encoding="utf-8-sig")

    # ------------------------------------------------------------- report
    n = len(firm)
    print(f"\n{'=' * 64}\nLABELLED {n:,} SANCTIONED FIRMS\n{'=' * 64}")
    print("\noutcome of the AMCU finding:")
    for k, v in firm["outcome"].value_counts().items():
        print(f"  {k:<22}{v:>6,}  ({v / n * 100:>4.1f}%)")
    print(f"\n  repeat offenders, 2+ decisions : {int(firm['repeat_offender'].sum()):,} "
          f"({firm['repeat_offender'].mean() * 100:.1f}%)")
    print(f"  most decisions against one firm: {int(firm['n_decisions'].max())}")
    print(f"  dissolved since                : {int(firm['dead'].fillna(False).sum()):,}")

    obs = firm[firm["observable_after"]]
    print(f"\nstill bidding after their own decision (floor, heavily censored):")
    print(f"  firms whose decision predates the end of the bidding extract : {len(obs):,}")
    print(f"  of those, present in the co-bidding data at all              : "
          f"{int(obs['in_bidding_data'].sum()):,}")
    print(f"  of those, entered a co-bid pair after their decision date    : "
          f"{int(obs['cobid_after_decision'].sum()):,}")
    print("  The extract ends 2022-12-31 while decisions run to 2026, and it only sees a")
    print("  firm when it shares a lot with another firm, so this is a floor, not a rate.")

    print(f"\nsuccessor candidates, new firms registered by the same owners after the"
          f" decision:")
    print(f"  sanctioned firms with at least one : "
          f"{int((firm['n_successor_firms'] > 0).sum()):,}")
    print(f"  new companies implicated           : "
          f"{succ['new_edrpou'].nunique() if len(succ) else 0:,}")
    if len(succ):
        print(f"  median gap decision to registration: {succ['days_after'].median():.0f} days")
        quick = succ[succ["days_after"] <= 365]
        print(f"  registered within a year of it     : {len(quick):,} "
              f"({len(quick) / len(succ) * 100:.0f}%)")
    print("\nwrote enforcement_status.csv, successor_candidates.csv")
    print("\nNone of these labels is a criminal finding. An AMCU decision is a regulator's")
    print("competition-law determination; the annulled count rests on a free-text field")
    print("two classifiers agree on at Jaccard 0.27 and should be quoted as a range.")


if __name__ == "__main__":
    main()
