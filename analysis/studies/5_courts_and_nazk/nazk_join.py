# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Join the NAZK corruption-offence register to company owners. Name-only, so controlled.

The question this answers is the one that has been open since the first meeting: do any
of our labels correspond to CRIMINAL corruption, or is everything we have an
administrative finding? DASU monitorings are auditors finding procedure breaches. AMCU
decisions are adjudicated concerted action between firms, which is competition law, not
criminal law. Neither is a conviction.

This register is different. 47,000-odd of its records are court decisions, carrying a
court case number, a sentencing date, a named court and the criminal code articles. It
also separates those from disciplinary sanctions in its own data, so the criminal and
administrative distinction is drawn by the source rather than inferred by us.

THE CATCH, AND IT IS A LARGE ONE. The register carries no EDRPOU, no RNOKPP, no tax
number and no employer. Every record is a natural person identified by a three-part
name and nothing else. So the only possible join is a name join, against an owner
register holding 1.9 million distinct names, in a country of 38 million people. At that
scale chance collisions are not a footnote, they are the default outcome, and a raw
match count would be almost entirely noise.

Everything here is therefore built around separating signal from collision:

  * exact three-part match only, never surname or surname plus given name
  * rarity stratification using the surname-plus-given pool from C9b
  * a PERMUTATION NULL. Patronymics are reshuffled within surname to build names that
    are equally common but belong to nobody, and the whole match is re-run. The matches
    that survive above that null are the only ones worth discussing.

RULE 8. These are overwhelmingly public officials convicted of bribery, not company
owners. No individual is named in any output of this script. Counts and rates only.

    py -3.12 analysis/run.py nazk_join
    py -3.12 analysis/run.py nazk_join --trials 20
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DATA, EDR, require  # noqa: E402

import argparse
import json
import re
import unicodedata
from collections import Counter

import numpy as np
import pandas as pd

NAZK = DATA / "nazk"
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?|ФОНД|БАНК|РАДА|"
    r"УПРАВЛІННЯ|ДЕПАРТАМЕНТ|МІНІСТЕРСТВО)\b")
RE_PATRONYMIC = re.compile(r"(ОВИЧ|ЕВИЧ|ЄВИЧ|ЙОВИЧ|ІВНА|ЇВНА|ОВНА|ЕВНА|ІЧ)$")


def norm(s: str) -> str:
    """Uppercase, NFKC, collapse whitespace, unify the apostrophe forms."""
    s = unicodedata.normalize("NFKC", str(s or "")).upper().strip()
    s = s.replace("ʼ", "'").replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", s)


