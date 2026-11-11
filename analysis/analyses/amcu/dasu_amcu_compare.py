# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Join the registers: when a buyer is found at fault, was a known colluder bidding?

`dasu_amcu_bridge.py` returned the bidder list and winner for all 3,032,849 tenders with
at least one bid. This joins that to the DASU monitorings and the AMCU register and asks
the question neither register answers alone.

The comparison is monitored against unmonitored tenders, on two measures: whether any
bidder has an AMCU bid-rigging finding, and whether the winner does. Then the monitored
side is split three ways by what kind of violation the auditor found.

**The split is the point.** If sanctioned firms concentrate in tenders where the
violation was a GATEKEEPING failure, a failure to reject or a groundless rejection, and
not in tenders where it was a late publication, that is evidence the procedural breach
and the collusion are related. If the rate is flat across all three classes, they
co-occur and nothing more.

**The main threat to this design**, which belongs in any write-up of it: both registers
select on attention. DASU monitors a chosen slice and AMCU opens cases on complaint, and
a single complaint can trigger both. If the two selections are correlated, the join will
show an association that is an artefact of who complained rather than of what happened.
The class split is the partial defence, since an attention artefact should inflate all
three classes roughly equally.

Read-only, local. Needs tender_bidders.csv from the bridge query (281 MB).
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, require  # noqa: E402

import numpy as np
import pandas as pd
from scipy import stats

CHUNK = 400_000

# From C7 section 2: what kind of failure each official code describes.
CLASS = {
    "corruptionDescription": "paperwork", "documentsForm": "paperwork",
    "corruptionPublicDisclosure": "paperwork",
    "deadlineForThePublicationDocumentation": "paperwork",
    "corruptionUntimely": "paperwork", "corruptionFailureDocuments": "paperwork",
    "inaccuratePersonalData": "paperwork",
    "corruptionBiddingDocuments": "gatekeeping", "corruptionAwarded": "gatekeeping",
    "rejectionOfBidsNotByLaw": "gatekeeping", "corruptionConsideration": "gatekeeping",
    "corruptionBidSecurity": "gatekeeping", "corruptionContracting": "gatekeeping",
    "corruptionChanges": "gatekeeping", "notComplyDecisionACU": "gatekeeping",
    "corruptionCancelled": "access", "corruptionProcurementMethodType": "access",
    "useProceduresNotByLaw": "access", "contractsWithoutProcurement": "access",
    "servicesWithoutProcurementProcedure": "access",
}
ORDER = ["gatekeeping", "access", "paperwork", "other or none"]


