# P5-NLP — assessment of the existing text-screening prototype

**Date:** 2026-09-22 · **Source:** `Prozorro-Research-Project/prozorro prototype language/`
All figures below are `reproduced` from the module's own committed output files.

---

## 1. What exists

A two-generation study, not a sketch:

- **V1** — 7,000 tenders, metadata only (`outputs/`).
- **V2** — 100,000 tenders scaled screening, plus a 3,000-tender document-parsed subset
  (`outputs_v2/`), with a draft paper (`paper_v2.md`), a regression table, an I.b ablation,
  buyer-persistence analysis, six figures, and a citation verification log.
- `document_fetcher.py` — rate-limited (4 req/s), exponential backoff, resumable cache.
  **0 download failures** across 2,104 documents.
- `data_loader.py` — pulls tender JSON from `gs://dozorro-data-gcs/prozorro-tenders/` by shelling
  out to `gsutil`.
- 1,558 `.doc`/`.docx` tender documents cached locally in `data_cache/documents/`.

## 2. Four of the five screens are degenerate at scale

From `outputs_v2/screen_stats_v2.csv`, n = 100,000:

| Screen | non-zero % | Diagnosis |
|---|---|---|
| `missing_equivalent_score` (I.b) | 20.62% | **The only usable distribution** |
| `vagueness_score` (I.c/V.b) | 97.70% | Fires on nearly everything |
| `cpv_mismatch_score` (VI.a) | 96.58% | Fires on nearly everything |
| `excessive_docs_score` (II.b) | 0.079% | Effectively never fires |
| `late_amendment_score` (II.d) | 0.004% | Effectively never fires |

**Correction to an earlier session note:** this was previously reported as "three of five," citing
the V1 7,000-tender run. At the 100K scale it is four of five — `cpv_mismatch` at 96.6% was missed.

Two of these have known, different causes, recorded in `CHANGELOG_V2.md`:

- **II.b is fixable and partly fixed.** On the document-parsed subset it activates from 0% to 7.7%.
  It is dormant in the 100K run only because that run is metadata-only. Parse documents and it works.
- **II.d is infeasible on this data source. `reproduced`.** *(Corrects an earlier note in this
  session that said the screen reads document text and could be cheaply fixed. It does not — it
  already reads `documents[].dateModified` against `tenderPeriod.endDate`, and the logic is sound.
  The failure is in the data.)*

  Measured over all 5,627 documents in `outputs_v2/doc_manifest.csv`:

      date_published present                       5,627 (100%)
      date_modified present                        5,627 (100%)
      date_modified == date_published exactly      5,522 (98.1%)
      modified more than 1h after publication          0 (0.0%)

  In this OCDS projection `dateModified` is effectively a copy of `datePublished`. The field
  carries no amendment information, so the screen's inputs contain no signal. **Not a threshold
  problem and not a bug — an infeasibility.** Detecting late amendments requires the native
  Prozorro API's revision/changelog array, or repeated snapshots of the same tender over time.
  This makes the §4 API check in `CLAUDE_CODE_PROMPT_ukraine_corruption.md` a precondition for the
  screen existing at all, rather than an optional improvement.

`vagueness` and `cpv_mismatch` need thresholding or a relative/z-scored formulation — an absolute
cutoff that 97% of documents clear is not a screen.

## 3. THE HEADLINE — the composite has no association with competition outcomes

From `outputs_v2/run_summary_v2.json`:

    NegativeBinomial regression, n_obs = 14,768
      composite_coef  0.0271
      composite_se    0.0479
      composite_pval  0.5719        <- not significant
    spearman_rho      0.0215
    spearman_p        0.0091        <- significant only because n = 100,000
    vi_a_top_decile_overlap  0.278

**The NLP risk composite does not predict bid counts.** The regression coefficient is a third of its
standard error. The Spearman correlation of 0.0215 is statistically detectable at n=100,000 and
substantively nil — a textbook large-N significance trap, and it must not be reported as evidence of
association.

This is a negative result, and under `CLAUDE_CODE_PROMPT` §1 a negative result is a first-class
deliverable. It is not a reason to abandon the direction. It is a reason to fix the measurement
before claiming anything, and §2 explains most of it: a composite averaging one working screen with
two that fire on ~97% of cases and two that never fire is mathematically dominated by noise.

## 4. The buyer-persistence result points at what the screens actually measure

    buyer_persistence: n_buyers 590
      corr_ib         0.551
      corr_composite  0.619
      corr_vague      0.514

Scores are strongly persistent **within buyer** while being unassociated with outcomes. The natural
reading: the screens are measuring **who wrote the document** — house style, boilerplate templates,
procurement-office drafting conventions — rather than whether a specification was tailored.

That is a real and interesting finding in its own right, and it is also a warning. A screen that
tracks buyer identity will flag the same offices forever regardless of conduct, which is precisely
the buyer-memorization failure mode flagged for the tender models. Any future model needs
buyer-disjoint evaluation, and any deployed score needs within-buyer normalization.

## 5. `temporal_n_post = 0`

`run_summary_v2.json` records `temporal_n_pre: 100000` and `temporal_n_post: 0`. The temporal
comparison has no post-period observations — the split is broken or the sample is entirely
pre-boundary. Any temporal claim in `paper_v2.md` rests on nothing.

## 6. THE BINDING GAP — the ground truth was never created

`outputs_v2/audit_sample_ib.csv` is a correctly designed annotation frame:

    75 rows: 50 positive_flag, 25 negative_control
    columns: tender_id, title, score_ib, total_brand_count, total_equiv_count,
             fired_patterns, matched_spans, human_label, notes

It carries **evidence spans** — each row records the matched pattern, the literal match, and the
surrounding context — which is exactly the right design.

