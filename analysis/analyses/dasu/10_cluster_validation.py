# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Was 14 topics the right number, and is NMF the right method? Checked, not assumed.

Stage 5 ran NMF with `n_components=14` and reported the topics. Nobody chose 14 for a
reason. The professor asked to check the clustering method and that is a fair hit: a
number of clusters picked by hand is a free parameter that can be tuned until the story
looks good, and an unvalidated clustering is not a finding.

This runs the selection properly on the post-break text, the 10,736 conclusions that
found a violation and carry no code, which is the set the professor wants treated as
genuinely unlabelled.

Three criteria, because no single one is sufficient:

  RECONSTRUCTION ERROR falls monotonically with k for NMF, so it can only show an elbow,
  never an optimum. Reported for the elbow and nothing else.

  STABILITY is the one that matters. Fit the model twice on two disjoint halves of the
  data, project both onto the full set, and measure how far the two partitions agree with
  the adjusted Rand index. A clustering that is real survives being fitted on half the
  data. A clustering that is an artefact of the seed does not. Averaged over several
  splits.

  SILHOUETTE on the reduced space, reported with the caveat that it rewards spherical
  clusters and so flatters k-means over NMF. It is a tiebreak, not a verdict.

Two methods are compared on identical features: NMF, which gives parts-based additive
topics and allows a document to load on several, and k-means on an SVD projection, which
forces one cluster per document. They answer slightly different questions, which is
itself worth showing.

Read-only, local, slow. Roughly k x splits x 2 fits.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score

HERE = DASU
def load_stage5_stopwords():
    import importlib.util
    spec = importlib.util.spec_from_file_location("s5", HERE / "05_label_and_discover.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return sorted(m.UA_STOP)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ks", type=int, nargs="+",
                    default=[4, 6, 8, 10, 12, 14, 16, 20, 24])
    ap.add_argument("--splits", type=int, default=3)
    ap.add_argument("--sil-sample", type=int, default=3000)
    a = ap.parse_args()

    t = pd.read_csv(require(HERE / "target_redacted.csv"), dtype=str)
    t = t[t["finding_redacted"].fillna("").str.len() > 200].reset_index(drop=True)
    print(f"post-break conclusions treated as unlabelled: {len(t):,}")

    tv = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=10, max_df=0.5,
                         max_features=40000, sublinear_tf=True,
                         stop_words=load_stage5_stopwords())
    X = tv.fit_transform(t["finding_redacted"].values)
    print(f"features: {X.shape[1]:,}")

    rng = np.random.default_rng(11)
    n = X.shape[0]
    splits = []
    for _ in range(a.splits):
        p = rng.permutation(n)
        splits.append((p[: n // 2], p[n // 2:]))

    # Silhouette on a fixed subsample of a shared SVD space, so the two methods are
    # scored in the same geometry rather than each in its own.
    svd = TruncatedSVD(n_components=50, random_state=0)
    Z = svd.fit_transform(X)
    sil_idx = rng.choice(n, size=min(a.sil_sample, n), replace=False)

    rows = []
    for k in a.ks:
        # ---- NMF
        nmf = NMF(n_components=k, random_state=0, init="nndsvda", max_iter=400)
        W = nmf.fit_transform(X)
        lab_nmf = W.argmax(axis=1)
        err = float(nmf.reconstruction_err_)

        aris = []
        for ia, ib in splits:
            la = NMF(n_components=k, random_state=1, init="nndsvda",
                     max_iter=300).fit(X[ia]).transform(X).argmax(axis=1)
            lb = NMF(n_components=k, random_state=2, init="nndsvda",
                     max_iter=300).fit(X[ib]).transform(X).argmax(axis=1)
            aris.append(adjusted_rand_score(la, lb))
        ari_nmf = float(np.mean(aris))
        sil_nmf = float(silhouette_score(Z[sil_idx], lab_nmf[sil_idx]))

        # ---- k-means on the SVD projection
        km = KMeans(n_clusters=k, random_state=0, n_init=10).fit(Z)
        lab_km = km.labels_
        aris = []
        for ia, ib in splits:
            la = KMeans(n_clusters=k, random_state=1, n_init=5).fit(Z[ia]).predict(Z)
            lb = KMeans(n_clusters=k, random_state=2, n_init=5).fit(Z[ib]).predict(Z)
            aris.append(adjusted_rand_score(la, lb))
        ari_km = float(np.mean(aris))
        sil_km = float(silhouette_score(Z[sil_idx], lab_km[sil_idx]))

        # How lopsided is the partition? One cluster holding most documents is a
        # degenerate solution even when the indices look fine.
        big_nmf = float(np.bincount(lab_nmf, minlength=k).max() / n)
        big_km = float(np.bincount(lab_km, minlength=k).max() / n)

        rows.append({"k": k, "nmf_stability_ari": ari_nmf, "nmf_silhouette": sil_nmf,
                     "nmf_recon_err": err, "nmf_largest_cluster": big_nmf,
                     "km_stability_ari": ari_km, "km_silhouette": sil_km,
                     "km_largest_cluster": big_km})
        print(f"  k={k:>3}  NMF ari={ari_nmf:.3f} sil={sil_nmf:+.3f} "
              f"big={big_nmf:.0%}   |  KMeans ari={ari_km:.3f} sil={sil_km:+.3f} "
              f"big={big_km:.0%}", flush=True)

    d = pd.DataFrame(rows)
    d.to_csv(HERE / "cluster_validation.csv", index=False)

    print("\n" + "=" * 74)
    print("SELECTION")
    print("=" * 74)
    bn = d.loc[d["nmf_stability_ari"].idxmax()]
    bk = d.loc[d["km_stability_ari"].idxmax()]
    print(f"  most stable NMF    : k={int(bn['k'])}  ARI {bn['nmf_stability_ari']:.3f}")
    print(f"  most stable KMeans : k={int(bk['k'])}  ARI {bk['km_stability_ari']:.3f}")
    at14 = d[d["k"] == 14]
    if len(at14):
        r = at14.iloc[0]
        print(f"\n  the k=14 actually used: NMF ARI {r['nmf_stability_ari']:.3f}, "
              f"silhouette {r['nmf_silhouette']:+.3f}, largest cluster "
              f"{r['nmf_largest_cluster']:.0%}")
        best = bn["nmf_stability_ari"]
        gap = best - r["nmf_stability_ari"]
        print(f"  gap to the most stable k on ARI: {gap:+.3f}")
        if gap > 0.10:
            print("  VERDICT: 14 is materially less stable than the best k. The topic")
            print("  set should be refitted at the stable k before the categories are")
            print("  quoted as a finding.")
        elif gap > 0.03:
            print("  VERDICT: 14 is somewhat less stable than the best k. Usable, but")
            print("  the sensitivity belongs in the write-up.")
        else:
            print("  VERDICT: 14 is within noise of the most stable k. The choice was")
            print("  arbitrary but it was not a bad one.")
    print("\n  Stability is the criterion to lead with. Reconstruction error falls with k")
    print("  by construction and silhouette rewards the spherical clusters k-means is")
    print("  built to find, so neither can choose k on its own.")
    print("\nwrote cluster_validation.csv")


if __name__ == "__main__":
    main()
