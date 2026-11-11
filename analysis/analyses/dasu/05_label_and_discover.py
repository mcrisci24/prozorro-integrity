# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 5: label every uncoded post-break conclusion, and look for what the codes miss.

Two parts, neither of which needs an external API.

**Part A, recovery.** Train the stage-4 model on every labelled pre-break conclusion and apply
it to all 10,736 post-break conclusions that found a violation and carry no specific code. The
temporal holdout in stage 4 is the accuracy to quote for these labels: micro F1 0.836, macro F1
0.648 over 17 codes, and at least one correct code on 92.5% of documents. That evaluation was
deliberately set up as an extrapolation forward in time, which is exactly what this is.

The substantive question is not only *what* the labels are but whether the **mix** matches the
period before the break. The Vanishing Vocabulary paper established that about 74.5% of
post-break findings still describe code-worthy conduct, but not which codes. If the recovered
distribution matches the pre-break distribution, DASU stopped recording a label and nothing
else changed. If it does not, the conduct itself moved, and the missing labels have been hiding
a real change.

**Part B, discovery.** The professor asked whether an LLM could derive categories rather than
apply the official ones. The LLM step is blocked on billing, but the inductive half does not
need one: NMF topic modelling over the post-break text produces candidate groupings and their
distinctive Ukrainian terms. Each topic is then scored against the recovered codes, so topics
that do not line up with any official code are the candidates for conduct the 2018 dictionary
never had a word for. Naming and describing those topics is the one step that genuinely wants
an LLM, and it is a handful of calls rather than 10,736.

Local, offline. Inputs from stages 1 and 2.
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
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import MultiLabelBinarizer

HERE = DASU
MIN_EXAMPLES = 5
UA_STOP = {
    "що", "як", "так", "цей", "цим", "тим", "той", "вони", "вона", "або", "при", "для", "про",
    "від", "під", "над", "якщо", "тощо", "разом", "цього", "який", "яких", "яка", "його",
    "було", "щодо", "також", "тому", "після", "перед", "через", "може", "мають", "були",
    "цьому", "цих", "інших", "тобто", "вище", "відповідно", "україни", "року", "закону",
    "законом", "пункту", "пункт", "статті", "частини", "частині", "абзацу", "предмета",
}


