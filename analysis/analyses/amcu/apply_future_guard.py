# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Apply the pipeline's future-date guard to the independent register and see what it costs.

`labels_amcu.rows_dropped_future_dated = 3198` against `decision_firm_rows = 6320`: the shipped
pipeline deletes 33.6% of the label rows it parsed. The generated report does not mention it.

The derivation of `snapshot_date` is not the cause - `future_date_test.py` checked all 266
resources against the live catalogue and the pipeline's regex matches every one, with no
disagreement. So either the source files really do list decisions dated after their own "станом
на" date, or the decision date is parsed wrongly.

This applies the same guard,

    drop where decision_date > snapshot_date + 7 days

to the 265-snapshot independent parse, where the snapshot date comes from the resource name and
no such guard is applied, and reports what it would remove. If the loss reproduces, the guard is
deleting real decisions and the "as of" date in the resource title is simply stale relative to
the file's contents. If it does not reproduce, the loss is specific to the pipeline's parse.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import json
import re
from pathlib import Path

import pandas as pd

HERE = AMCU
NAME_RE = re.compile(r"(\d{2})[._\-/](\d{2})[._\-/](\d{4})")
URL_RE = re.compile(r"/(\d{4})-(\d{2})-(\d{2})_")


def snapshot_dates() -> dict[str, pd.Timestamp]:
    man = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    out: dict[str, pd.Timestamp] = {}
    for url, r in man.items():
        if r.get("status") != "ok" or not r.get("file"):
            continue
        d = None
        m = NAME_RE.search(r.get("name") or "")
        if m:
            try:
                d = pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}")
            except ValueError:
                d = None
        if d is None:
            m = URL_RE.search(url)
            if m:
                d = pd.Timestamp(f"{m[1]}-{m[2]}-{m[3]}")
        if d is not None:
            out[r["file"]] = d
    return out


def main() -> None:
    snap = snapshot_dates()
    print(f"snapshot dates recovered for {len(snap)} of 265 downloaded files")

    d = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    d["decision_date"] = pd.to_datetime(d["decision_date"], errors="coerce")
    d = d[d["decision_date"].notna()].copy()
    d["snapshot_date"] = d["src"].map(snap)
    known = d["snapshot_date"].notna()
    print(f"register rows with a known snapshot date: {int(known.sum()):,} of {len(d):,}")

    k = d[known].copy()
    k["lag_days"] = (k["decision_date"] - k["snapshot_date"]).dt.days
    future = k["lag_days"] > 7
    print("\n=== the pipeline's guard, applied to the independent register ===")
    print(f"  rows                                  : {len(k):,}")
    print(f"  decision_date > snapshot_date + 7d    : {int(future.sum()):,} "
          f"({future.mean():.1%})")
    print(f"  pipeline, same guard, its own parse   : 3,198 dropped of 9,518 parsed (33.6%)")

    print("\n=== how far ahead of its snapshot is a decision, when it is ahead? ===")
    if int(future.sum()):
        f = k[future]["lag_days"]
        for q in (0.5, 0.9, 0.99):
            print(f"  p{int(q * 100):<3} {f.quantile(q):>8.0f} days")
        print(f"  max  {f.max():>8.0f} days")

    print("\n=== does the loss concentrate in particular snapshots? ===")
    by = (k.assign(f=future).groupby("src")
            .agg(rows=("f", "size"), dropped=("f", "sum"))
            .assign(share=lambda x: x["dropped"] / x["rows"]))
    allbad = by[by["share"] > 0.9]
    print(f"  snapshots losing > 90% of their rows : {len(allbad)} of {len(by)}")
    print(f"  snapshots losing nothing             : {int((by['dropped'] == 0).sum())}")

    # the unique-decision view: a decision kept by one snapshot survives the union
    k["dec_key"] = (k["decision_number"].astype(str) + "|"
                    + k["decision_date"].dt.strftime("%Y-%m-%d") + "|"
                    + k["body_norm"].astype(str) + "|" + k["code"].astype(str))
    kept_any = set(k.loc[~future, "dec_key"])
    all_keys = set(k["dec_key"])
    print("\n=== but the register is a UNION over snapshots, so what is actually lost? ===")
    print(f"  distinct decision-firm rows, no guard      : {len(all_keys):,}")
    print(f"  distinct rows surviving in >= 1 snapshot   : {len(kept_any):,}")
    print(f"  distinct rows the guard removes entirely   : {len(all_keys - kept_any):,} "
          f"({len(all_keys - kept_any) / len(all_keys):.2%})")
    print("  A row dropped from a stale snapshot is usually re-listed by a later one, so the")
    print("  union absorbs most of the per-row loss. The 3,198 figure counts row-snapshot")
    print("  pairs before deduplication, not decisions lost from the register.")

    lost = k[~k["dec_key"].isin(kept_any)]
    if len(lost):
        print("\n  decisions the guard removes from the register entirely, by year:")
        print(lost["decision_date"].dt.year.value_counts().sort_index().to_string())

    out = HERE / "future_guard_effect.csv"
    by.sort_values("share", ascending=False).to_csv(out, encoding="utf-8")
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