def main() -> None:
    a = pd.read_csv(AMCU / "amcu_decisions_court.csv", dtype=str)
    sanctioned = set(a["code"].dropna().str.strip())
    print(f"AMCU sanctioned firms: {len(sanctioned):,}")

    # DASU side: which tenders were monitored, and what class of violation was found.
    mons = []
    for f in ("train_redacted.csv", "target_redacted.csv"):
        p = DASU / f
        if not p.exists():
            continue
        d = pd.read_csv(p, dtype=str, usecols=lambda c: c in
                        ("tender_id", "code_list", "conclusion_date"))
        mons.append(d)
    m = pd.concat(mons, ignore_index=True)
    m = m[m["tender_id"].notna()].copy()

    def cls(s):
        codes = [c for c in str(s or "").split("|") if c]
        kinds = {CLASS.get(c) for c in codes} - {None}
        for k in ("gatekeeping", "access", "paperwork"):
            if k in kinds:
                return k
        return "other or none"

    m["klass"] = m["code_list"].map(cls)
    mon = m.groupby("tender_id")["klass"].agg(
        lambda s: next((k for k in ORDER[:3] if k in set(s)), "other or none"))
    print(f"DASU monitored tenders: {len(mon):,}")
    print(f"  by violation class: {dict(mon.value_counts())}")

    # Prozorro side, streamed: 281 MB with a comma-joined bidder list per tender.
    rows = []
    monset = set(mon.index)
    for ch in pd.read_csv(require(AMCU / "tender_bidders.csv"), dtype=str, chunksize=CHUNK):
        ids = ch["bidder_ids"].fillna("")
        any_s = ids.map(lambda s: any(b in sanctioned for b in s.split(",") if b))
        win_s = ch["winner"].fillna("").map(lambda w: w.strip() in sanctioned)
        rows.append(pd.DataFrame({
            "tid": ch["tid"], "monitored": ch["tid"].isin(monset),
            "n_bidders": pd.to_numeric(ch["n_bidders"], errors="coerce"),
            "any_sanctioned": any_s, "winner_sanctioned": win_s,
            "has_winner": ch["winner"].notna()}))
    t = pd.concat(rows, ignore_index=True)
    print(f"tenders with at least one bid: {len(t):,}")
    t["klass"] = t["tid"].map(mon).fillna("not monitored")

    print(f"\n{'=' * 78}\nMONITORED AGAINST UNMONITORED\n{'=' * 78}")
    g = t.groupby("monitored").agg(
        tenders=("tid", "size"), any_s=("any_sanctioned", "mean"),
        win_s=("winner_sanctioned", "mean"), bidders=("n_bidders", "mean"))
    print(f"  {'':<14}{'tenders':>12}{'a bidder is':>14}{'the winner is':>16}"
          f"{'mean bidders':>14}")
    for k, r in g.iterrows():
        print(f"  {'monitored' if k else 'not monitored':<14}{r['tenders']:>12,.0f}"
              f"{r['any_s']:>13.2%}{r['win_s']:>16.2%}{r['bidders']:>14.2f}")
    mo, un = t[t["monitored"]], t[~t["monitored"]]
    for lab, col in (("a sanctioned bidder present", "any_sanctioned"),
                     ("a sanctioned firm won", "winner_sanctioned")):
        o, p = stats.fisher_exact([[int(mo[col].sum()), len(mo) - int(mo[col].sum())],
                                   [int(un[col].sum()), len(un) - int(un[col].sum())]])
        print(f"  {lab:<30} ratio {mo[col].mean() / un[col].mean():.2f}x  "
              f"OR {o:.2f}  p = {p:.3g}")

    print(f"\n{'=' * 78}\nMONITORED, SPLIT BY WHAT THE AUDITOR FOUND\n{'=' * 78}")
    print(f"  {'violation class':<18}{'tenders':>10}{'a bidder is':>14}"
          f"{'the winner is':>16}{'vs unmonitored':>17}")
    base_any, base_win = un["any_sanctioned"].mean(), un["winner_sanctioned"].mean()
    out = []
    for k in ORDER:
        s = t[t["klass"] == k]
        if not len(s):
            continue
        print(f"  {k:<18}{len(s):>10,}{s['any_sanctioned'].mean():>13.2%}"
              f"{s['winner_sanctioned'].mean():>16.2%}"
              f"{s['any_sanctioned'].mean() / base_any:>16.2f}x")
        out.append({"klass": k, "tenders": len(s),
                    "any_sanctioned": s["any_sanctioned"].mean(),
                    "winner_sanctioned": s["winner_sanctioned"].mean(),
                    "ratio_vs_unmonitored": s["any_sanctioned"].mean() / base_any})
    print(f"  {'not monitored':<18}{len(un):>10,}{base_any:>13.2%}{base_win:>16.2%}"
          f"{1.0:>16.2f}x")

    pd.DataFrame(out).to_csv(AMCU / "dasu_amcu_join.csv", index=False)
    gk = t[t["klass"] == "gatekeeping"]
    pw = t[t["klass"] == "paperwork"]
    if len(gk) and len(pw):
        o, p = stats.fisher_exact(
            [[int(gk["any_sanctioned"].sum()), len(gk) - int(gk["any_sanctioned"].sum())],
             [int(pw["any_sanctioned"].sum()), len(pw) - int(pw["any_sanctioned"].sum())]])
        print(f"\n  gatekeeping against paperwork, a sanctioned bidder present:")
        print(f"    {gk['any_sanctioned'].mean():.2%} vs {pw['any_sanctioned'].mean():.2%}"
              f"   ratio {gk['any_sanctioned'].mean() / pw['any_sanctioned'].mean():.2f}x"
              f"   OR {o:.2f}   p = {p:.3g}")
        print("    This is the line that distinguishes a real relationship from two")
        print("    registers that merely pay attention to the same tenders.")
    print("\nwrote dasu_amcu_join.csv")


if __name__ == "__main__":
    main()
