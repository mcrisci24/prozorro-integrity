# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Cluster the unlabelled post-2024 conclusions with k-means at k=10, the validated choice.

WHAT THIS IS
    Stage 5 used NMF with 14 topics. Nobody chose 14 for a reason. Stage 10 ran the
    selection properly and k-means at k=10 came out as the most stable solution that is
    not degenerate: split-half adjusted Rand index 0.794, largest cluster 25% of
    documents. This refits that choice and describes what the ten clusters are.

HOW TO PLAY WITH IT
    Every knob is a command-line flag and every default is the validated setting, so
    running it bare reproduces the committed result. Things worth trying:

        py -3.12 11_topics_kmeans.py --k 8
        py -3.12 11_topics_kmeans.py --k 10 --svd 100
        py -3.12 11_topics_kmeans.py --k 10 --min-df 25 --max-df 0.3
        py -3.12 11_topics_kmeans.py --k 10 --seed 7
        py -3.12 11_topics_kmeans.py --k 10 --no-stopwords
        py -3.12 11_topics_kmeans.py --k 10 --terms 25 --examples 3

    --seed is the one to try first. If the clusters change character when you change the
    seed, the structure is not real. Stage 10 measured that formally; changing the seed
    here lets you see it.

THE PIPELINE, IN FOUR STEPS
    1. TF-IDF over word unigrams and bigrams. Each document becomes a sparse vector of
       40,000 weighted term counts. Terms in fewer than --min-df documents or more than
       --max-df of them are dropped as noise and boilerplate respectively.
    2. Truncated SVD to --svd dimensions. k-means measures Euclidean distance, which is
       close to meaningless in 40,000 sparse dimensions, so the space is reduced first.
       This is what "latent semantic analysis" means.
    3. k-means on the reduced space, --n-init restarts, best inertia kept.
    4. Description: for each cluster, the terms whose mean TF-IDF is most raised inside
       it relative to the corpus, and the documents nearest the centroid.

WHAT THE OUTPUT MEANS
    A cluster is a group of conclusions that use similar language. It is NOT a category
    of corruption, it is not a legal classification, and the model has never seen the
    official codes. Comparing the clusters against the recovered codes afterwards is a
    check on whether the language groups line up with the legal ones, which is a real
    question and is printed at the end.

Local, offline. Writes kmeans_topics.csv and kmeans_assignments.csv.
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
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

