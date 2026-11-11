# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does the ownership enrichment survive among firms AMCU never sanctioned?

The paper's own referee calls the enforcement-selection threat untested (R7) and judges its
only independent check to measure monitoring selection rather than violations (R8).

The logic here: if high-scoring firms are owner-linked only because AMCU already caught them,
the enrichment should vanish once sanctioned firms are removed. If it survives among the
never-sanctioned, the models are locating coordination the regulator has not acted on, using
no ownership information at all.

Inputs, all already on disk:
  scores   papers/cartel-screening/results/scores/F1__*.parquet  (committed, v3.4)
  owners   EDR founders / beneficial owners / directors, 6.26M rows
  labels   the rebuilt AMCU register, 265/265 snapshots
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
EDR = EDR
AMCU = AMCU / "amcu_decisions_court.csv"
CAP = 50          # a party linked to more firms than this is an institution, not a tie
MIN_GROUP = 300   # do not report a decile thinner than this


def load_owners() -> pd.DataFrame:
    own = pd.read_csv(require(EDR / "edr_owners.csv"), dtype=str)
    own["edrpou"] = own["edrpou"].str.strip()
    return own


def enrichment(sc: pd.DataFrame, own_all: pd.DataFrame, label: str) -> dict | None:
    """Shared-owner pair density by score decile. Returns top vs bottom-half ratio."""
    sc = sc[sc["edrpou"].isin(set(own_all["edrpou"]))].copy()
    if len(sc) < MIN_GROUP * 10:
        print(f"  {label:<26} too few joinable firms ({len(sc):,}) -- skipped")
        return None

    own = own_all[own_all["edrpou"].isin(set(sc["edrpou"]))]
    sizes = own.groupby("party_norm")["edrpou"].nunique()
    own = own[own["party_norm"].isin(set(sizes[sizes <= CAP].index))]

    sc["decile"] = pd.qcut(sc["score"].rank(method="first"), 10, labels=False) + 1
    dec = dict(zip(sc["edrpou"], sc["decile"]))

    pf = defaultdict(set)
    for c, p in zip(own["edrpou"], own["party_norm"]):
        pf[p].add(c)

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

    rates = {d: within.get(d, 0) / max(1, (sc["decile"] == d).sum()) * 1000 for d in range(1, 11)}
    lo = float(np.mean([rates[d] for d in (1, 2, 3, 4, 5)]))
    ratio = rates[10] / lo if lo else float("nan")
    print(f"  {label:<26} n={len(sc):>6,}  top={rates[10]:>6.1f}  bot5={lo:>6.1f}  "
          f"ratio={ratio:>5.2f}x   d1={rates[1]:>6.1f}")
    return {"label": label, "n": len(sc), "top": rates[10], "bot5": lo, "ratio": ratio,
            "rates": rates}


def main() -> None:
    own_all = load_owners()

    amcu = pd.read_csv(AMCU, dtype=str)
    sanctioned = set(amcu["code"].dropna().str.strip())
    print(f"AMCU register (rebuilt, 265/265 snapshots): {len(amcu):,} rows, "
          f"{len(sanctioned):,} distinct sanctioned firms\n")

    models = ["M0_activity", "M1_screens", "M1_lr", "M3b_no_identity", "M2_identity", "M1c_cri"]
    rows = []

    for split in ("ALL", "NEVER-SANCTIONED", "SANCTIONED"):
        print(f"=== {split} ===")
        for m in models:
            p = V34 / f"{m}.parquet"
            if not p.exists():
                continue
            sc = pd.read_parquet(p)
            sc["edrpou"] = sc["edrpou"].astype(str).str.strip()
            if split == "NEVER-SANCTIONED":
                sc = sc[~sc["edrpou"].isin(sanctioned)]
            elif split == "SANCTIONED":
                sc = sc[sc["edrpou"].isin(sanctioned)]
            r = enrichment(sc, own_all, m)
            if r:
                r["split"] = split
                rows.append(r)
        print()

    out = pd.DataFrame([{k: v for k, v in r.items() if k != "rates"} for r in rows])
    out.to_csv(EDR / "never_sanctioned_results.csv", index=False)
    print(f"wrote {EDR / 'never_sanctioned_results.csv'}")

    # headline comparison
    a = {r["label"]: r["ratio"] for r in rows if r["split"] == "ALL"}
    n = {r["label"]: r["ratio"] for r in rows if r["split"] == "NEVER-SANCTIONED"}
    print("\n=== does the enrichment survive removal of sanctioned firms? ===")
    print(f"  {'model':<20}{'all':>8}{'never-sanctioned':>20}{'retained':>11}")
    for m in models:
        if m in a and m in n:
            print(f"  {m:<20}{a[m]:>7.2f}x{n[m]:>19.2f}x{n[m]/a[m]:>10.0%}")


if __name__ == "__main__":
    main()