def features() -> FeatureUnion:
    return FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
    ])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", type=int, default=14)
    ap.add_argument("--C", type=float, default=4.0)
    a = ap.parse_args()

    train = pd.read_csv(require(HERE / "train_redacted.csv"), dtype=str)
    train = train[train["finding_redacted"].fillna("").str.len() > 200].copy()
    train["labels"] = train["code_list"].fillna("").str.split("|").map(
        lambda ls: [c for c in ls if c])
    counts = pd.Series([c for ls in train["labels"] for c in ls]).value_counts()
    keep = sorted(counts[counts >= MIN_EXAMPLES].index)
    train["labels"] = train["labels"].map(lambda ls: [c for c in ls if c in keep])
    train = train[train["labels"].map(len) > 0].reset_index(drop=True)

    target = pd.read_csv(require(HERE / "target_redacted.csv"), dtype=str)
    target = target[target["finding_redacted"].fillna("").str.len() > 200].reset_index(drop=True)
    print(f"train  {len(train):,} labelled pre-break conclusions, {len(keep)} codes")
    print(f"target {len(target):,} post-break conclusions with a violation and no code")

    # ------------------------------------------------------------ Part A
    print("\n=== Part A: recovering the codes ===")
    mlb = MultiLabelBinarizer(classes=keep)
    Y = mlb.fit_transform(train["labels"])
    vec = features()
    Xtr = vec.fit_transform(train["finding_redacted"].values)
    Xte = vec.transform(target["finding_redacted"].values)
    print(f"  features: {Xtr.shape[1]:,}")
    clf = OneVsRestClassifier(
        LogisticRegression(C=a.C, max_iter=3000, class_weight="balanced"), n_jobs=1)
    clf.fit(Xtr, Y)
    P = clf.predict(Xte)
    prob = clf.predict_proba(Xte)

    target["pred_codes"] = ["|".join(c for c, f in zip(keep, row) if f) for row in P]
    target["n_codes"] = P.sum(axis=1)
    target["max_prob"] = prob.max(axis=1).round(3)
    target.drop(columns=["finding", "finding_redacted"]).to_csv(
        HERE / "recovered_labels.csv", index=False, encoding="utf-8")

    pre = pd.Series([c for ls in train["labels"] for c in ls]).value_counts()
    post = pd.Series([c for c in "|".join(target["pred_codes"]).split("|") if c]).value_counts()
    pre_sh = (pre / len(train) * 100)
    post_sh = (post / len(target) * 100)

    print(f"\n  {'code':<42}{'pre-break %':>13}{'recovered %':>13}{'change pp':>11}")
    comp = []
    for c in keep:
        a_, b_ = pre_sh.get(c, 0.0), post_sh.get(c, 0.0)
        print(f"  {c:<42}{a_:>12.1f}%{b_:>12.1f}%{b_ - a_:>+11.1f}")
        comp.append({"code": c, "pre_pct": a_, "post_pct": b_, "delta_pp": b_ - a_})
    pd.DataFrame(comp).to_csv(HERE / "distribution_shift.csv", index=False)

    none = int((target["n_codes"] == 0).sum())
    print(f"\n  documents given at least one code : {len(target) - none:,} "
          f"({(len(target) - none) / len(target) * 100:.1f}%)")
    print(f"  documents the model could not code: {none:,} "
          f"({none / len(target) * 100:.1f}%)")
    print(f"  mean codes per coded document     : "
          f"{target.loc[target['n_codes'] > 0, 'n_codes'].mean():.2f} "
          f"(pre-break actual {train['labels'].map(len).mean():.2f})")
    from scipy import stats
    common = [c for c in keep if pre_sh.get(c, 0) >= 1.0]
    rho, p = stats.spearmanr([pre_sh.get(c, 0) for c in common],
                             [post_sh.get(c, 0) for c in common])
    print(f"  rank correlation of the two distributions over the {len(common)} common codes: "
          f"{rho:+.3f} (p = {p:.4f})")

    # ------------------------------------------------------------ Part B
    print(f"\n=== Part B: inductive topics in the post-break text ({a.topics}) ===")
    tv = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=10, max_df=0.5,
                         max_features=40000, sublinear_tf=True,
                         stop_words=sorted(UA_STOP))
    Xd = tv.fit_transform(target["finding_redacted"].values)
    nmf = NMF(n_components=a.topics, random_state=0, init="nndsvda", max_iter=400)
    W = nmf.fit_transform(Xd)
    vocab = np.array(tv.get_feature_names_out())
    assign = W.argmax(axis=1)

    rows = []
    print(f"  {'topic':>6}{'docs':>7}{'share':>8}  top terms / dominant recovered code")
    for k in range(a.topics):
        idx = np.where(assign == k)[0]
        terms = vocab[np.argsort(-nmf.components_[k])[:10]]
        codes_here = pd.Series(
            [c for s in target.iloc[idx]["pred_codes"] for c in s.split("|") if c]
        ).value_counts()
        top_code = codes_here.index[0] if len(codes_here) else "(none)"
        share_top = codes_here.iloc[0] / max(1, len(idx)) if len(codes_here) else 0.0
        print(f"  {k:>6}{len(idx):>7,}{len(idx) / len(target) * 100:>7.1f}%  "
              f"{', '.join(terms[:6])}")
        print(f"  {'':>6}{'':>7}{'':>8}  -> {top_code} on {share_top * 100:.0f}% of them")
        rows.append({"topic": k, "n_docs": int(len(idx)),
                     "share": len(idx) / len(target),
                     "top_terms": ", ".join(terms),
                     "dominant_code": top_code, "dominant_code_share": share_top})
    td = pd.DataFrame(rows)
    td.to_csv(HERE / "inductive_topics.csv", index=False, encoding="utf-8")

    orphan = td[td["dominant_code_share"] < 0.40]
    print(f"\n  topics with no official code covering 40% of their documents: {len(orphan)}")
    for _, r in orphan.iterrows():
        print(f"    topic {int(r['topic'])}: {r['n_docs']:,} docs, "
              f"best code {r['dominant_code']} at {r['dominant_code_share'] * 100:.0f}%")
    print("  Those are the candidates for conduct the 2018 dictionary has no word for.")
    print("  Naming them is the step that wants an LLM, and it is one call per topic.")

    print("\nwrote recovered_labels.csv, distribution_shift.csv, inductive_topics.csv")


if __name__ == "__main__":
    main()
