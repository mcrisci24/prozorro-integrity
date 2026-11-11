# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""SILVER -> GOLD: which firms appear in procurement-related criminal convictions?

Ukraine does not prosecute bid rigging as a crime (C11), but the people behind it can be
convicted of related crimes: embezzlement, fraud, abuse of office, bribery. This turns
the parsed verdicts into a company-level flag and joins it to the co-bidding pairs and
the AMCU register.

THE LINK IS ALWAYS A COMPANY, NEVER A PERSON. Individuals are redacted in the published
verdicts and stay that way. A verdict reaches a firm in one of two ways:

  code     the verdict quotes the firm's 8-digit EDRPOU                (precise)
  name     the verdict names a legal entity whose quoted name matches exactly one
           company in the register                                    (looser)

and then, optionally, one ownership hop further:

  linked   a bidding firm shares a rare registered owner (the same 10-firm name cap
           as the 188 pairs) with a firm named in a conviction. Counts only: no owner
           name is written to any output.

ROLE. A company named in a procurement verdict can be the buyer (a hospital whose
director embezzled) or a supplier (a contractor who overcharged). Only suppliers are
bidders in our data. A firm is treated as supplier-side if it bid in Prozorro in our
window, or the verdict text places it next to "participant / winner / supplier /
contractor". Buyer-side firms are reported separately, not mixed in.

OUTPUT
  gold/criminal_firms.csv       one row per firm named in a procurement verdict
  gold/criminal_pair_flags.csv  the 150,994 co-bidding pairs with criminal flags
  gold/criminal_firm_flags.txt  the summary printed below

    py -3.12 analysis/pipeline/gold/criminal_firm_flags.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD, SILVER, require  # noqa: E402

import re

import pandas as pd
from scipy.stats import fisher_exact

CAP = 10
RE_QUOTED = re.compile(r'[«"“]([^»"”]{2,80})[»"”]')


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", " ", str(s).upper())).strip()


def name_index() -> dict[str, str]:
    """Quoted company name -> EDRPOU, keeping only names that are unique nationally."""
    e = pd.read_csv(require(SILVER / "edr_entities.csv"), dtype=str,
                    usecols=["edrpou", "name"])
    e["q"] = e["name"].fillna("").map(lambda s: (RE_QUOTED.search(s) or [None, ""])[1])
    e["q"] = e["q"].map(norm)
    e = e[e["q"].str.len() >= 4]
    counts = e.groupby("q")["edrpou"].nunique()
    unique = counts[counts == 1].index
    return dict(e[e["q"].isin(unique)][["q", "edrpou"]].values)


