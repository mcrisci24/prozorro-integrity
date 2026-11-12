# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Are the shared owners one person, or two people who happen to share a name?

This is the question that decides whether the 188 pairs are a finding or an artefact,
and it has already cost this project one withdrawn claim: a 3.06x ownership enrichment
that turned out to be common names rather than common control.

The root cause is a data limitation worth stating plainly. Ukraine's open EDR extract
publishes the owner's NAME and nothing else. There is no RNOKPP, no date of birth, no
address on the ownership row. Identity has to be inferred from a string, and no amount
of care makes that inference certain for any individual link.

What makes it tractable is that the register stores full three-part names: surname,
given name, patronymic, as in КОВАЛЬЧУК РУСЛАНА МИКОЛАЇВНА. A shared surname means
little, because Ukrainian surnames concentrate heavily in a few occupational and
patronymic forms (Melnyk, Shevchenko, Kovalenko). A shared triple is a much stronger
claim, and how much stronger is measurable.

METHOD. No independence model. An earlier version of this script estimated collision
risk from the product of component frequencies, calibrated against observed name
sharing. That calibration was circular: observed sharing is inflated both by people who
genuinely own several firms, which is the thing being measured, and by the register
storing 1.56 rows per person-firm for founder, signer and beneficiary roles. The
estimate is replaced here with a directly observable quantity.

  POOL   = how many distinct patronymic variants the register holds for this name's
           surname and given name. Bounded by the number of patronymics in use, so it
           tops out near 100.
  BEARERS = how many distinct firms carry this exact full name.
  SG_FIRMS = how many distinct firms carry this surname and given name in any variant.

POOL and SG_FIRMS are rarity proxies, not headcounts, and the distinction matters. A
pool of 1 does NOT prove the two firms list the same human: two unrelated people with
an identical surname, given name and patronymic would still appear as one name string.
What a low pool does say is that the surname and given name combination is itself rare,
so the chance that two unrelated owners collide on the whole triple is small. For
КІЦУЛ ЮРІЙ the combination is rare and the link is strong; for САВЧУК ОЛЕКСАНДР it is
common and the link is weak. Nothing is modelled; it is counted.

The test that matters is section 3. If the AMCU enrichment holds as the common-name
links are stripped out, common names are not what is producing it.

    py -3.12 analysis/run.py name_collision_audit

Read-only, local, no warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, EDR, require  # noqa: E402

import argparse
import re

import pandas as pd
from scipy.stats import fisher_exact

RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(
    r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|ГРУПА|КОНЦЕРН|"
    r"АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING|INVESTMENTS?|ФОНД|БАНК|РАДА|"
    r"УПРАВЛІННЯ|ДЕПАРТАМЕНТ|МІНІСТЕРСТВО)\b")
# A patronymic ends in one of these. Its presence marks a token as a real three-part
# personal name rather than a truncated string or a corporate one.
RE_PATRONYMIC = re.compile(r"(ОВИЧ|ЕВИЧ|ЄВИЧ|ЙОВИЧ|ІВНА|ЇВНА|ОВНА|ЕВНА|ІЧ)$")

# AMCU base rate: both firms of a randomly chosen recurring co-bidding pair carry a
# decision. From C5, over all 150,994 recurring pairs.
BASE = 0.0121
N_PAIRS = 150_994


