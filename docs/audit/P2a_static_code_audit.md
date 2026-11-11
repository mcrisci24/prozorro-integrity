# P2a — static code audit of the published pipeline

**Date:** 2026-09-22 · **Status:** partial P2 gate. Static reading only. No test suite has been run
and no warehouse query has been executed, so every finding below is `inspected`, not `reproduced`.

**Source.** `prozorro-Distributed-Data/platinum-v3-logistic-regression/run_pipeline.py`, described in
its own comments as using splits and features **"identical to v2"** — v2 being the run that produced
Figures 7 and 12 of the manuscript. If that comment is accurate, these findings apply to the
headline results. Confirming it requires `platinum-v2/platinum_pipeline_v2.ipynb` and the private
repo.

Declared configuration:

    TARGET           = "SIGNAL_IS_SINGLE_BIDDER"
    DATE_COL         = "DATE_CREATED"
    REGIME_BOUNDARY  = "2022-10-12"
    source table     = PROZORRO.PLATINUM.SAMPLE_10PCT

---

## 1. BLOCKER — the pooled model is trained on its own peacetime test set.

```
pooled_train_mask = make_split_mask(dates, "2016-01-01", "2024-12-31")
pooled_test_peace = make_split_mask(dates, "2022-04-01", "2022-10-11")
```

April–October 2022 lies entirely inside January 2016 – December 2024. No exclusion is applied
anywhere between the mask definition and `datasets["pooled"]["train"]`. **Every row in
`pooled/test_peacetime` is also in `pooled/train`.**

The manuscript states the pooled model is trained "through 2024 excluding held-out pre-boundary test
rows." The code does not perform that exclusion.

**Consequence.** `pooled → test peacetime` AUC **0.870** — the single highest number in the paper,
the one Figure 12 uses to argue the pooled model is strongest — is an **in-sample** measurement. It
is not evidence of generalization. Any claim resting on it, including the pooled-model superiority
narrative, is unsupported until the model is retrained with the test window excluded.

This also explains the anomaly that pooled-on-peacetime (0.870) exceeds native peacetime (0.783) by
a wide margin. A pooled model should not beat a regime-specific model on that regime's own data by
0.087 AUC. It does so here because it has memorized those rows.

**Required action:** stop before retraining anything else. Re-run pooled with
`pooled_train_mask &= ~pooled_test_peace` and report the delta. That number is the correction.

## 2. BLOCKER — post-publication features in a list named `PRE_TENDER_FEATURES`.

Three entries cannot be known at tender publication:

| Feature | Why it is not available at publication |
|---|---|
| `SIGNAL_TENDER_MODIFICATIONS_COUNT` | Counts amendments made *after* publication |
| `FLAG_LATE_MODIFICATION` | A late modification is by definition a later event |
| `SIGNAL_DOCS_COUNT` | Documents are added throughout the tender period |

`FLAG_MISSING_TENDER_DOCUMENTATION` is likely in the same class, depending on when it is evaluated.

These are not historical-aggregate leaks of the kind the leakage probe was designed to catch; they
are direct time-travel in the feature vector, visible by reading the list. A tender that gets
amended repeatedly and has many documents is plausibly a tender that ran into trouble — which
correlates with the outcome through the future, not through anything knowable at publication.

**Required action:** classify every one of the 34 features by earliest-observable time against
source-event time (the P2 feature inventory), then retrain without the post-publication set and
report the AUC delta. If the drop is small, the paper survives with a corrected feature list. If it
is large, the headline numbers change.

## 3. The regime boundary in code is 2022-10-12, not 2022-10-19.

`REGIME_BOUNDARY = "2022-10-12"`, with wartime training starting 2022-10-12 and peacetime testing
ending 2022-10-11.

Resolution 1178 was *adopted* on 12 October 2022 and *entered into force* on 19 October 2022. The
code splits on adoption; the manuscript describes the boundary as 19 October. Seven days of tenders
sit on the wrong side of the split relative to the stated design.

This is small in effect and completely explicable — but it must be stated, and the legal dates must
be verified against primary sources rather than restated from the manuscript. It also resolves the
`regime_boundary = 2022-10-12` column observed in all three `metrics.csv` registers.

It does **not** explain the 15.5/84.5 vs 45.8/54.2 split discrepancy in
`P1a_artifact_reconciliation.md` §3. That remains open and needs the v2 notebook.

## 4. Two different "peacetime test" populations inside one run.

```
SPLITS["peacetime"]["test"] = ("2022-07-01", "2022-10-11")   ->  N = 8,544
pooled_test_peace           = ("2022-04-01", "2022-10-11")   ->  N = 10,042
```

The native peacetime model is evaluated on July–October; the pooled model is evaluated on
April–October. **These are not the same test set, and the paper compares their metrics directly.**
Three extra months of tenders, spanning a different phase of the war, are in one and not the other.

This mechanically explains the `platinum-v3` denominator mismatch flagged in
`P1a_artifact_reconciliation.md` §8, and it is the same defect class as Table 7's N=35,842 exceeding
the stated wartime test N=34,748.

Note that Figure 7's peacetime panel sums to **10,042** — the April–October window — while the
manuscript states the peacetime test window is July–October. The figure and the prose describe
different populations.

## 5. The logistic-regression baseline is still mis-specified.

```python
categories = sorted(X_tr[col].dropna().unique())
cat_map = {c: i for i, c in enumerate(categories)}
```

Categoricals — including `PROCURER_REGION` and `PROCUREMENT_METHOD_TYPE` — are mapped to
**alphabetically ordered integers**, then `StandardScaler`-ed and fed to a linear model. This imposes
a false ordering and a false metric: it asserts that region 7 sits between region 6 and region 8 and
is equidistant from both.

