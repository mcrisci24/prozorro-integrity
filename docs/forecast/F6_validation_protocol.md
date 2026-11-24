# F6. Validation protocol for the sanction forecast (frozen 24 November 2026, before E0-E5 were run)

Written and committed before any result of the controlled experiments existed. Changing anything below after a
result is seen requires a new dated version of this file and a line in `docs/CORRECTIONS.md` saying why.

## Outcome

A company **named as liable in an AMCU decision on anticompetitive concerted actions in tenders** (a finding that
can be appealed), dated within (t, t + h] months of prediction date t, h in {3, 6, 12, 24}.

- **Observable on** the date of the first weekly register snapshot that lists it (point-in-time register,
  `amcu_point_in_time.py`). Our collection is not the full publication history: a first sighting is the date
  it was **known to be public at the latest**, not necessarily its publication date.
- **Before June 2021:** findings decided before the first snapshot are left-censored; they are taken as known 30
  days after the decision (flagged in the data).
- **Maturation:** an outcome window may end no later than 60 days before the latest snapshot (within 60 days, 96%
  of a month's findings are listed). With the 28 Sep 2026 snapshot, windows must end by 31 Jul 2026.
- **Court outcomes and AMCU reviews** are not part of the outcome or the features. Annulments are reported
  separately.

## Information rule

Every feature, label, sample choice, imputation statistic, recalibration factor and enforcement-rate forecast for
prediction date t, or for a training cutoff c, uses only what was observable before t (or c).

- **Findings:** observable from their first snapshot.
- **Bids, contacts, officers:** observable from the tender date.
- **Audit conclusions:** observable from their publication date.

## Cohorts and what each may be used for

| Cohort | Prediction dates | Use | Independence |
|---|---|---|---|
| A | 2023-01 to 2023-10 | development: estimation and every choice | overlaps B (535 shared decisions) |
| B | 2024-01 to 2024-07 | development | overlaps A and final |
| final | 2025-01 to 2025-07 | **reported, never used for a choice**; re-evaluated in runs 1-3 | not untouched |
| fresh | 2025-10, 2026-01 | reported | overlaps final (85% of companies, 91% of decisions) |
| prospective | monthly from the first date the live data support, logged before outcomes exist | **the independent test** | independent by construction |

No mature, untouched historical cohort remains, so **independent validation is prospective.**

## Controlled experiments (F7)

E0 (original), E1 (point-in-time sample), E2 (publication-aware data), E3 (both), E3x (E3 without 2022), E4
(Cox), E5a (forecast enforcement-rate baseline), E5b (same-quarter recalibration), E5o (realized-rate baseline,
diagnostic only, never a candidate).

- **Same for all:** evaluation population, outcome definition and maturation rule, LightGBM specification and
  rounds rule.
- **Choosing the configuration to freeze:** on folds A and B only.
  - **Primary:** mean of |log(predicted/observed)| over horizons 3, 6, 12 (and 24 where mature).
  - **Secondary:** ROC-AUC, PR-AUC, Brier, top-1% and top-5% lift.
  - Ties within 0.05 on the primary go to the simpler method.
- **The enforcement-rate forecasting method** inside E5a is chosen on rolling cutoffs 2022-07 to 2024-01 only.

## Gates (separate; a product state is shown for each)

| Gate | Passes when | Evidence required |
|---|---|---|
| Ranking, per horizon | ROC-AUC ≥ 0.70 and the lower 95% bound (decision-clustered bootstrap) above the size-only model's AUC | the most recent evaluable cohort; for decision-grade use, a prospective cohort |
| Calibration, per horizon | predicted / observed within 0.80-1.25, its 95% interval containing 1, and slope within 0.8-1.2 | two consecutive evaluation cohorts (temporal stability) |
| Horizon | a horizon is validated only when a cohort with complete follow-up at that horizon passed ranking and calibration | 24 months: no such cohort exists now |
| Eligibility | at least one lot bid in the 12 months before t; flagged "insufficient data" when the company has 1 bid and no registry match | per company |
| Freshness | prediction date at most 45 days old; bids, contacts and officers to within 7 days of t; register snapshot within 14 days | per forecast run |

**Decision grade** requires ranking, calibration and freshness to pass for the horizon shown. Otherwise the
product labels the output experimental. Windows that have ended show as history, never as a current probability.

## Prospective evaluation (the independent test)

1. Freeze: the code commit, panel and model config hashes, model and calibration files with checksums.
2. **Each month:** score every eligible company at the first of the month, when freshness passes. Write an
   immutable snapshot (`data/gold/forecast/prospective/<date>/`) with p3-p24, ranks, inputs hash and versions.
3. **When a window has matured** (end + 60 days, register snapshot after that date): compute every metric
   above per horizon, with decision-clustered intervals.
4. **First readout:**
   - 3 months: the first three monthly cohorts.
   - 12 months: the first cohort with at least 100 events.
   - Report whatever it shows.
5. Any change to the model starts a new frozen version. The prospective log of the old version is kept and
   reported.

## Uncertainty

- **Bootstrap clusters:** companies, merged when named in the same decision. This covers repeated observations
  of a company and co-defendants.
- **Overlapping cohorts** are never pooled as if independent.
- **Event counts** and the share of rows with complete follow-up are reported with every metric.

## Amendment 1 (24 November 2026, after fold A of E0-E5 was seen)

**Change:** evaluation population. The test rows were the weighted point-in-time sample. They are now the **full
eligible population** of every test date (no sampling; `panel_pit.build_eval`, dated tables). Results on the
sampled evaluation are kept (`experiments.json`) and reported beside the full-population ones
(`experiments_fullpop.json`).

**Why:** the weighting check run with the experiments compares the 12-month event rate estimated by the two
samples on the same dates. From 2023 the point-in-time sample's estimate is 5-20% lower on every date
(2025-01: 9.9 against 12.3 per 1,000). Both designs are unbiased in expectation, but the point-in-time sample's
low-risk stratum is a fixed 25% of companies, so its sampling error is the same in sign across dates. That error
would bias every calibration ratio in the same direction. The full population has no such error.

**Unchanged:** models, features, specifications, gates and thresholds, the selection rule, and the use of folds A
and B only for choices. Training still uses the point-in-time sample; only the measurement changes.
