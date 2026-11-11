# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Fix the collision, then check whether the ownership result survives the fix.

`decile1_collisions.py` found that the parties generating decile-1 pairs are names attached to a
median of 376 firms NATIONALLY (p90 1,376), while the parties generating top-decile pairs are
attached to a median of 57 (p90 537), and that national frequency falls monotonically from
decile 1 to decile 10. The cause is the guard: `never_sanctioned_test.py` drops a party linked to
more than 50 firms *within the scored subset*, so a common Ukrainian name present at 400 firms
nationwide survives as long as fewer than 51 of them are scored - and then manufactures up to
1,225 spurious pairs.

The fix is to cap on national frequency instead. This re-runs the enrichment under national caps
and asks two questions:

  1. does the decile-1 bump disappear?   (it should, if the diagnosis is right)
  2. does the top-decile enrichment survive? (it must, or Contribution 2 does not hold)

Reported at three caps so the result is not an artefact of one threshold, and for the
never-sanctioned subset as well, since that is the finding that answers R7.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, SCRATCH, require  # noqa: E402


from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

V34 = SCRATCH / "v34"

AMCU = AMCU / "amcu_decisions_court.csv"
MODELS = ["M0_activity", "M1_lr", "M1_screens", "M3b_no_identity", "M2_identity", "M1c_cri"]
CAPS = [("subset-50 (as published)", None, 50), ("national-50", 50, None),
        ("national-20", 20, None), ("national-10", 10, None)]


def enrichment(sc: pd.DataFrame, own: pd.DataFrame, nat: pd.Series,
               nat_cap: int | None, sub_cap: int | None) -> dict:
    o = own[own["edrpou"].isin(set(sc["edrpou"]))]
    if nat_cap is not None:
        o = o[o["party_norm"].map(nat).le(nat_cap)]
    if sub_cap is not None:
        sizes = o.groupby("party_norm")["edrpou"].nunique()
        o = o[o["party_norm"].isin(set(sizes[sizes <= sub_cap].index))]

    sc = sc.copy()
    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
    dec = dict(zip(sc["edrpou"], sc["decile"]))

    pf = defaultdict(set)
    for c, q in zip(o["edrpou"], o["party_norm"]):
        pf[q].add(c)

    within = defaultdict(int)
    for firms in pf.values():
        if len(firms) < 2:
            continue
        cnt = defaultdict(int)
        for f in firms:
            cnt[dec[f]] += 1
        for d, k in cnt.items():
            if k >= 2:
                within[d] += k * (k - 1) // 2

    rates = {d: within.get(d, 0) / max(1, int((sc["decile"] == d).sum())) * 1000
             for d in range(1, 11)}
    lo = float(np.mean([rates[d] for d in (2, 3, 4, 5)]))      # exclude d1 from the baseline
    lo_incl = float(np.mean([rates[d] for d in (1, 2, 3, 4, 5)]))
    return {"rates": rates, "top": rates[10], "d1": rates[1], "bot4": lo,
            "bot5": lo_incl,
            "ratio": rates[10] / lo if lo else float("nan"),
            "ratio_published": rates[10] / lo_incl if lo_incl else float("nan"),
            "d1_ratio": rates[1] / lo if lo else float("nan")}


def main() -> None:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    nat = own.groupby("party_norm")["edrpou"].nunique()
    print(f"owners {len(own):,} rows · {own['party_norm'].nunique():,} party names")
    for c in (10, 20, 50):
        print(f"  party names attached to <= {c:>3} firms nationally: "
              f"{(nat <= c).mean():.2%} of names, "
              f"{own['party_norm'].map(nat).le(c).mean():.2%} of owner rows")

    amcu = pd.read_csv(AMCU, dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())

    rows = []
    for split in ("ALL", "NEVER-SANCTIONED"):
        print(f"\n########## {split} ##########")
        for label, nat_cap, sub_cap in CAPS:
            print(f"\n=== {label} ===")
            print(f"  {'model':<18}{'d1/bot4':>9}{'top/bot4':>10}"
                  f"{'top/bot5':>10}{'d1':>8}{'bot4':>8}{'top':>8}")
            for m in MODELS:
                p = V34 / f"{m}.parquet"
                if not p.exists():
                    continue
                sc = pd.read_parquet(p)
                sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
                sc = sc[sc["edrpou"].isin(set(own["edrpou"]))]
                if split == "NEVER-SANCTIONED":
                    sc = sc[~sc["edrpou"].isin(sanctioned)]
                r = enrichment(sc, own, nat, nat_cap, sub_cap)
                print(f"  {m:<18}{r['d1_ratio']:>8.2f}x{r['ratio']:>9.2f}x"
                      f"{r['ratio_published']:>9.2f}x{r['d1']:>8.1f}"
                      f"{r['bot4']:>8.1f}{r['top']:>8.1f}")
                rows.append({"split": split, "cap": label, "model": m,
                             "d1_ratio": r["d1_ratio"], "ratio_bot4": r["ratio"],
                             "ratio_bot5": r["ratio_published"],
                             "d1": r["d1"], "bot4": r["bot4"], "top": r["top"],
                             **{f"d{d}": r["rates"][d] for d in range(1, 11)}})

    df = pd.DataFrame(rows)
    out = EDR / "national_cap_results.csv"
    df.to_csv(out, index=False)
    print(f"\nwrote {out.name}")

    print("\n=== summary: does the fix remove the anomaly and keep the finding? ===")
    for split in ("ALL", "NEVER-SANCTIONED"):
        s = df[df["split"] == split]
        print(f"\n  {split}")
        print(f"    {'cap':<26}{'mean d1/bot4':>14}{'mean top/bot4':>15}")
        for label, _, _ in CAPS:
            g = s[s["cap"] == label]
            print(f"    {label:<26}{g['d1_ratio'].mean():>13.2f}x"
                  f"{g['ratio_bot4'].mean():>14.2f}x")
    print("\n  A d1/bot4 ratio near 1.0 means the decile-1 bump is gone. A top/bot4 ratio that")
    print("  stays well above 1 means the ownership enrichment is not an artefact of the same")
    print("  common names, and Contribution 2 survives the correction.")


if __name__ == "__main__":
    main()