def main() -> None:
    # Everything below exists to answer one objection, and it is the right
    # objection: Ukrainian surnames are heavily concentrated in a few occupational
    # and patronymic forms, so are these "shared owners" just coincidences?
    #
    # The answer is counted, not modelled. An earlier version of this script
    # estimated collision risk from a product of component frequencies calibrated
    # against observed name sharing, and that was circular: observed sharing is
    # inflated by the real multi-firm owners we are trying to measure. It returned
    # a nonsense 132x factor and was thrown away.
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rare-cut", type=int, default=10,
                    help="surname+given pool size at or below which a name is 'rare'")
    args = ap.parse_args()

    out = []

    def say(s=""):
        print(s)
        out.append(s)

    # --------------------------------------------------------------- the register
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2].copy()
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    own["is_corp"] = own["person"].map(lambda s: bool(RE_CORP.search(s)))

    # One row per person per firm. The raw file carries 1.56 rows per person-firm
    # because founder, signer and beneficiary are separate rows for the same human.
    ppl = own[~own["is_corp"]].drop_duplicates(["person", "edrpou"]).copy()
    tok = ppl["person"].str.split()
    ppl["ntok"] = tok.map(len)
    ppl["surname"] = tok.map(lambda t: t[0] if t else "")
    ppl["given"] = tok.map(lambda t: t[1] if len(t) > 1 else "")
    ppl["patro"] = tok.map(lambda t: t[2] if len(t) > 2 else "")
    ppl["triple"] = ppl["patro"].map(lambda s: bool(RE_PATRONYMIC.search(s)))

    say("=" * 78)
    say("1. HOW MUCH IDENTITY IS IN A UKRAINIAN NAME?")
    say("=" * 78)
    say(f"owner rows, natural persons, one per person per firm : {len(ppl):>10,}")
    say(f"distinct name strings                                : "
        f"{ppl['person'].nunique():>10,}")
    say(f"distinct firms                                       : "
        f"{ppl['edrpou'].nunique():>10,}")
    say("")
    say("tokens in the name:")
    for n, c in ppl["ntok"].value_counts().sort_index().items():
        if n <= 4:
            say(f"   {n} token(s) : {c:>9,}  ({100 * c / len(ppl):5.1f}%)")
    nt = int(ppl["triple"].sum())
    say(f"\nthird token is a real patronymic : {nt:,} ({100 * nt / len(ppl):.1f}%)")

    tri = ppl[ppl["triple"]].copy()
    tri["sg"] = tri["surname"] + " " + tri["given"]
    # pool size: distinct full names sharing this surname+given
    sg_pool = tri.groupby("sg")["person"].nunique()     # patronymic variants
    sg_firms = tri.groupby("sg")["edrpou"].nunique()    # firms with this surname+given
    name_firms = tri.groupby("person")["edrpou"].nunique()
    sn_pool = tri.groupby("surname")["person"].nunique()
    tri["pool"] = tri["sg"].map(sg_pool)

    say("")
    say("the ten commonest surnames, and how much the rest of the name narrows them:")
    say(f"   {'surname':<18}{'people-firm rows':>18}{'distinct full names':>22}")
    for s, c in tri["surname"].value_counts().head(10).items():
        say(f"   {s:<18}{c:>18,}{sn_pool[s]:>22,}")
    say("")
    say("   A surname is worth little on its own: the ten above cover hundreds of")
    say("   thousands of rows. The question for any one link is how many distinct")
    say("   people share the WHOLE name, and that is what section 2 counts.")

    say("")
    say("distribution of the surname+given pool across the whole register")
    say("(how many distinct full names share a given name's first two tokens):")
    for lo, hi, lab in [(1, 2, "1          only one patronymic variant exists"),
                        (2, 6, "2 to 5     rare combination"),
                        (6, 21, "6 to 20    patronymic does real work"),
                        (21, 101, "21 to 100  common combination"),
                        (101, 10 ** 9, "over 100   very common")]:
        c = int(((tri["pool"] >= lo) & (tri["pool"] < hi)).sum())
        say(f"   {lab:<42}{c:>10,} rows  ({100 * c / len(tri):5.1f}%)")

    # ----------------------------------------------------- the 188 pairs, name by name
    say("")
    say("=" * 78)
    say("2. THE 188 PAIRS: HOW RARE IS EACH SHARED NAME?")
    say("=" * 78)
    d = pd.read_csv(AMCU / "cobid_pairs_cap10_DETAIL.csv", dtype=str,
                    encoding="utf-8-sig")

    rows = []
    for _, r in d.iterrows():
        nm = str(r.get("shared_people") or "").split("|")[0].strip()
        t = nm.split()
        is_tri = len(t) >= 3 and bool(RE_PATRONYMIC.search(t[2]))
        pool = int(sg_pool.get(f"{t[0]} {t[1]}", 0)) if is_tri else -1
        rows.append({
            "name": nm, "is_triple": is_tri, "pool": pool,
            "n_firms": float(r["rarest_name_firms"]),
            "sg_firms": int(sg_firms.get(f"{t[0]} {t[1]}", 0)) if is_tri else -1,
            "name_firms": int(name_firms.get(nm, 0)) if is_tri else -1,
            "link_type": r["link_type"],
            "name_overlap": float(r["name_overlap"]),
            "a_sanctioned": r["a_sanctioned"] == "True",
            "b_sanctioned": r["b_sanctioned"] == "True",
        })
    rr = pd.DataFrame(rows)
    ok = rr["is_triple"]

    say(f"pairs linked by a full three-part name : {int(ok.sum())} of {len(rr)}")
    say(f"pairs linked by something else         : {int((~ok).sum())} "
        f"(corporate parent, or a name stored without a patronymic)")
    say("")
    say("surname+given pool for the shared name, i.e. how many distinct people in the")
    say("register the patronymic has to distinguish between:")
    strata = [(1, 2, "1          rarest: one variant only"),
              (2, 6, "2 to 5     rare, collision unlikely"),
              (6, 21, "6 to 20    moderate, worth a check"),
              (21, 101, "21 to 100  common, do not rely on the name alone"),
              (101, 10 ** 9, "over 100   very common")]
    for lo, hi, lab in strata:
        c = int(((rr["pool"] >= lo) & (rr["pool"] < hi)).sum())
        say(f"   {lab:<48}{c:>4} pairs  ({100 * c / len(rr):4.1f}%)")
    say("")
    say(f"   median pool across the 170 triples : {rr.loc[ok, 'pool'].median():.0f}")

    say("")
    say("the ten shakiest links. sg_firms is how many firms in the whole register")
    say("carry this surname and given name in any patronymic variant:")
    say(f"   {'pool':>5}{'sg_firms':>10}{'firms':>7}  name")
    for _, r in rr[ok].drop_duplicates("name").nlargest(10, "sg_firms").iterrows():
        say(f"   {r['pool']:>5.0f}{r['sg_firms']:>10,}{r['n_firms']:>7.0f}  {r['name']}")
    say("")
    say("the ten strongest links:")
    say(f"   {'pool':>5}{'sg_firms':>10}{'firms':>7}  name")
    for _, r in rr[ok].drop_duplicates("name").nsmallest(10, "sg_firms").iterrows():
        say(f"   {r['pool']:>5.0f}{r['sg_firms']:>10,}{r['n_firms']:>7.0f}  {r['name']}")

    # ------------------------------------- does the finding survive the risky links?
    say("")
    say("=" * 78)
    say("3. DOES THE AMCU ENRICHMENT SURVIVE STRIPPING THE COMMON NAMES?")
    say("=" * 78)
    say(f"Base rate: both firms of a recurring co-bidding pair carry an AMCU decision")
    say(f"in {100 * BASE:.2f}% of all {N_PAIRS:,} pairs.")
    say("")
    say(f"   {'subset':<46}{'pairs':>6}{'both':>6}{'rate':>8}{'lift':>7}{'p':>11}")
    subsets = [
        ("all 188 pairs", rr),
        ("full three-part names only", rr[ok]),
        ("pool <= 100", rr[ok & (rr["pool"] <= 100)]),
        ("pool <= 20", rr[ok & (rr["pool"] <= 20)]),
        (f"pool <= {args.rare_cut}", rr[ok & (rr["pool"] <= args.rare_cut)]),
        ("pool <= 5", rr[ok & (rr["pool"] <= 5)]),
        ("pool == 1  (one patronymic variant only)", rr[ok & (rr["pool"] <= 1)]),
        ("surname+given on <= 50 firms nationally",
         rr[ok & (rr["sg_firms"] <= 50)]),
        ("surname+given on <= 10 firms nationally",
         rr[ok & (rr["sg_firms"] <= 10)]),
    ]
    keep = []
    for lab, sub in subsets:
        n = len(sub)
        if n == 0:
            say(f"   {lab:<46}{0:>6}{'':>6}{'':>8}{'':>7}{'':>11}")
            continue
        both = int((sub["a_sanctioned"] & sub["b_sanctioned"]).sum())
        rate = both / n
        _, p = fisher_exact([[both, n - both],
                             [round(BASE * N_PAIRS), round((1 - BASE) * N_PAIRS)]])
        say(f"   {lab:<46}{n:>6}{both:>6}{100 * rate:>7.2f}%"
            f"{rate / BASE:>6.1f}x{p:>11.1e}")
        keep.append((lab, n, both, rate / BASE, p))

    say("")
    say("Reading this table. If common names were manufacturing the result, the lift")
    say("would fall as the pool shrinks, because the surviving links are the ones a")
    say("name collision cannot explain. Watch the lift column from top to bottom.")

    rr.to_csv(EDR / "name_collision_audit.csv", index=False, encoding="utf-8-sig")
    (EDR / "name_collision_audit.txt").write_text("\n".join(out), encoding="utf-8")
    print(f"\nwrote {EDR / 'name_collision_audit.csv'}")
    print(f"wrote {EDR / 'name_collision_audit.txt'}")


if __name__ == "__main__":
    main()
