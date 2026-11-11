# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Data for the pair view: one row per recurring co-bidding pair that shares an owner.

Lines were the wrong encoding for this. A pair is a relationship between exactly two
firms, and 188 of them drawn as curves in a gutter is unreadable. A pair is a row.

Each row carries what you need to judge whether the two were really competing: both firms'
size and enforcement history, how often each wins across all its bidding, how many lots
they met on, whether their names give any hint they are connected, and the owner that
links them. The win split is the thing to look at. Two firms of similar size where one
wins a quarter of what it enters and the other wins nothing is the shape of a stalking
horse, whatever the ownership record says.

If cover_bidding_pairs.csv exists, the per-lot win split for the pair's own shared lots is
merged in and supersedes the firm-level rates, because that is the real measurement:
who won THESE lots, not who wins in general.

Read-only, local. Writes pairs_data.json.
"""
# WHAT THIS IS FOR
#
# Builds the JSON that cobidding_pairs.html renders. That page exists because the
# first ownership visual tried to show companies, owners AND who bid against whom all
# at once, and the red and yellow lines were unreadable on top of each other. Mark
# called it and we split it in two: this one answers "who bid against whom", the
# network page answers "who owns what".
#
# One row per pair of firms, each carrying the win split as a bar, the size tier of
# both firms, how many AMCU decisions each has, and whether they share an owner.
#
# It writes JSON rather than CSV because the page is self-contained: the data gets
# injected straight into the HTML template by build_visuals.py, so the deliverable is
# a single file somebody can email without anything breaking.

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

HERE = AMCU
EDR = EDR
OUT = HERE / "pairs_data.json"
LEGAL = re.compile(
    r"^(ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ|ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|"
    r"ПУБЛІЧНЕ АКЦІОНЕРНЕ ТОВАРИСТВО|ПРИВАТНЕ ПІДПРИЄМСТВО|ДЕРЖАВНЕ ПІДПРИЄМСТВО|"
    r"ДОЧІРНЄ ПІДПРИЄМСТВО|КОМУНАЛЬНЕ ПІДПРИЄМСТВО|МАЛЕ ПРИВАТНЕ ПІДПРИЄМСТВО|"
    r"ПРИВАТНЕ МАЛЕ ПІДПРИЄМСТВО|НАУКОВО-ВИРОБНИЧЕ ПІДПРИЄМСТВО|КОЛЕКТИВНЕ ПІДПРИЄМСТВО|"
    r"ВИРОБНИЧО-КОМЕРЦІЙНА ФІРМА|ПРИВАТНА ФІРМА)\s+")


def short(name: str, n: int = 44) -> str:
    s = unicodedata.normalize("NFKC", str(name)).strip().strip('"')
    s = LEGAL.sub("", s.upper()).strip().strip('"')
    return (s[:n - 3] + "...") if len(s) > n else s


def tier(wv: float, nb: int) -> tuple[str, int]:
    if wv >= 14_500_000 or nb >= 61:
        return "large", 4
    if wv >= 4_000_000 or nb >= 24:
        return "medium", 3
    if wv >= 97_000 or nb >= 5:
        return "small", 2
    return "micro", 1


def main() -> None:
    d = pd.read_csv(HERE / "cobid_pairs_cap10_DETAIL.csv", dtype=str)
    d["n_shared_lots"] = pd.to_numeric(d["n_shared_lots"])
    d["name_overlap"] = pd.to_numeric(d["name_overlap"])
    print(f"pairs: {len(d):,}")

    econ = pd.read_csv(HERE / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    econ["edrpou"] = econ["edrpou"].str.strip()
    econ = econ[econ["edrpou"].notna() & (econ["edrpou"] != "")].drop_duplicates("edrpou")
    ec = econ.set_index("edrpou")[["n_bids", "n_wins", "win_rate", "won_value",
                                   "mean_bidders", "n_buyers"]].to_dict("index")

    fo = {}
    fp = EDR / "foreign_owned_firms.csv"
    if fp.exists():
        f = pd.read_csv(fp, dtype=str)
        fo = {r["edrpou"].strip(): r["jurisdictions"] for _, r in f.iterrows()}
        print(f"foreign-owned firms on file: {len(fo):,}")

    a = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    a["code"] = a["code"].str.strip()
    a["dt"] = pd.to_datetime(a["decision_date"], errors="coerce",
                             format="mixed", dayfirst=True)

    def outcome(g):
        s = set(g.fillna("none"))
        for k, lab in (("annulled", "annulled on appeal"), ("upheld", "upheld on appeal"),
                       ("remanded", "remanded")):
            if k in s:
                return lab
        return "appealed, unclear" if s - {"none"} else "not appealed"

    ai = a.groupby("code").agg(n=("decision_number", "nunique"), first=("dt", "min"),
                               outcome=("court_status", outcome)).to_dict("index")

    # Per-lot win split for the pair's own shared lots, if the warehouse job has landed.
    cov = {}
    cp = HERE / "cover_bidding_pairs.csv"
    if cp.exists():
        c = pd.read_csv(cp, dtype={"firm_a": str, "firm_b": str})
        for _, r in c.iterrows():
            cov[(str(r["firm_a"]).strip(), str(r["firm_b"]).strip())] = {
                "wins_a": int(r["wins_a"]), "wins_b": int(r["wins_b"]),
                "wins_other": int(r["wins_other"]),
                "n_just_two": int(r["n_lots_just_two"]),
                "mean_bidders": None if pd.isna(r["mean_bidders"]) else round(float(r["mean_bidders"]), 2),
                "amount_ratio": None if pd.isna(r["med_amount_ratio"]) else round(float(r["med_amount_ratio"]), 3),
            }
        print(f"merged per-lot outcomes for {len(cov):,} pairs from cover_bidding_pairs.csv")
    else:
        print("cover_bidding_pairs.csv not present yet; using firm-level win rates only")

    def side(code, name, sanct_flag):
        e = ec.get(code) or {}
        wv = float(e.get("won_value") or 0) if e.get("won_value") == e.get("won_value") else 0.0
        nb = int(e.get("n_bids") or 0) if e.get("n_bids") == e.get("n_bids") else 0
        t, tn = tier(wv, nb)
        info = ai.get(code)
        wr = e.get("win_rate")
        return {
            "id": code, "label": short(name), "full": str(name),
            "size": t, "size_n": tn, "n_bids": nb, "won_value": round(wv),
            "win_rate": round(float(wr), 3) if wr == wr and wr is not None else None,
            "n_buyers": int(e.get("n_buyers") or 0) if e.get("n_buyers") == e.get("n_buyers") else 0,
            "foreign": code in fo, "foreign_jurisdiction": fo.get(code, ""),
            "sanctioned": bool(info), "n_decisions": int(info["n"]) if info else 0,
            "outcome": info["outcome"] if info else None,
            "first_dec": info["first"].date().isoformat()
                         if info and pd.notna(info["first"]) else None,
        }

    rows = []
    for _, r in d.iterrows():
        A = side(r["edrpou_a"], r["name_a"], r["a_sanctioned"] == "True")
        B = side(r["edrpou_b"], r["name_b"], r["b_sanctioned"] == "True")
        c = cov.get((r["edrpou_a"], r["edrpou_b"])) or cov.get((r["edrpou_b"], r["edrpou_a"]))
        wa, wb = A["win_rate"], B["win_rate"]
        one_sided = (wa is not None and wb is not None and A["n_bids"] >= 5
                     and B["n_bids"] >= 5 and max(wa, wb) >= 0.25 and min(wa, wb) < 0.05)
        rows.append({
            "a": A, "b": B,
            "lots": int(r["n_shared_lots"]),
            "first": r["first_together"],
            "owners": r["shared_people"] if isinstance(r.get("shared_people"), str)
                      else r["shared_owners"],
            "link_type": r.get("link_type", "shared person"),
            "rarest": int(r["rarest_name_firms"]),
            "name_overlap": float(r["name_overlap"]),
            "related_name": float(r["name_overlap"]) > 0,
            "public_private": r["public_private"] == "True",
            "both_sanctioned": A["sanctioned"] and B["sanctioned"],
            "either_sanctioned": A["sanctioned"] or B["sanctioned"],
            "size_gap": abs(A["size_n"] - B["size_n"]),
            "any_foreign": A["foreign"] or B["foreign"],
            "one_sided": bool(one_sided),
            "cover": c,
        })

    rows.sort(key=lambda x: (-x["both_sanctioned"], -x["one_sided"], -x["lots"]))
    OUT.write_text(json.dumps({"pairs": rows, "has_cover": bool(cov)}, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\n  both sanctioned      : {sum(r['both_sanctioned'] for r in rows)}")
    print(f"  one-sided win split  : {sum(r['one_sided'] for r in rows)}")
    print(f"  public/private       : {sum(r['public_private'] for r in rows)}")
    print(f"  unrelated names      : {sum(not r['related_name'] for r in rows)}")
    print(f"  size gap of 2+ tiers : {sum(r['size_gap'] >= 2 for r in rows)}")
    print(f"  foreign owner present: {sum(r['any_foreign'] for r in rows)}")
    print(f"\nwrote {OUT.name} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