def load_nazk() -> pd.DataFrame:
    """Union every snapshot on disk, deduplicated on the register's own id."""
    files = sorted(NAZK.glob("*.json"))
    files = [f for f in files if f.name != "SOURCE.json"]
    if not files:
        raise SystemExit("no NAZK snapshots in data/nazk; run fetch_nazk.py first")
    seen: dict[int, dict] = {}
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        rows = d if isinstance(d, list) else (d.get("data") or list(d.values())[0])
        new = sum(1 for r in rows if r.get("id") not in seen)
        for r in rows:
            if r.get("id") is not None:
                seen.setdefault(r["id"], r)
        print(f"  {f.name:<28}{len(rows):>8,} records, {new:>7,} new")
    rows = list(seen.values())
    print(f"  {'union, deduplicated on id':<28}{len(rows):>8,}")

    df = pd.DataFrame({
        "id": [r.get("id") for r in rows],
        "last": [norm(r.get("indLastNameOnOffenseMoment")) for r in rows],
        "first": [norm(r.get("indFirstNameOnOffenseMoment")) for r in rows],
        "patro": [norm(r.get("indPatronymicOnOffenseMoment")) for r in rows],
        "ptype": [(r.get("punishmentType") or {}).get("name") for r in rows],
        "offense": [r.get("offenseName") for r in rows],
        "case": [r.get("courtCaseNumber") for r in rows],
        "date": [r.get("sentenceDate") or r.get("decreeDate") for r in rows],
    })
    df["name"] = (df["last"] + " " + df["first"] + " " + df["patro"]).str.strip()
    df["triple"] = df["patro"].map(lambda s: bool(RE_PATRONYMIC.search(s))) & \
        (df["last"].str.len() > 1) & (df["first"].str.len() > 1)
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trials", type=int, default=10,
                    help="permutation trials for the chance-collision null")
    ap.add_argument("--seed", type=int, default=20261022)
    a = ap.parse_args()

    out: list[str] = []

    def say(s=""):
        print(s)
        out.append(s)

    say("=" * 78)
    say("1. THE REGISTER")
    say("=" * 78)
    nz = load_nazk()
    say("")
    for k, v in Counter(nz["ptype"]).most_common():
        say(f"   {str(k)[:46]:<48}{v:>8,}")
    say("")
    say(f"   three-part names usable for a join : {int(nz['triple'].sum()):,} "
        f"of {len(nz):,}")
    say("   no EDRPOU, no RNOKPP, no tax number, no employer field, and every")
    say("   record is a natural person. A name join is the only option available.")

    court = nz[nz["ptype"].eq("Судове рішення") & nz["triple"]]
    disc = nz[nz["ptype"].eq("Дисциплінарне стягнення") & nz["triple"]]
    say(f"\n   court decisions, joinable     : {len(court):,}")
    say(f"   disciplinary sanctions, joinable : {len(disc):,}")

    # --------------------------------------------------------------- owner register
    say("")
    say("=" * 78)
    say("2. THE OWNER REGISTER")
    say("=" * 78)
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", norm(s)).strip())
    own = own[~own["person"].map(lambda s: bool(RE_CORP.search(s)))]
    own = own.drop_duplicates(["person", "edrpou"])
    own["ntok"] = own["person"].str.split().map(len)
    own = own[own["ntok"] == 3].copy()
    # recompute after filtering: the pre-filter token series is misaligned with the
    # filtered frame and silently indexes the wrong rows
    tok = own["person"].str.split()
    own["sg"] = tok.map(lambda t: f"{t[0]} {t[1]}")
    own = own[tok.map(lambda t: bool(RE_PATRONYMIC.search(t[2])))]

    name_firms = own.groupby("person")["edrpou"].apply(set)
    sg_pool = own.groupby("sg")["person"].nunique()
    say(f"   distinct three-part owner names : {len(name_firms):,}")
    say(f"   firms they cover                : {own['edrpou'].nunique():,}")

    # ------------------------------------------------------------------- the match
    say("")
    say("=" * 78)
    say("3. THE MATCH, AGAINST A PERMUTATION NULL")
    say("=" * 78)
    owner_names = set(name_firms.index)

    def match(names: pd.Series) -> set[str]:
        return set(names) & owner_names

    rng = np.random.default_rng(a.seed)

    def null_once(df: pd.DataFrame) -> int:
        """Reshuffle patronymics within surname: equally common names, nobody real."""
        d = df.copy()
        d["patro"] = d.groupby("last")["patro"].transform(
            lambda s: rng.permutation(s.values))
        fake = (d["last"] + " " + d["first"] + " " + d["patro"]).str.strip()
        return len(set(fake) & owner_names)

    say(f"   {'cohort':<26}{'names':>8}{'matched':>9}{'null mean':>11}"
        f"{'excess':>9}{'lift':>7}")
    results = {}
    for lab, df in [("court decisions", court), ("disciplinary", disc)]:
        uniq = df.drop_duplicates("name")
        hits = match(uniq["name"])
        nulls = [null_once(uniq) for _ in range(a.trials)]
        mu = float(np.mean(nulls))
        excess = len(hits) - mu
        lift = len(hits) / mu if mu else float("nan")
        say(f"   {lab:<26}{len(uniq):>8,}{len(hits):>9,}{mu:>11.1f}"
            f"{excess:>9.0f}{lift:>6.2f}x")
        results[lab] = {"n_names": len(uniq), "matched": len(hits),
                        "null_mean": mu, "null_sd": float(np.std(nulls)),
                        "excess": excess, "lift": lift, "hits": hits}

    say("")
    say("   The null reshuffles patronymics within surname, so it generates names that")
    say("   are exactly as common as the real ones but belong to nobody in particular.")
    say("   A lift near 1.00x means the raw match count is entirely chance collision.")

    # ------------------------------------------------- the cohort most likely to own
    # The blanket test mixes two populations. Most of this register is public
    # officials: late declaration filings, and accepting a bribe. Officials are not
    # typically company owners, so a weak overall signal may just mean the populations
    # barely overlap in reality. There is one cohort where overlap SHOULD exist if it
    # exists anywhere: people convicted of OFFERING a bribe to an official, Art. 369,
    # who are by construction private parties rather than officials.
    say("")
    say("=" * 78)
    say("3b. THE COHORT THAT SHOULD OVERLAP IF ANYTHING DOES: BRIBE GIVERS")
    say("=" * 78)
    RE_GIVER = re.compile(r"(пропозиц|обіцянк)\w*\s+(чи|або)?\s*\w*\s*службов", re.I)
    giver = nz[nz["triple"] & nz["offense"].fillna("").str.contains(RE_GIVER)]
    taker = nz[nz["triple"] & nz["offense"].fillna("").str.contains(
        r"одержанн\w*\s+службов", flags=re.I, regex=True)]
    decl = nz[nz["triple"] & nz["offense"].fillna("").str.contains(
        r"(несвоєчасн|неподання|декларац)", flags=re.I, regex=True)]
    say(f"   {'cohort':<34}{'names':>8}{'matched':>9}{'null mean':>11}{'lift':>7}")
    for lab, df in [("bribe givers (offered to official)", giver),
                    ("bribe takers (officials)", taker),
                    ("declaration paperwork", decl)]:
        uniq = df.drop_duplicates("name")
        if len(uniq) < 50:
            continue
        h = len(match(uniq["name"]))
        nl = [null_once(uniq) for _ in range(a.trials)]
        mu = float(np.mean(nl))
        say(f"   {lab:<34}{len(uniq):>8,}{h:>9,}{mu:>11.1f}"
            f"{(h / mu if mu else float('nan')):>6.2f}x")
    say("")
    say("   If company owners were showing up anywhere in this register it would be")
    say("   the first row, because those are private parties by construction while")
    say("   the other two are officials. A flat lift there closes the question.")

    # ---------------------------------------------------- rarity-stratified version
    say("")
    say("=" * 78)
    say("4. THE SAME MATCH, RESTRICTED TO RARE NAMES")
    say("=" * 78)
    say("   Pool is how many distinct full names share the surname and given name.")
    say(f"   {'cohort':<20}{'pool cut':>10}{'names':>8}{'matched':>9}"
        f"{'null mean':>11}{'lift':>7}")
    for lab, df in [("court decisions", court), ("disciplinary", disc)]:
        uniq = df.drop_duplicates("name").copy()
        uniq["sg"] = uniq["last"] + " " + uniq["first"]
        uniq["pool"] = uniq["sg"].map(sg_pool).fillna(0)
        for cut in (20, 5, 1):
            sub = uniq[uniq["pool"].between(1, cut)]
            if len(sub) < 20:
                continue
            h = len(match(sub["name"]))
            nl = [null_once(sub) for _ in range(a.trials)]
            mu = float(np.mean(nl))
            say(f"   {lab:<20}{'<= ' + str(cut):>10}{len(sub):>8,}{h:>9,}"
                f"{mu:>11.1f}{(h / mu if mu else float('nan')):>6.2f}x")

    # ------------------------------------------------- do they reach the co-bidders?
    say("")
    say("=" * 78)
    say("5. DO ANY OF THEM OWN A FIRM IN THE CO-BIDDING WORK?")
    say("=" * 78)
    rings = pd.read_csv(AMCU / "cobid_rings.csv", dtype={"firm_a": str, "firm_b": str})
    ring_firms = set(rings["firm_a"]) | set(rings["firm_b"])
    strict = pd.read_csv(AMCU / "cobid_pairs_cap10_DETAIL.csv", dtype=str,
                         encoding="utf-8-sig")
    strict_firms = set(strict["edrpou_a"]) | set(strict["edrpou_b"])

    rows = []
    for lab in ("court decisions", "disciplinary"):
        hits = results[lab]["hits"]
        firms: set[str] = set()
        for n in hits:
            firms |= name_firms.get(n, set())
        rows.append({
            "cohort": lab, "names_matched": len(hits), "firms": len(firms),
            "in_recurring_pairs": len(firms & ring_firms),
            "in_188_strict": len(firms & strict_firms)})
        say(f"   {lab:<22}{len(hits):>7,} names -> {len(firms):>7,} firms, "
            f"{len(firms & ring_firms):>5,} in recurring pairs, "
            f"{len(firms & strict_firms):>3} in the 188")
    say("")
    say("   Every count above is an UPPER BOUND and most of it is collision. Section 3")
    say("   gives the fraction of raw matches the null already explains; apply it here")
    say("   before quoting any of these numbers.")

    NAZK.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(NAZK / "nazk_join_summary.csv", index=False)
    pd.DataFrame([{k: v for k, v in r.items() if k != "hits"}
                  for r in results.values()]).to_csv(
        NAZK / "nazk_match_null.csv", index=False)
    (NAZK / "nazk_join.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nwrote {NAZK / 'nazk_join.txt'}")


if __name__ == "__main__":
    main()
