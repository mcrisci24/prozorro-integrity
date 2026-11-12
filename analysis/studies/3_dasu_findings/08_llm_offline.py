# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Stage 8: run the LLM steps with no API key, using the assistant in this session as the model.

Why this exists. Stage 3 needs a hosted model and both hosted routes are shut: the
OpenAI key on this machine returns 429 insufficient_quota, and Google AI Studio refuses
to issue a Gemini key to an .edu Workspace account. Neither is a research problem, they
are billing and tenancy problems, and the project should not stall on them.

The work does not actually need a hosted endpoint. It needs a model to read Ukrainian
text and return structured labels. An assistant already reading this repo can do that,
so this stage turns the LLM step into a file exchange:

    export  ->  writes a self-contained prompt file plus a machine-readable manifest
    (a model reads the prompt file and writes an answers file)
    ingest  ->  validates the answers against the manifest and scores them

Two tasks.

`topics` is the professor's "have the LLM come up with categories" directive. Stage 5
found 14 inductive NMF topics and their distinctive Ukrainian terms, but a term list is
not a category. This exports the terms plus representative excerpts and asks for an
English name, a definition, and a judgement on whether the 2018 official dictionary
already covers it.

`validate` is the honesty check on stage 3. It samples the temporal holdout, where
DASU's own codes exist, hides them, and asks for labels. Ingest scores the answers
against the gold codes AND against what the TF-IDF baseline predicted on the exact same
documents, so the comparison is like for like. The baseline predictions are computed at
export time and stored in the manifest, which stops anyone from moving the goalposts
after seeing the LLM output.

Two limits to state in any write-up. The LLM sees an excerpt (default 4,000 characters)
while the baseline sees the whole finding, which biases against the LLM. And the sample
is small, so a difference under roughly five points of micro F1 is noise.

Local, offline, no network. Inputs from stages 1, 2 and 5.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, REF, require  # noqa: E402


import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = DASU
EXCHANGE = HERE / "llm_exchange"
MIN_EXAMPLES = 5
NL = "\n"


