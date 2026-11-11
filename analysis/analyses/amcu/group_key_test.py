# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""R2, re-examined against the code that actually shipped - and a correction.

An earlier write-up (`docs/cartel/C1_register_rebuild.md` section 3) quantified R2 as a loose
dedup key on `(decision_number, code)` that destroys 743 rows and fuses unrelated firms into one
cartel group. Reading `papers/cartel-screening/src/cartel/labels.py` shows that is NOT what the
pipeline does:

    key = ["amcu_body", "decision_number", "decision_date", "edrpou"]        # line 189
    dec["group_id"] = dec.groupby(["amcu_body", "decision_number", "decision_date"]).ngroup()

The key already carries the office and the date, so the fusion failure mode does not occur and
the 743-row figure describes a hypothesis, not the shipped behaviour. That claim has to be
withdrawn.

A real defect remains, and it runs the other way - which is the direction referee R2 actually
alleged ("formatting variants inflate counts and split cartel groups"). The key uses the RAW
`structuralUnit` string. 60 raw spellings denote 45 offices. When one office is spelled two ways
across snapshots, one decision becomes two `group_id`s, so:

  * a cartel is counted as two smaller cartels;
  * `n_firms` per group is understated, which is the pair-recovery target;
  * `group_id` is the bootstrap cluster, so members of one cartel land in different clusters and
    the cartel-clustered confidence intervals come out too narrow.

This script measures that splitting on the rebuilt 265/265 register.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import re
import unicodedata
from pathlib import Path

import pandas as pd

AMCU = Path(__file__).resolve().parent / "amcu_decisions_court.csv"


def main() -> None:
    d = pd.read_csv(AMCU, dtype=str)
    d["decision_date"] = pd.to_datetime(d["decision_date"], errors="coerce")
    d = d[d["decision_date"].notna() & d["code"].notna()].copy()
    d["code"] = d["code"].str.strip()
    d["amcu_body"] = d["amcu_body"].fillna("")
    d["body_norm"] = d["body_norm"].fillna("")

    print(f"register: {len(d):,} decision-firm rows, {d['code'].nunique():,} firms")
    print(f"  raw office spellings        : {d['amcu_body'].nunique()}")
    print(f"  normalised offices          : {d['body_norm'].nunique()}")

    raw_key = ["amcu_body", "decision_number", "decision_date"]
    nrm_key = ["body_norm", "decision_number", "decision_date"]

    g_raw = d.groupby(raw_key, dropna=False).ngroup()
    g_nrm = d.groupby(nrm_key, dropna=False).ngroup()
    d["g_raw"], d["g_nrm"] = g_raw, g_nrm

    n_raw, n_nrm = d["g_raw"].nunique(), d["g_nrm"].nunique()
    print("\n=== decision groups (the bootstrap cluster and the pair-recovery unit) ===")
    print(f"  pipeline key, raw office spelling : {n_raw:,}")
    print(f"  same key, normalised office       : {n_nrm:,}")
    print(f"  spurious extra groups             : {n_raw - n_nrm:,} "
          f"({(n_raw - n_nrm) / max(1, n_nrm):.1%} inflation)")

    # which normalised groups are split by spelling, and how badly
    split = d.groupby("g_nrm")["g_raw"].nunique()
    n_split = int((split > 1).sum())
    print(f"  normalised groups split by spelling: {n_split:,} of {n_nrm:,} "
          f"({n_split / n_nrm:.2%})")

    # size of the affected cartels, which is what the inflation actually costs
    size_nrm = d.groupby("g_nrm")["code"].nunique()
    aff = size_nrm[split[split > 1].index]
    print("\n=== how large are the cartels that get split? ===")
    print(f"  firms per group, all groups        : mean {size_nrm.mean():.2f}, "
          f"median {size_nrm.median():.0f}, max {size_nrm.max()}")
    if len(aff):
        print(f"  firms per group, split groups      : mean {aff.mean():.2f}, "
              f"median {aff.median():.0f}, max {aff.max()}")
        print(f"  firm-rows sitting in split groups  : "
              f"{int(d[d['g_nrm'].isin(aff.index)]['code'].count()):,}")

    # multi-firm groups are the only ones that carry a pair-recovery signal at all
    multi_nrm = int((size_nrm >= 2).sum())
    size_raw = d.groupby("g_raw")["code"].nunique()
    multi_raw = int((size_raw >= 2).sum())
    print("\n=== groups with 2+ firms (the only ones with a recoverable pair) ===")
    print(f"  normalised : {multi_nrm:,}")
    print(f"  raw        : {multi_raw:,}")

    pairs_nrm = int((size_nrm * (size_nrm - 1) // 2).sum())
    pairs_raw = int((size_raw * (size_raw - 1) // 2).sum())
    print("\n=== within-cartel pairs, the pair-recovery denominator ===")
    print(f"  normalised office : {pairs_nrm:,}")
    print(f"  raw spelling      : {pairs_raw:,}")
    print(f"  pairs lost to spelling variants : {pairs_nrm - pairs_raw:,} "
          f"({(pairs_nrm - pairs_raw) / max(1, pairs_nrm):.2%} of the target)")

    # the original claim, retested, so the retraction is on the record with numbers
    print("\n=== the withdrawn claim, retested ===")
    shipped = d.drop_duplicates(["amcu_body", "decision_number", "decision_date", "code"])
    loose = d.drop_duplicates(["decision_number", "code"])
    print(f"  rows under the shipped key (body, number, date, code) : {len(shipped):,}")
    print(f"  rows under a loose key    (number, code)              : {len(loose):,}")
    print(f"  rows the loose key would destroy                      : {len(shipped) - len(loose):,}")
    print("  The pipeline uses the shipped key, so this loss does not occur. The earlier")
    print("  743-row figure was a property of a key the pipeline never used; withdrawn.")

    out = Path(__file__).resolve().parent / "group_key_results.csv"
    aff_df = (d[d["g_nrm"].isin(aff.index)]
              .groupby(["g_nrm", "body_norm", "decision_number", "decision_date"])
              .agg(n_raw_spellings=("amcu_body", "nunique"), n_firms=("code", "nunique"))
              .reset_index().sort_values("n_firms", ascending=False))
    aff_df.to_csv(out, index=False, encoding="utf-8")
    print(f"\nwrote {out.name}  ({len(aff_df):,} split groups)")


if __name__ == "__main__":
    main()
