# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Is the successor-company count actually high? The same owners, before and after.

`enforcement_status.py` finds 556 sanctioned firms whose owners registered 802 new
companies after the decision date. On its own that number means nothing. People register
companies all the time, and the owners of firms active enough to be caught bid-rigging are
exactly the kind of people who start more of them.

The control that settles it is the same person before and after their own decision. For
every owner of a sanctioned firm, count the companies they registered in the N years
BEFORE the decision and in the N years AFTER it. Holding the person fixed removes their
general appetite for starting companies, which a cross-sectional control cannot. If
reincorporation is a response to being sanctioned, the rate jumps after. If the ratio sits
near 1, the successor list is a prompt to look and nothing more.

Two tests are reported. The totals ratio is the headline. The paired sign test over
individual owners is the one that resists a handful of prolific founders dominating the
totals.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import re
from pathlib import Path

import pandas as pd
from scipy import stats

HERE = AMCU
EDR = EDR
CAP = 10
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")


def main() -> None:
    a = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    a["code"] = a["code"].str.strip()
    a["dt"] = pd.to_datetime(a["decision_date"], errors="coerce",
                             format="mixed", dayfirst=True)
    dec = a.groupby("code")["dt"].min().dropna().to_dict()

    ent = pd.read_csv(require(EDR / "edr_entities.csv"), dtype=str)
    ent["edrpou"] = ent["edrpou"].str.strip()
    ent["reg_dt"] = pd.to_datetime(ent["reg_date"], errors="coerce")
    ent.loc[(ent["reg_dt"] < "1991-01-01") | (ent["reg_dt"] > "2026-12-31"), "reg_dt"] = pd.NaT
    reg = ent.groupby("edrpou")["reg_dt"].min().to_dict()

    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    nat = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].map(nat) <= CAP].copy()
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    sanctioned = set(dec)
    people_of = own[own["edrpou"].isin(sanctioned)].groupby("edrpou")["person"].apply(set)
    firms_of = own.groupby("person")["edrpou"].apply(set)
    print(f"owners of sanctioned firms under a {CAP}-firm name cap: "
          f"{people_of.map(len).sum():,} owner-firm links over "
          f"{len(people_of):,} sanctioned firms")

    # The register snapshot has a fixed end. A firm sanctioned in 2025 has had only a year
    # of observable "after" while its "before" window is complete, so counting both as if
    # they were equal windows guarantees a fall. Restrict to decisions old enough for the
    # whole after-window to be observable. This is the same right-censoring trap that made
    # the naive registration-timing test look significant.
    SNAPSHOT = pd.Timestamp("2026-09-20")
    print(f"register snapshot: {SNAPSHOT.date()}")

    rows = []
    for win in (2, 3, 5):
        cutoff = SNAPSHOT - pd.DateOffset(years=win)
        before = after = 0
        pairs = []
        n_firms_used = 0
        for e, people in people_of.items():
            d = dec.get(e)
            if d is None or pd.isna(d) or d > cutoff:
                continue
            n_firms_used += 1
            for p in people:
                b = af = 0
                for other in firms_of.get(p, ()):
                    if other == e:
                        continue
                    rg = reg.get(other)
                    if rg is None or pd.isna(rg):
                        continue
                    yrs = (rg - d).days / 365.25
                    if -win <= yrs < 0:
                        b += 1
                    elif 0 < yrs <= win:
                        af += 1
                before += b
                after += af
                pairs.append((b, af))
        up = sum(1 for b, af in pairs if af > b)
        dn = sum(1 for b, af in pairs if af < b)
        pv = stats.binomtest(up, up + dn, 0.5).pvalue if up + dn else float("nan")
        ratio = after / before if before else float("nan")
        rows.append({"window_years": win,
                     "decisions_on_or_before": cutoff.date().isoformat(),
                     "n_firms": n_firms_used, "n_owner_links": len(pairs),
                     "registered_before": before, "registered_after": after,
                     "ratio_after_before": round(ratio, 3),
                     "owners_more_after": up, "owners_more_before": dn,
                     "sign_test_p": pv})
        print(f"\n  window {win} years, decisions on or before {cutoff.date()}, "
              f"{n_firms_used:,} firms, {len(pairs):,} owner-firm links")
        print(f"    registered BEFORE the decision : {before:,}")
        print(f"    registered AFTER the decision  : {after:,}")
        print(f"    ratio after / before           : {ratio:.2f}x")
        print(f"    owners with more after         : {up:,}")
        print(f"    owners with more before        : {dn:,}")
        print(f"    paired sign test               : p = {pv:.3g}")

    out = pd.DataFrame(rows)
    out.to_csv(HERE / "successor_control.csv", index=False)
    print("\nwrote successor_control.csv")
    r3 = out.loc[out["window_years"] == 3, "ratio_after_before"].iloc[0]
    if r3 >= 1.25:
        verdict = ("Owners register materially more companies after being sanctioned than "
                   "before. The successor list is worth investigating.")
    elif r3 <= 0.8:
        verdict = ("Owners register FEWER companies after being sanctioned. The successor "
                   "list is not evidence of evasion and the 556 should not be presented "
                   "as such.")
    else:
        verdict = ("The rate is flat. The owners of sanctioned firms are simply people who "
                   "start companies, and the 556 is a prompt to look, not a finding.")
    print(f"\nVERDICT at a 3-year window: {verdict}")


if __name__ == "__main__":
    main()