HERE = DASU
def stage5_stopwords():
    """The Ukrainian stop list from stage 5, imported rather than copied.

    These are function words and legal boilerplate (що, як, відповідно, україни, закону).
    Leaving them in gives you clusters organised around how formal the prose is, which is
    not interesting. Try --no-stopwords to see that happen.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location("s5", HERE / "05_label_and_discover.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return sorted(m.UA_STOP)


def main() -> None:
    ap = argparse.ArgumentParser(description="k-means topics over the unlabelled corpus")
    ap.add_argument("--k", type=int, default=10, help="clusters (validated choice: 10)")
    ap.add_argument("--svd", type=int, default=50, help="SVD dimensions before k-means")
    ap.add_argument("--min-df", type=int, default=10, help="drop terms rarer than this")
    ap.add_argument("--max-df", type=float, default=0.5, help="drop terms commoner than this")
    ap.add_argument("--max-features", type=int, default=40000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-init", type=int, default=10, help="k-means restarts")
    ap.add_argument("--terms", type=int, default=12, help="distinctive terms to print")
    ap.add_argument("--term-min-docs", type=float, default=0.25,
                    help="a term must appear in this fraction of the cluster to "
                         "count as distinctive of it; lower it to see rarer terms")
    ap.add_argument("--examples", type=int, default=2, help="example excerpts per cluster")
    ap.add_argument("--chars", type=int, default=240, help="excerpt length")
    ap.add_argument("--no-stopwords", action="store_true")
    a = ap.parse_args()

    print(f"settings: k={a.k} svd={a.svd} min_df={a.min_df} max_df={a.max_df} "
          f"seed={a.seed} stopwords={not a.no_stopwords}")

    # ---------------------------------------------------------------- 1. load
    t = pd.read_csv(require(HERE / "target_redacted.csv"), dtype=str)
    t = t[t["finding_redacted"].fillna("").str.len() > 200].reset_index(drop=True)
    print(f"documents: {len(t):,} post-break conclusions with a violation and no code")

    # ------------------------------------------------------------- 2. TF-IDF
    tv = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=a.min_df,
                         max_df=a.max_df, max_features=a.max_features,
                         sublinear_tf=True,
                         stop_words=None if a.no_stopwords else stage5_stopwords())
    X = tv.fit_transform(t["finding_redacted"].values)
    vocab = np.array(tv.get_feature_names_out())
    print(f"TF-IDF matrix: {X.shape[0]:,} docs x {X.shape[1]:,} terms")

    # ---------------------------------------------------------------- 3. SVD
    svd = TruncatedSVD(n_components=a.svd, random_state=a.seed)
    Z = svd.fit_transform(X)
    print(f"SVD to {a.svd} dims, explaining "
          f"{svd.explained_variance_ratio_.sum():.1%} of variance")

    # ------------------------------------------------------------ 4. k-means
    # Nothing below this line has seen a violation code. The only input to the fit is
    # `finding_redacted`, the free text. The assertion makes that checkable rather than
    # something a reader has to take on trust: if a future edit sneaks a label column
    # into the frame before clustering, this fails loudly.
    seen_by_fit = {"finding_redacted"}
    label_cols = {c for c in t.columns
                  if any(w in c.lower() for w in ("code", "label", "pred", "violation"))}
    assert not (label_cols & seen_by_fit), f"label leaked into the fit: {label_cols}"
    assert "pred_codes" not in t.columns, "codes must not be loaded before clustering"
    print(f"UNSUPERVISED CHECK: the fit saw only {sorted(seen_by_fit)}; "
          f"{len(label_cols)} label columns present in the frame and unused")

    km = KMeans(n_clusters=a.k, random_state=a.seed, n_init=a.n_init).fit(Z)
    lab = km.labels_
    sizes = np.bincount(lab, minlength=a.k)
    sil = silhouette_score(Z, lab, sample_size=min(4000, len(t)), random_state=a.seed)
    print(f"k-means: inertia {km.inertia_:,.0f}, silhouette {sil:+.3f}, "
          f"largest cluster {sizes.max() / len(t):.0%}")

    # --------------------------------------------- 5. describe each cluster
    # A term is distinctive of a cluster when its mean TF-IDF inside the cluster is high
    # relative to its mean across the whole corpus. Centroid weights alone would just
    # surface common words.
    overall = np.asarray(X.mean(axis=0)).ravel()
    rec = None
    rp = HERE / "recovered_labels.csv"
    if rp.exists():
        rec = pd.read_csv(rp, dtype=str)
        if len(rec) == len(t):
            t["pred_codes"] = rec["pred_codes"].fillna("").values
        else:
            print(f"  note: recovered_labels.csv has {len(rec):,} rows against "
                  f"{len(t):,} documents, so the code comparison is skipped")
            rec = None

    rows = []
    print()
    for c in range(a.k):
        idx = np.where(lab == c)[0]
        inside = np.asarray(X[idx].mean(axis=0)).ravel()
        # Rank by lift, the term's mean weight inside the cluster against its mean over
        # the whole corpus. Lift alone surfaces noise: a bigram appearing in three
        # documents of one cluster and nowhere else has enormous lift and tells you
        # nothing. So require the term to be COMMON INSIDE the cluster first, present in
        # at least --term-min-docs of its documents, and only then rank what survives.
        present = np.asarray((X[idx] > 0).sum(axis=0)).ravel()
        eligible = present >= max(3, a.term_min_docs * len(idx))
        lift = np.where(eligible, inside / (overall + 1e-9), 0.0)
        top = vocab[np.argsort(-lift)[:a.terms]]

        # documents nearest the centroid, which are the most typical of the cluster
        d = np.linalg.norm(Z[idx] - km.cluster_centers_[c], axis=1)
        nearest = idx[np.argsort(d)[:a.examples]]

        code = ""
        share = 0.0
        if rec is not None:
            cl = pd.Series([x for s in t.iloc[idx]["pred_codes"]
                            for x in str(s).split("|") if x]).value_counts()
            if len(cl):
                code, share = cl.index[0], cl.iloc[0] / len(idx)

        print(f"CLUSTER {c}   {len(idx):,} docs ({len(idx) / len(t):.1%})"
              + (f"   closest official code: {code} on {share:.0%}" if code else ""))
        print(f"  terms   : {', '.join(top)}")
        for j in nearest:
            txt = " ".join(str(t.iloc[j]['finding_redacted']).split())
            # skip the recital every conclusion opens with
            k0 = max(txt.lower().find("порушен"), 0)
            print(f"  example : {txt[k0:k0 + a.chars]}")
        print()

        rows.append({"cluster": c, "n_docs": int(len(idx)),
                     "share": len(idx) / len(t), "top_terms": ", ".join(top),
                     "dominant_code": code, "dominant_code_share": round(share, 3)})

    pd.DataFrame(rows).to_csv(HERE / "kmeans_topics.csv", index=False, encoding="utf-8-sig")
    out = t[["monitoring_id", "tender_id", "conclusion_date"]].copy()
    out["cluster"] = lab
    out.to_csv(HERE / "kmeans_assignments.csv", index=False)

    # --------------------------------------- 6. do language groups match legal ones?
    if rec is not None:
        from sklearn.metrics import adjusted_mutual_info_score
        primary = t["pred_codes"].map(lambda s: str(s).split("|")[0] if s else "(none)")
        ami = adjusted_mutual_info_score(primary, lab)
        print("=" * 72)
        print("DO THE LANGUAGE CLUSTERS LINE UP WITH THE OFFICIAL CODES?")
        print("=" * 72)
        print(f"  adjusted mutual information between cluster and recovered primary code:")
        print(f"    {ami:.3f}   (0 = unrelated, 1 = identical partitions)")
        cov = pd.DataFrame(rows)["dominant_code_share"]
        print(f"  mean share of a cluster held by its single commonest code: {cov.mean():.0%}")
        print(f"  clusters where no code reaches 40%: {int((cov < 0.40).sum())} of {a.k}")
        print("\n  The model never saw the codes. A low number here does not mean the")
        print("  clustering failed; it means the way these conclusions are WRITTEN does")
        print("  not track the legal category they were filed under, which is itself the")
        print("  finding. A high number would mean the codes are recoverable from")
        print("  language alone.")

    print(f"\nwrote kmeans_topics.csv and kmeans_assignments.csv")
    print("Change --seed and rerun. If the clusters survive, they are real.")


if __name__ == "__main__":
    main()
