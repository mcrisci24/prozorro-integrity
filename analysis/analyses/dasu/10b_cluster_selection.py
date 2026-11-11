# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Choose k honestly from the validation grid, excluding degenerate solutions.

`10_cluster_validation.py` printed a verdict that picked k=4 because its split-half
adjusted Rand index was the highest in the grid, 0.911. That verdict was wrong, and the
reason is worth recording rather than quietly fixing: a clustering that puts 67% of the
documents in one cluster is trivially reproducible, because almost any two fits agree
about the blob. Stability alone rewards degeneracy. Any selection rule that does not
exclude lopsided partitions will pick the least useful solution on the grid.

The rule applied here, stated before looking at which k wins:

  1. A solution is ADMISSIBLE only if its largest cluster holds under 30% of documents.
     Above that the partition is one blob plus crumbs and the topics are not describing
     the corpus.
  2. Among admissible solutions, maximise split-half stability.
  3. Report the runner-up and the gap, so a reader can see whether the choice was
     decisive or arbitrary.

Reads cluster_validation.csv. No refitting.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


from pathlib import Path

import pandas as pd

HERE = DASU
MAX_BLOB = 0.30


def main() -> None:
    d = pd.read_csv(HERE / "cluster_validation.csv")
    long = []
    for m in ("nmf", "km"):
        for _, r in d.iterrows():
            long.append({"method": "NMF" if m == "nmf" else "KMeans", "k": int(r["k"]),
                         "stability": r[f"{m}_stability_ari"],
                         "silhouette": r[f"{m}_silhouette"],
                         "largest": r[f"{m}_largest_cluster"]})
    L = pd.DataFrame(long)
    L["admissible"] = L["largest"] < MAX_BLOB

    print(f"grid: {len(L)} solutions, {int(L['admissible'].sum())} admissible "
          f"(largest cluster under {MAX_BLOB:.0%})\n")
    print(f"{'method':<8}{'k':>4}{'stability':>11}{'silhouette':>12}"
          f"{'largest':>9}{'admissible':>12}")
    for _, r in L.sort_values(["method", "k"]).iterrows():
        print(f"{r['method']:<8}{r['k']:>4}{r['stability']:>11.3f}"
              f"{r['silhouette']:>+12.3f}{r['largest']:>8.0%}"
              f"{('yes' if r['admissible'] else 'NO, degenerate'):>12}")

    A = L[L["admissible"]].sort_values("stability", ascending=False)
    best = A.iloc[0]
    second = A.iloc[1]
    print(f"\n{'=' * 70}\nSELECTION\n{'=' * 70}")
    print(f"  best admissible   : {best['method']} k={int(best['k'])}  "
          f"stability {best['stability']:.3f}, largest cluster {best['largest']:.0%}")
    print(f"  runner-up         : {second['method']} k={int(second['k'])}  "
          f"stability {second['stability']:.3f}")
    print(f"  gap               : {best['stability'] - second['stability']:+.3f}")

    used = L[(L["method"] == "NMF") & (L["k"] == 14)].iloc[0]
    print(f"\n  the k=14 NMF actually used: stability {used['stability']:.3f}, "
          f"largest cluster {used['largest']:.0%}, admissible")
    bn = A[A["method"] == "NMF"].iloc[0]
    print(f"  best admissible NMF       : k={int(bn['k'])} at {bn['stability']:.3f}")
    print(f"  gap from 14 to that       : {bn['stability'] - used['stability']:+.3f}")

    print(f"\n{'=' * 70}\nWHAT THIS ACTUALLY SAYS\n{'=' * 70}")
    print("  Excluding degenerate solutions, split-half stability across the whole")
    print(f"  admissible grid runs {A['stability'].min():.3f} to {A['stability'].max():.3f}. "
          f"An adjusted Rand index")
    print("  around 0.6 means two fits on disjoint halves agree only moderately. The")
    print("  topic structure in this corpus is soft: there is signal, but there is no")
    print("  sharp number of clusters that the data insists on.")
    print()
    print("  Consequences for the 14 categories already published:")
    print(f"    - k=14 is admissible and sits {bn['stability'] - used['stability']:.3f} "
          f"below the best admissible NMF solution.")
    print("    - It was chosen arbitrarily, and the honest statement is that any k")
    print("      between 8 and 24 would have been about as defensible.")
    print("    - The categories should therefore be described as ONE readable")
    print("      partition of the corpus, not as the number of kinds of violation")
    print("      that exist. Their value is the named definitions and the statute")
    print("      mapping, which do not depend on k being optimal.")
    print()
    print("  Method note: KMeans on an SVD projection is the more stable method over")
    print("  most of the admissible range, peaking at k=10. NMF was kept because it")
    print("  is additive, so a document can load on several topics, which matches a")
    print("  multi-label problem. That is a defensible choice but it is a choice, and")
    print("  it costs stability.")

    L.to_csv(HERE / "cluster_selection.csv", index=False)
    print("\nwrote cluster_selection.csv")


if __name__ == "__main__":
    main()