def main() -> None:
    out_lines: list[str] = []

    def say(s=""):
        print(s); out_lines.append(s)

    v = pd.read_csv(require(SILVER / "court_verdicts.csv"), dtype=str)
    ent = pd.read_csv(require(SILVER / "court_verdict_entities.csv"), dtype=str)
    v["procurement"] = v["procurement"] == "True"

    say("=" * 76)
    say("1. THE VERDICTS")
    say("=" * 76)
    say(f"criminal verdicts read          : {len(v):,}")
    say(f"  about public procurement      : {int(v['procurement'].sum()):,}")
    pv = v[v["procurement"]]
    for k, n in pv["outcome"].value_counts().items():
        say(f"     {k:<26}{n:>7,}")
    conv = pv[pv["outcome"] == "convicted"]
    say(f"  procurement-related convictions by offence:")
    for k, n in conv["category"].str.slice(0, 60).value_counts().head(8).items():
        say(f"     {n:>6,}  {k}")

    # ---------------------------------------------------------- verdict -> firm
    e = ent[ent["doc_id"].isin(conv["doc_id"])]
    by_code = e[e["kind"] == "edrpou"][["doc_id", "value", "role_hint"]].rename(
        columns={"value": "edrpou"})
    by_code["method"] = "code"

    idx = name_index()
    names = e[e["kind"] == "company"].copy()
    names["q"] = names["value"].map(lambda s: norm((RE_QUOTED.search(s) or [None, ""])[1]))
    names["edrpou"] = names["q"].map(idx)
    by_name = names.dropna(subset=["edrpou"])[["doc_id", "edrpou"]]
    by_name["role_hint"] = ""
    by_name["method"] = "name"

    links = pd.concat([by_code, by_name]).drop_duplicates(["doc_id", "edrpou"])
    tids = e[e["kind"] == "tender_id"]

    bidders = set(pd.read_csv(require(SILVER / "firm_entry_dates.csv"), dtype=str)["edrpou"])
    rings = pd.read_csv(require(GOLD / "cobid_rings.csv"), dtype={"firm_a": str, "firm_b": str})
    ring_firms = set(rings["firm_a"]) | set(rings["firm_b"])
    bidders |= ring_firms
    amcu = pd.read_csv(require(SILVER / "amcu_decisions_court.csv"), dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())

    meta = conv.set_index("doc_id")[["date", "category", "articles"]]
    firms = (links.join(meta, on="doc_id")
             .groupby("edrpou")
             .agg(n_convictions=("doc_id", "nunique"),
                  methods=("method", lambda s: "|".join(sorted(set(s)))),
                  supplier_hints=("role_hint", lambda s: int((s == "supplier").sum())),
                  buyer_hints=("role_hint", lambda s: int((s == "buyer").sum())),
                  first=("date", "min"), last=("date", "max"),
                  articles=("articles", lambda s: "|".join(sorted(
                      {a for x in s.dropna() for a in x.split("|") if a}))))
             .reset_index())
    firms["is_bidder"] = firms["edrpou"].isin(bidders)
    firms["in_cobid_pairs"] = firms["edrpou"].isin(ring_firms)
    firms["supplier_side"] = firms["is_bidder"] | (firms["supplier_hints"] > firms["buyer_hints"])
    firms["amcu_sanctioned"] = firms["edrpou"].isin(sanctioned)

    say("")
    say("=" * 76)
    say("2. FROM CONVICTIONS TO FIRMS")
    say("=" * 76)
    say(f"convictions naming a company by code : "
        f"{conv['doc_id'].isin(by_code['doc_id']).sum():,}")
    say(f"convictions linked by unique name    : "
        f"{conv['doc_id'].isin(by_name['doc_id']).sum():,}")
    say(f"convictions quoting a Prozorro tender id : {tids['doc_id'].nunique():,} "
        f"({tids['value'].nunique():,} distinct tenders)")
    say(f"distinct firms named                 : {len(firms):,}")
    say(f"  supplier side                      : {int(firms['supplier_side'].sum()):,}")
    say(f"  of which bid in Prozorro, our window: {int(firms['is_bidder'].sum()):,}")
    say(f"  of which in the co-bidding pairs   : {int(firms['in_cobid_pairs'].sum()):,}")
    say(f"  buyer side only                    : {int((~firms['supplier_side']).sum()):,}")

    crim = set(firms.loc[firms["supplier_side"], "edrpou"])

    # ----------------------------------------------------- one ownership hop out
    own = pd.read_csv(require(SILVER / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].map(nat) <= CAP][["edrpou", "party_norm"]].drop_duplicates()
    crim_owners = set(own.loc[own["edrpou"].isin(crim), "party_norm"])
    linked = set(own.loc[own["party_norm"].isin(crim_owners), "edrpou"]) - crim

    # ----------------------------------------------------------- pair flags
    rings["a_crim"] = rings["firm_a"].isin(crim)
    rings["b_crim"] = rings["firm_b"].isin(crim)
    rings["any_crim"] = rings["a_crim"] | rings["b_crim"]
    rings["any_linked"] = rings["firm_a"].isin(linked | crim) | rings["firm_b"].isin(linked | crim)
    strict = pd.read_csv(require(GOLD / "cobid_pairs_cap10_DETAIL.csv"), dtype=str,
                         encoding="utf-8-sig")
    sp = set(zip(strict["edrpou_a"], strict["edrpou_b"]))
    rings["strict"] = [(a, b) in sp for a, b in zip(rings["firm_a"], rings["firm_b"])]
    rings["amcu_both"] = rings["firm_a"].isin(sanctioned) & rings["firm_b"].isin(sanctioned)
    rings["amcu_any"] = rings["firm_a"].isin(sanctioned) | rings["firm_b"].isin(sanctioned)

    say("")
    say("=" * 76)
    say("3. DO CONVICTED FIRMS SIT IN THE CO-BIDDING PAIRS?")
    say("=" * 76)
    say(f"firms one ownership hop from a convicted firm : {len(linked):,}")
    say(f"   {'':<36}{'pairs':>9}{'any conv.':>11}{'rate':>8}{'+1 hop':>9}{'rate':>8}")
    for lab, g in [("all 150,994 co-bidding pairs", rings),
                   ("188 strict pairs (shared owner)", rings[rings["strict"]]),
                   ("pairs where AMCU ruled vs both", rings[rings["amcu_both"]])]:
        say(f"   {lab:<36}{len(g):>9,}{int(g['any_crim'].sum()):>11,}"
            f"{100 * g['any_crim'].mean():>7.2f}%{int(g['any_linked'].sum()):>9,}"
            f"{100 * g['any_linked'].mean():>7.2f}%")
    for lab, mask in [("strict pairs", rings["strict"]),
                      ("AMCU-both pairs", rings["amcu_both"])]:
        k = int(rings.loc[mask, "any_crim"].sum()); n = int(mask.sum())
        K = int(rings.loc[~mask, "any_crim"].sum()); N = int((~mask).sum())
        _, p = fisher_exact([[k, n - k], [K, N - K]])
        say(f"   Fisher, {lab} vs all other pairs: p = {p:.2g}")

    # The pair-level rate is dominated by a few big firms: one convicted firm with 1,900
    # partners flags 1,900 pairs. Counting firms instead of pairs removes that.
    deg = pd.concat([rings["firm_a"], rings["firm_b"]]).value_counts()
    top20 = set(deg[deg.index.isin(crim)].index[:20])
    flagged = rings[rings["any_crim"]]
    share = (flagged["firm_a"].isin(top20) | flagged["firm_b"].isin(top20)).mean()
    say(f"   the 20 best-connected convicted firms account for {100 * share:.0f}% "
        f"of flagged pairs,")
    say("   so compare firms, not pairs:")
    code_only = set(firms.loc[firms["supplier_side"]
                              & firms["methods"].str.contains("code"), "edrpou"])
    say(f"   {'':<36}{'firms':>9}{'convicted':>11}{'rate':>8}{'by code':>9}{'rate':>8}")
    for lab, g in [("firms in any co-bidding pair", rings),
                   ("firms in the 188 strict pairs", rings[rings["strict"]]),
                   ("firms in AMCU-both pairs", rings[rings["amcu_both"]])]:
        fs = set(g["firm_a"]) | set(g["firm_b"])
        say(f"   {lab:<36}{len(fs):>9,}{len(fs & crim):>11,}"
            f"{100 * len(fs & crim) / len(fs):>7.2f}%{len(fs & code_only):>9,}"
            f"{100 * len(fs & code_only) / len(fs):>7.2f}%")

    say("")
    say("=" * 76)
    say("4. DOES CRIMINAL CONVICTION OVERLAP WITH AMCU ENFORCEMENT?")
    say("=" * 76)
    sup = firms[firms["supplier_side"]]
    base = len(sanctioned & bidders) / max(len(bidders), 1)
    say(f"supplier-side convicted firms that AMCU has also ruled against: "
        f"{int(sup['amcu_sanctioned'].sum())} of {len(sup)} "
        f"({100 * sup['amcu_sanctioned'].mean():.1f}%)")
    say(f"base rate among all bidders: {100 * base:.1f}%")

    say("")
    say("Reading this: a firm named in a procurement-related criminal conviction is a")
    say("different and stronger signal than an AMCU ruling, because a court found a")
    say("crime. It is still a firm-level link. The convicted person is redacted, so")
    say("'named in a conviction' can mean the firm was the vehicle, the victim's")
    say("counterparty, or simply mentioned.")

    firms.to_csv(GOLD / "criminal_firms.csv", index=False)
    rings[["firm_a", "firm_b", "a_crim", "b_crim", "any_crim", "any_linked",
           "strict", "amcu_both"]].to_csv(GOLD / "criminal_pair_flags.csv", index=False)
    (GOLD / "criminal_firm_flags.txt").write_text("\n".join(out_lines), encoding="utf-8")
    print(f"\nwrote {GOLD / 'criminal_firms.csv'}")
    print(f"wrote {GOLD / 'criminal_pair_flags.csv'}")


if __name__ == "__main__":
    main()