def _import_stage5():
    """Load 05_label_and_discover.py, whose name is not a legal Python identifier."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "stage5", HERE / "05_label_and_discover.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _features():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import FeatureUnion
    return FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3,
                                 max_features=60000, sublinear_tf=True)),
    ])


# Every conclusion opens with the same recital: "Предметом аналізу були питання ... Під час
# моніторингу проаналізовано ...", a list of the questions examined and the files read. It is
# near-identical across all 76,000 documents and says nothing about what was found. Taking the
# first N characters therefore shows a model the one part of the text that carries no signal.
# The operative passage starts where the auditor states the breach, so anchor the window on the
# first violation marker and fall back to the tail, which is never the recital.
VIOLATION_MARKERS = ("порушен", "не відповіда", "всупереч", "не оприлюднив",
                     "не відхилив", "неправомірн", "установлено порушення")


def operative_excerpt(text: str, chars: int, lead: int = 200) -> str:
    """Return the passage where the finding is stated, not the recital that precedes it."""
    flat = " ".join(str(text).split())
    low = flat.lower()
    hits = [low.find(m) for m in VIOLATION_MARKERS]
    hits = [h for h in hits if h >= 0]
    if hits:
        start = max(0, min(hits) - lead)
    else:
        start = max(0, len(flat) - chars)
    return flat[start:start + chars]


def _load_train() -> pd.DataFrame:
    tr = pd.read_csv(require(HERE / "train_redacted.csv"), dtype=str)
    tr = tr[tr["finding_redacted"].fillna("").str.len() > 200].copy()
    tr["conclusion_date"] = pd.to_datetime(tr["conclusion_date"], errors="coerce")
    tr["labels"] = tr["code_list"].fillna("").str.split("|").map(
        lambda ls: [c for c in ls if c])
    return tr


# --------------------------------------------------------------------------- topics
def export_topics(n_examples: int, chars: int) -> None:
    topics = pd.read_csv(HERE / "inductive_topics.csv")
    target = pd.read_csv(require(HERE / "target_redacted.csv"), dtype=str)
    target = target[target["finding_redacted"].fillna("").str.len() > 200].reset_index(drop=True)

    # Reproduce the stage-5 NMF assignment so each excerpt belongs to the right topic. The
    # stop-word list is not cosmetic: dropping it changes the vocabulary, which changes the
    # factorisation, which silently renumbers the components. Topic k here would then be a
    # different topic from topic k in inductive_topics.csv, and every term list on this page
    # would describe the wrong excerpts. Import it from stage 5 rather than copying it.
    from sklearn.decomposition import NMF
    from sklearn.feature_extraction.text import TfidfVectorizer
    stage5 = _import_stage5()
    tv = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=10, max_df=0.5,
                         max_features=40000, sublinear_tf=True,
                         stop_words=sorted(stage5.UA_STOP))
    X = tv.fit_transform(target["finding_redacted"].values)
    nmf = NMF(n_components=len(topics), random_state=0, init="nndsvda", max_iter=400)
    W = nmf.fit_transform(X)
    assign = W.argmax(axis=1)
    strength = W.max(axis=1)

    lines = ["# Task: name and define 14 inductive categories", "",
             "Below are 14 topics that an NMF model found in 10,736 Ukrainian state-audit",
             "conclusions written after DASU stopped recording its official violation codes",
             "in October 2024. For each topic you get its distinctive Ukrainian terms, the",
             "official 2018 code that best matches it (and how much of the topic that code",
             "covers), and the most representative excerpts.", "",
             "For each topic return one JSON object with these fields:",
             "  topic            integer, as given",
             "  name_en          2 to 5 word English category name",
             "  definition_en    one or two sentences, what conduct this topic is about",
             "  legal_basis      the Ukrainian law, resolution or article the topic turns on,",
             '                   or "" if none is identifiable',
             "  covered_by_code  true if the official 2018 dictionary already has a code for",
             "                   this conduct, false if it does not",
             "  covered_reason   one sentence justifying covered_by_code",
             "  is_corruption_relevant  true if this conduct could plausibly conceal or enable",
             "                   favouritism, false if it is a procedural or formatting defect",
             "",
             "Write the 14 objects as a JSON array to:",
             "  " + (EXCHANGE / "topics_answers.json").as_posix(), "", "---", ""]

    manifest = []
    for _, t in topics.iterrows():
        k = int(t["topic"])
        idx = np.where(assign == k)[0]
        order = idx[np.argsort(-strength[idx])][:n_examples]
        lines += [f"## Topic {k}",
                  f"documents: {int(t['n_docs']):,} ({t['share'] * 100:.1f}% of the corpus)",
                  f"best official code: {t['dominant_code']} covering "
                  f"{t['dominant_code_share'] * 100:.0f}% of its documents",
                  f"distinctive terms: {t['top_terms']}", "", "representative excerpts:"]
        for j, i in enumerate(order, 1):
            txt = operative_excerpt(target.iloc[i]["finding_redacted"], chars)
            lines += ["", f"### excerpt {k}.{j}", txt]
        lines.append("")
        manifest.append({"topic": k, "n_docs": int(t["n_docs"]),
                         "dominant_code": t["dominant_code"],
                         "dominant_code_share": float(t["dominant_code_share"])})

    EXCHANGE.mkdir(exist_ok=True)
    body = NL.join(lines)
    (EXCHANGE / "topics_prompt.md").write_text(body, encoding="utf-8")
    (EXCHANGE / "topics_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote topics_prompt.md ({len(body):,} chars, {len(topics)} topics, "
          f"{n_examples} excerpts each at {chars} chars)")
    print("wrote topics_manifest.json")
    print("Next: a model reads topics_prompt.md and writes topics_answers.json, "
          "then run: 08_llm_offline.py ingest --task topics")


def ingest_topics() -> None:
    man = {t["topic"]: t for t in json.loads(
        (EXCHANGE / "topics_manifest.json").read_text(encoding="utf-8"))}
    ans = json.loads((EXCHANGE / "topics_answers.json").read_text(encoding="utf-8"))
    need = {"topic", "name_en", "definition_en", "legal_basis", "covered_by_code",
            "covered_reason", "favouritism_proximity", "is_corruption_relevant"}
    proximities = {"direct", "indirect", "formal"}
    rows, seen = [], set()
    for a in ans:
        missing = need - set(a)
        if missing:
            sys.exit(f"topic {a.get('topic')} missing fields: {sorted(missing)}")
        if a["topic"] not in man:
            sys.exit(f"unknown topic {a['topic']}")
        if a["favouritism_proximity"] not in proximities:
            sys.exit(f"topic {a['topic']}: favouritism_proximity must be one of "
                     f"{sorted(proximities)}, got {a['favouritism_proximity']!r}")
        if (a["favouritism_proximity"] == "formal") == bool(a["is_corruption_relevant"]):
            sys.exit(f"topic {a['topic']}: is_corruption_relevant contradicts "
                     f"favouritism_proximity")
        if a["topic"] in seen:
            sys.exit(f"topic {a['topic']} answered twice")
        seen.add(a["topic"])
        rows.append({**man[a["topic"]], **a})
    if seen != set(man):
        sys.exit(f"missing answers for topics {sorted(set(man) - seen)}")

    out = pd.DataFrame(rows).sort_values("n_docs", ascending=False)
    out.to_csv(HERE / "topic_catalog.csv", index=False, encoding="utf-8")
    total = int(out["n_docs"].sum())
    print(f"{len(out)} topics catalogued, {total:,} documents")

    print(f"{NL}  {'name':<40}{'docs':>7}{'share':>8}{'dom.code':>10}"
          f"{'covered':>9}{'proximity':>11}")
    for _, r in out.iterrows():
        print(f"  {r['name_en'][:38]:<40}{r['n_docs']:>7,}"
              f"{r['n_docs'] / total * 100:>7.1f}%{r['dominant_code_share'] * 100:>9.0f}%"
              f"{str(bool(r['covered_by_code'])):>9}{r['favouritism_proximity']:>11}")

    # Two different questions, two different answers. Reporting one number for both is how
    # a coverage claim gets overstated, so print them side by side and say which is which.
    orphan = out[out["dominant_code_share"] < 0.40]
    uncov = out[~out["covered_by_code"].astype(bool)]
    print(f"{NL}  COVERAGE, measured two ways. These are not the same test and they do not")
    print("  give the same answer. Quote whichever you mean, and say which.")
    print(f"{NL}  (a) reproducible: no official code reaches 40% of the topic's documents")
    print(f"      {len(orphan)} topics, {int(orphan['n_docs'].sum()):,} documents, "
          f"{orphan['n_docs'].sum() / total * 100:.1f}% of the corpus")
    for _, r in orphan.iterrows():
        print(f"        {r['name_en']} ({r['n_docs']:,}) at "
              f"{r['dominant_code_share'] * 100:.0f}%")
    print(f"{NL}  (b) judgement: no code's distinctive terms refer to this subject matter,")
    print("      so a stage-level code absorbs it without naming the mechanism")
    print(f"      {len(uncov)} topics, {int(uncov['n_docs'].sum()):,} documents, "
          f"{uncov['n_docs'].sum() / total * 100:.1f}% of the corpus")
    for _, r in uncov.iterrows():
        print(f"        {r['name_en']} ({r['n_docs']:,}) : "
              f"{r['legal_basis'] or 'no statute named'}")
    both = out[(~out["covered_by_code"].astype(bool)) & (out["dominant_code_share"] < 0.40)]
    print(f"{NL}      topics failing both tests: {len(both)} "
          f"({', '.join(both['name_en']) or 'none'})")

    print(f"{NL}  PROXIMITY TO FAVOURITISM")
    for lab, desc in [("direct", "the violation determines who wins or what they are paid"),
                      ("indirect", "it obscures the record that oversight would rely on"),
                      ("formal", "neither; a procedural or formatting defect")]:
        g = out[out["favouritism_proximity"] == lab]
        print(f"    {lab:<10}{len(g):>3} topics{int(g['n_docs'].sum()):>8,} docs"
              f"{g['n_docs'].sum() / total * 100:>7.1f}%   {desc}")

    print(f"{NL}wrote topic_catalog.csv")


# ------------------------------------------------------------------------- validate
def export_validate(n: int, chars: int, seed: int) -> None:
    meta = json.loads((HERE / "baseline_meta.json").read_text())
    cut = pd.Timestamp(meta["cut"])
    tr = _load_train()
    counts = pd.Series([c for ls in tr["labels"] for c in ls]).value_counts()
    keep = sorted(counts[counts >= MIN_EXAMPLES].index)
    tr["labels"] = tr["labels"].map(lambda ls: [c for c in ls if c in keep])
    tr = tr[tr["labels"].map(len) > 0]

    fit = tr[tr["conclusion_date"] < cut]
    hold = tr[tr["conclusion_date"] >= cut]
    print(f"baseline fit {len(fit):,} docs, holdout {len(hold):,} docs, "
          f"{len(keep)} codes [cut {meta['cut']}]")
    samp = hold.sample(n=min(n, len(hold)), random_state=seed).reset_index(drop=True)

    from sklearn.linear_model import LogisticRegression
    from sklearn.multiclass import OneVsRestClassifier
    from sklearn.preprocessing import MultiLabelBinarizer
    mlb = MultiLabelBinarizer(classes=keep)
    Y = mlb.fit_transform(fit["labels"])
    vec = _features()
    Xf = vec.fit_transform(fit["finding_redacted"].values)
    Xs = vec.transform(samp["finding_redacted"].values)
    clf = OneVsRestClassifier(LogisticRegression(C=4.0, max_iter=3000,
                                                 class_weight="balanced"), n_jobs=1)
    clf.fit(Xf, Y)
    P = clf.predict(Xs)
    base_pred = ["|".join(c for c, f in zip(keep, row) if f) for row in P]

    cb = json.loads((HERE / "codebook.json").read_text(encoding="utf-8"))
    lines = [f"# Task: assign DASU violation codes to {len(samp)} audit conclusions", "",
             "Each document below is the finding section of a Ukrainian state-audit",
             "conclusion. DASU recorded one or more violation codes for each of them; the",
             "codes are hidden from you. Assign the codes you think DASU recorded.", "",
             # Quote the TRAINING mean, never the sample's own. The sample's mean is
             # computed from the gold labels being withheld, so putting it in the prompt
             # leaks the answer key's shape into the question.
             f"Rules. Multi-label. Labelled conclusions before the cut carry "
             f"{sum(len(l) for l in fit['labels']) / len(fit):.2f} codes each on average.",
             "Use only the codes in the codebook below and return at least one per document.",
             "There is no catch-all: `other` is deliberately not in the list, because stage 1",
             "keeps it in a separate column and the model is never trained on it. If nothing",
             "fits well, give the closest code rather than no code.", "",
             "## Codebook", "",
             "Each code is followed by the number of labelled examples and the Ukrainian",
             "terms that are statistically most distinctive of it (log-odds against the",
             "rest of the corpus). The terms are derived from the data, not from the code",
             "name, so trust them over the English reading of the name.", ""]
    for code in keep:
        info = cb.get(code, {})
        lines.append(f"- **{code}** (n={info.get('n_docs', 0):,}): "
                     f"{', '.join(info.get('terms', [])[:14])}")
    lines += ["", "## Output", "",
              "Write a JSON array to:",
              "  " + (EXCHANGE / "validate_answers.json").as_posix(), "",
              "One object per document:",
              '  {"doc": 1, "codes": ["corruptionAwarded"], "why_en": "one short sentence"}',
              "", "---", ""]

    manifest = []
    for i, r in samp.iterrows():
        txt = operative_excerpt(r["finding_redacted"], chars)
        lines += [f"## Document {i + 1}", f"date: {r['conclusion_date'].date()}", "", txt, ""]
        manifest.append({"doc": int(i) + 1, "monitoring_id": r["monitoring_id"],
                         "gold": sorted(r["labels"]), "baseline": base_pred[i],
                         "chars_full": int(len(str(r["finding_redacted"]))),
                         "chars_shown": len(txt)})

    EXCHANGE.mkdir(exist_ok=True)
    body = NL.join(lines)
    (EXCHANGE / "validate_prompt.md").write_text(body, encoding="utf-8")
    (EXCHANGE / "validate_manifest.json").write_text(
        json.dumps({"codes": keep, "cut": meta["cut"], "seed": seed, "chars": chars,
                    "docs": manifest}, ensure_ascii=False, indent=1), encoding="utf-8")
    shown = float(np.mean([m["chars_shown"] / m["chars_full"] for m in manifest]))
    print(f"wrote validate_prompt.md ({len(body):,} chars, {len(manifest)} docs, "
          f"showing {shown * 100:.0f}% of each finding on average)")
    print("Next: a model reads validate_prompt.md and writes validate_answers.json, "
          "then run: 08_llm_offline.py ingest --task validate")


def _prf(pred: list, gold: list, codes: list) -> dict:
    tp = sum(len(p & g) for p, g in zip(pred, gold))
    fp = sum(len(p - g) for p, g in zip(pred, gold))
    fn = sum(len(g - p) for p, g in zip(pred, gold))
    mp = tp / (tp + fp) if tp + fp else 0.0
    mr = tp / (tp + fn) if tp + fn else 0.0
    micro = 2 * mp * mr / (mp + mr) if mp + mr else 0.0
    f1s = []
    for c in codes:
        t = sum(1 for p, g in zip(pred, gold) if c in p and c in g)
        f = sum(1 for p, g in zip(pred, gold) if c in p and c not in g)
        n = sum(1 for p, g in zip(pred, gold) if c not in p and c in g)
        if t + n == 0:
            continue
        pr = t / (t + f) if t + f else 0.0
        rc = t / (t + n) if t + n else 0.0
        f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return {"micro_f1": micro, "macro_f1": float(np.mean(f1s)) if f1s else 0.0,
            "precision": mp, "recall": mr,
            "exact": float(np.mean([p == g for p, g in zip(pred, gold)])),
            "any": float(np.mean([bool(p & g) for p, g in zip(pred, gold)])),
            "codes_scored": len(f1s),
            "mean_labels": float(np.mean([len(p) for p in pred]))}


def ingest_validate() -> None:
    man = json.loads((EXCHANGE / "validate_manifest.json").read_text(encoding="utf-8"))
    ans = json.loads((EXCHANGE / "validate_answers.json").read_text(encoding="utf-8"))
    codes = set(man["codes"])
    by_doc, bad = {}, []
    for a in ans:
        unknown = [c for c in a.get("codes", []) if c not in codes]
        if unknown:
            bad.append((a.get("doc"), unknown))
        by_doc[int(a["doc"])] = set(c for c in a.get("codes", []) if c in codes)
    missing = [d["doc"] for d in man["docs"] if d["doc"] not in by_doc]
    if missing:
        sys.exit(f"no answer for documents: {missing[:20]}")
    if bad:
        print(f"warning: {len(bad)} documents proposed codes outside the dictionary, dropped")
        for d, u in bad[:5]:
            print(f"    doc {d}: {u}")
    # A document left with nothing after filtering scores as a miss, which would read as the
    # model failing when in fact the prompt offered a code the manifest does not allow. Fail
    # loudly instead of quietly charging it to the model.
    empty = [d for d, cs in by_doc.items() if not cs]
    if empty:
        sys.exit(f"{len(empty)} documents have no valid code after filtering: {empty[:20]}. "
                 f"Every prediction must use a code from the manifest's list of "
                 f"{len(codes)}.")

    gold = [set(d["gold"]) for d in man["docs"]]
    llm = [by_doc[d["doc"]] for d in man["docs"]]
    base = [set(c for c in d["baseline"].split("|") if c) for d in man["docs"]]
    order = sorted(codes)
    L, B = _prf(llm, gold, order), _prf(base, gold, order)

    print(f"scored {len(gold)} holdout documents (cut {man['cut']}, seed {man['seed']}, "
          f"{man['chars']} chars shown to the LLM)")
    print(f"{NL}  {'metric':<22}{'LLM':>10}{'TF-IDF baseline':>18}{'diff':>9}")
    for k, lab in [("micro_f1", "micro F1"), ("macro_f1", "macro F1"),
                   ("precision", "precision"), ("recall", "recall"),
                   ("exact", "exact label set"), ("any", "at least one right"),
                   ("mean_labels", "labels per doc")]:
        print(f"  {lab:<22}{L[k]:>10.3f}{B[k]:>18.3f}{L[k] - B[k]:>+9.3f}")
    print(f"  {'gold labels per doc':<22}{np.mean([len(g) for g in gold]):>10.3f}")

    agree = float(np.mean([bool(l & b) for l, b in zip(llm, base)]))
    print(f"{NL}  LLM and baseline overlap on at least one code: {agree:.1%}")
    d = L["micro_f1"] - B["micro_f1"]
    verdict = ("the LLM is better" if d > 0.05 else
               "the baseline is better" if d < -0.05 else
               "no usable difference at this sample size")
    print(f"  verdict at n={len(gold)}: {verdict} (micro F1 gap {d:+.3f}; "
          f"treat anything under 0.05 as noise)")

    rows = [{"doc": m["doc"], "monitoring_id": m["monitoring_id"],
             "gold": "|".join(sorted(g)), "llm": "|".join(sorted(l)),
             "baseline": "|".join(sorted(b)),
             "llm_hit": bool(l & g), "baseline_hit": bool(b & g)}
            for m, g, l, b in zip(man["docs"], gold, llm, base)]
    pd.DataFrame(rows).to_csv(HERE / "llm_validation.csv", index=False, encoding="utf-8")
    with open(HERE / "llm_validation_scores.json", "w") as fh:
        json.dump({"n": len(gold), "llm": L, "baseline": B, "agree_any": agree}, fh, indent=1)
    print(f"{NL}wrote llm_validation.csv, llm_validation_scores.json")


def main() -> None:
    ap = argparse.ArgumentParser(description="offline LLM exchange for stages 3 and 5")
    ap.add_argument("action", choices=["export", "ingest"])
    ap.add_argument("--task", choices=["topics", "validate"], required=True)
    ap.add_argument("--n", type=int, default=60, help="documents to sample for validate")
    ap.add_argument("--examples", type=int, default=3, help="excerpts per topic")
    ap.add_argument("--chars", type=int, default=4000, help="excerpt length")
    ap.add_argument("--seed", type=int, default=20261014)
    a = ap.parse_args()
    if a.action == "export" and a.task == "topics":
        export_topics(a.examples, min(a.chars, 1600))
    elif a.action == "ingest" and a.task == "topics":
        ingest_topics()
    elif a.action == "export":
        export_validate(a.n, a.chars, a.seed)
    else:
        ingest_validate()


if __name__ == "__main__":
    main()