**`human_label` is empty in all 75 rows. `notes` is empty in all 75 rows.**

Nobody annotated it. So there is no measurement of whether I.b's 20.6% flags are true positives,
and no basis for a precision estimate. Every downstream claim about the screens is therefore
unvalidated in the strict sense.

Inspection of the committed rows shows why this matters. One `positive_flag` fires on
`quoted_name` for «журавель» — a microphone stand described as "boom type," where the quoted word is
a **generic descriptor**, not a brand. Another fires `latin_multiword` on "KF 2500" in a plasterboard
line item. Both look like false positives on their face. If that rate holds, I.b's 20.6% is mostly
noise, which would independently explain the null result in §3.

**This is the single highest-value task available in the whole NLP line, it requires no new data,
no cloud access, and no code — and it is currently blocked only on someone who reads Ukrainian
spending a few hours.**

An annotation kit is now ready: `docs/annotation/ib_annotation_sheet.csv` (75 rows, shuffled with
seed 42 so flags and controls are interleaved, evidence spans included) and
`docs/annotation/IB_ANNOTATION_RUBRIC.md`.

## 6c. Measured effect of the v3 pattern fixes — smaller than expected. `reproduced`.

Applied the v3 filters to every recorded span in `outputs_v2/ib_pattern_detail.csv` (7,000
tenders). Source casing recovered from each span's `context`, since `match` is stored lowercased.

| Pattern | Spans kept | Dropped | Drop rate |
|---|---|---|---|
| `latin_multiword` | 1,378 | 829 | **37.6%** |
| `quoted_name` | 1,331 | 20 | 1.5% |
| `type_plus_word` | 118 | 0 | 0% |
| `brand_mark_uk` | 103 | 0 | 0% |
| all others | 118 | 0 | 0% |

Drop reasons: 829 "Latin token not brand-like", 13 "quoted term introduced by «типу»",
7 "quoted term in the generic list".

**Tender-level effect: flag rate 20.6% → 18.6%, a 9.4% reduction.**

This is an honest negative for the fix. The span-level rules remove 37.6% of Latin false positives,
but most flagged tenders carry several spans and need only one to survive, so the tender-level flag
rate barely moves. Two implications:

1. **The «типу» rule is linguistically correct but numerically small** — 13 spans in 7,000 tenders.
   It is worth keeping and it validates the mechanism, but it is not the main driver.
2. **`quoted_name` survives at 98.5% and is the remaining problem.** The pattern matches any quoted
   phrase of 3–30 word characters. Ukrainian tender text uses «» for company names
   (ТОВ «Ромашка»), product classes, emphasis, and standards — most of which are not brand
   requirements. Narrowing it further without labels would be guessing.

**So the pattern repairs do not rescue the screen, and the annotation is now more necessary, not
less.** Nothing here establishes whether the surviving 1,305 flags are correct; only labels can.

Caveat: this is an upper bound on what survives. v3 additionally requires a qualifier within 200
characters, which cannot be evaluated from stored spans, and re-derives mentions from full text
rather than filtering a fixed span list.

## 6a. Matt's own ablation already shows the screen is driven by its two crudest patterns

`outputs_v2/ib_ablation.csv`, baseline flag rate 20.57%:

| Pattern removed | Flag rate after | Share of flags unique to it |
|---|---|---|
| `latin_multiword` | 11.04% | **46.3%** |
| `quoted_name` | 13.70% | **33.4%** |
| `brand_mark_uk` | 20.06% | 2.5% |
| `type_plus_word` | 20.13% | 2.2% |
| `manufacturer_uk` | 20.21% | 1.7% |
| `model_uk`, `series_uk`, `brand_uk` | ~20.5% | ≤0.4% each |
| `trademark_uk` | 20.57% | **0.0%** |

Two crude patterns drive ~80% of all flags. `trademark_uk` — the regex for «торгова марка», the
literal legal term the screen exists to detect — contributes **exactly nothing**.

## 6b. Root cause of `latin_multiword`: a case-folding bug. `reproduced`.

`screen_missing_equivalent` lowercases the text, then applies
`\b[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,2}\b` with `re.IGNORECASE`. Under those two conditions the
pattern matches **any Latin-script word of two or more characters**. Verified directly:

| Input | "Brand" hits |
|---|---|
| `кабель 2 mm, потужність 20 W, роз'єм USB` | `['mm', 'usb']` |
| `specification page 1 of 3 see annex` | `['specification page', 'of', 'see annex']` |
| `принтер HP LaserJet Pro` | `['hp laserjet pro']` |
| `стільці дерев'яні, колір чорний` | `[]` |

The screen is, in practice, measuring whether a document contains Latin characters — which tracks
imported goods, technical products, units, and standards references. Combined with the scoring
formula, which subtracts a document-wide qualifier count from a document-wide brand count with no
positional association, this explains both the 0.962 mean on document text and the null association
with outcomes in §3.

## 7. What is NOT blocked

- Document fetching needs **no authentication**. `document_fetcher.py` pulls from the public
  `documents[].url` field with 0 recorded failures.
- 1,558 documents are already cached on disk.
- All output CSVs are committed, so the degenerate-screen and buyer-persistence analyses can be
  redone locally right now.

## 8. What IS blocked

- **New tender JSON at scale** needs `gsutil` plus read credentials on `gs://dozorro-data-gcs/`.
- **Reproducing the pipeline** needs the environment it ran in. The README invokes
  `../prozorro-v6_50Charts/.venv/bin/python` — a POSIX path. This ran on Linux or macOS, not on
  Windows, so a straight local re-run will not work without either WSL, a cloud VM, or a rebuilt
  environment.
- **Annotation** needs a Ukrainian reader and an agreed rubric.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