Commit `de3ad1e` ("proper label encoding") fixed the train/test *mapping consistency* — the map is
now built on train and applied to the others, which is correct and is why AUC moved from ~0.55 to
~0.73. It did not replace ordinal encoding with one-hot.

**So "LightGBM substantially outperforms logistic regression" remains an unfair comparison**, and
for a second independent reason (§6). Trees are invariant to monotone recodings of an ordinal
integer; a linear model is not. The gap measures encoding, not linearity.

Handled correctly elsewhere: the scaler is fit on train only, and unknown test categories map to
NaN then to the −1 sentinel. Numeric NaNs are filled with 0 rather than a train median, which is
crude but disclosed.

## 6. Features are dropped silently, and the two models do not use the same set.

```python
available = [c for c in PRE_TENDER_FEATURES if c in sample_df.columns]
missing = set(PRE_TENDER_FEATURES) - set(available)
if missing:
    print(f"  WARNING: Missing features (will skip): {missing}")
PRE_TENDER_FEATURES = available
...
results_df["n_features"] = len(PRE_TENDER_FEATURES)
```

The declared list has **34** features. `n_features` is recorded *after* the reassignment, so the
register reports what survived, not what was intended — a run that silently loses features still
produces a register that looks intentional.

Observed: `platinum-v2` recorded `n_features = 34`; both `platinum-v3` runs recorded **27**. Same
declared list, same source table, **seven features missing** in v3 with nothing but a stdout warning.

**Consequence:** the LightGBM-vs-LR comparison is 34 features against 27. Combined with §5, the
baseline is disadvantaged twice over.

**Required action:** make missing columns a hard failure, and record both `n_declared` and
`n_used` in every register.

## 7. Regime indicator features contaminate the transfer evaluation.

`FLAG_IS_WARTIME_REGIME` and `FLAG_IS_WARTIME_SIMPLIFIED` are in the feature list, and the pooled
model additionally receives an explicit `_IS_WARTIME` column.

In the **transfer** evaluation this is destructive. A peacetime-trained model sees
`FLAG_IS_WARTIME_REGIME = 0` in every training row, learns whatever coefficient that implies, and is
then evaluated on wartime rows where the feature is 1 — a value it has never observed, for a
linear model with a fitted coefficient and a scaler calibrated on a constant.

This is a strong candidate explanation for the **below-chance** transfer AUCs of **0.3788**
(sampled) and **0.3768** (full) recorded in both `platinum-v3` registers. Below-chance is not weak
generalization; it is systematic inversion, and a train-constant/test-flipped feature with a
non-zero coefficient produces exactly that.

**Required action:** drop regime indicators from all transfer evaluations, re-run, and check whether
AUC returns above 0.5. This is cheap and it is the first thing to try.

For the pooled model the issue is different but also material: a pooled model handed the regime
label is not a regime-agnostic model, and its performance cannot be read as evidence that a single
model generalizes across regimes.

## 8. `pooled_test_war` extends into the future.

```
pooled_test_war = ("2025-07-01", "2026-12-31")
wartime test    = ("2025-07-01", "2026-12-31")
```

Today is 2026-09-22. The window runs three months past the present, and tenders published in recent
months have not resolved — their bidder counts are immature. If an unresolved tender's bidder count
is null and the target coerces null to 0 or to "not single bidder", the test set is polluted with
labels that are not yet true.

The manuscript states 2026 was excluded from the splits. This code includes it.

**Required action:** define label maturity explicitly (how long after publication is a bidder count
final?), truncate the test window accordingly, and never coerce a missing bidder count.

## 9. Engineering notes

- `session.table("PROZORRO.PLATINUM.SAMPLE_10PCT").to_pandas()` pulls the entire sample into local
  memory. At 10% that is ~450k rows; the full-data variant pulls ~5.5M. This violates the
  aggregate-in-warehouse rule and is the most likely cause of any memory failure on Windows.
- Splits are built with `(ds >= start) & (ds <= end)` on `DATE_CREATED`. Peacetime test ends
  2022-10-11 and wartime train begins 2022-10-12, so those two are disjoint. Pooled is not (§1).
- `DATE_CREATED` is the split key. Whether it is the publication instant or a record-creation
  timestamp determines the entire point-in-time contract and must be established in P0-A.

## 10. Lead for the NLP question

`FLAG_DESCRIPTION_LENGTH_SUSPICIOUS` is in the feature list. A description-length flag cannot be
computed without the description text. So description text **was** present at feature-engineering
time, whatever survives in the warehouse now.

This is the "derived indicators outlive discarded source text" scenario. It raises the probability
that the raw payloads — the ones Matt reports sitting in an unpaid AWS account — are the only
remaining copy of the text, and it raises the stakes on preserving that bucket before it is deleted.

## Summary of required actions, in order

1. Re-run pooled with the peacetime test window excluded from training. Report the AUC delta. **Do
   not report any pooled result until this is done.**
2. Drop regime indicators from transfer evaluations; check whether below-chance AUC resolves.
3. Build the earliest-observable-time inventory for all 34 features; retrain without the
   post-publication set; report the delta.
4. Reconcile the two peacetime test windows; pick one; regenerate every affected figure.
5. Replace ordinal label encoding with train-fitted one-hot for the LR baseline, on the same feature
   set as the tree model.
6. Make missing columns fatal; record `n_declared` and `n_used`.
7. Define label maturity; truncate test windows to mature outcomes.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
