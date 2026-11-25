# F7. Point-in-time revalidation of the sanction forecast: what each correction changed

24 November 2026. Protocol: F6 (frozen at `7403d87`; amendment 1 at `bd4b5b1`). Code:
`analysis/studies/12_sanction_forecast/` (`amcu_point_in_time.py`, `panel_pit.py`, `experiments.py`,
`intensity.py`, `report_experiments.py`). Results:
- `data/gold/forecast/experiments_fullpop.json` (primary: full eligible population on every test date);
- `experiments.json` (weighted-sample evaluation, kept for comparison);
- tables: `docs/forecast/frozen_2026-11-24/experiments_tables_2026-11-24.md`.

**Question.** How accurately can we forecast the probability that AMCU names a company as liable in a bid-rigging
decision within 3, 6, 12 or 24 months, using only what was observable at the prediction date?

## Answer

| | Result |
|---|---|
| **Ranking: yes, modestly.** Out of time, the model orders companies better than size alone | 12-month AUC 0.70 (2023, 2024 development folds) to 0.72-0.73 (2025, re-evaluated); size alone 0.66-0.67. On the 2025 cohort the top 1% of companies had a 4-8% finding rate, 5-7× the average, and the top 5% held 17-22% of all findings |
| **Absolute probability: no, not yet.** No configuration is calibrated across years | predicted / observed from 0.23 to 2.44 depending on fold and horizon; Brier skill against a constant rate between -0.001 and +0.015 |
| **Why** | The level is set by how many companies AMCU names in the coming months. That rate swings by factors of 2 to 6 between quarters and years (a deep first-quarter trough every year, a threefold rise 2023-2025, near zero in Jan-Feb 2026), and the best forecast of it from history misses by a factor of about 2. Knowing the realized rate still leaves errors of 0.7-1.9, so the link between the aggregate rate and an eligible company's hazard also drifts |
| **Gates (F6)** | Ranking passes retrospectively on a re-evaluated cohort, so it is not independent. Calibration fails at every horizon. 24 months is not validated. The prospective test is pending |
| **Product** | Probabilities withheld. Ranks shown as experimental research output |

## 1. Data corrections (F5)

- **Point-in-time register.**
  - Rebuilt from all 265 weekly snapshots.
  - First listing is a median of 4 days after the decision (95th percentile 10).
  - The apparent 200-day 2022 delay was our parser.
  - Loaded as `PROZORRO.DEV.MC_AMCU_PIT_V20261124`.
- **Leakage measured per fold** (training rows):

| Fold | Training events listed only after the cutoff | Rows whose co-bidder history changes | Original sample: rows chosen by later findings |
|---|---:|---:|---:|
| A (2023-01) | 4.0% | 0.44% | 12.4% |
| B (2024-01) | 2.4% | 0.41% | 11.1% |
| final (2025-01) | 0.0% | 0.44% | 8.0% |
| fresh (2025-10) | 1.2% | 0.57% | 4.5% |

## 2. Controlled experiments (full-population evaluation)

**Setup.**
- All experiments use the same evaluation rows: every eligible company on every test date, 84,000-146,000
  rows per fold.
- They use the same outcome rule: listed by 28 Sep 2026, windows ending by 31 Jul 2026.
- Each experiment uses one fixed LightGBM specification, except E4 (Cox).
- Intervals are from 100 bootstrap resamples over companies merged by shared decisions (46,000-52,000 clusters).

**12 months (fresh: 6 months): ROC-AUC and predicted / observed.**

| Exp | What changes | A | B | final (re-eval.) | fresh (overlaps) |
|---|---|---|---|---|---|
| E0 | original sample and data | 0.704 · 0.36 | 0.712 · 0.66 | 0.721 · 1.04 | 0.781 · 1.58 |
| E1 | point-in-time sample | 0.706 · 0.39 | 0.705 · 0.53 | 0.715 · 0.92 | 0.762 · 1.30 |
| E2 | publication-aware data | 0.701 · 0.31 | 0.712 · 0.63 | 0.722 · 1.03 | 0.777 · 1.54 |
| E3 | both corrections | 0.703 · 0.34 | 0.700 · 0.51 | 0.718 · 0.91 | 0.766 · 1.25 |
| E3x | E3 without 2022 | not estimable | 0.701 · 0.47 | 0.725 · 0.91 | 0.775 · 1.26 |
| E4 | both, Cox | 0.649 · 0.30 | 0.677 · 0.56 | 0.696 · 0.95 | 0.775 · 1.29 |
| E5a | both + forecast enforcement rate | 0.701 · 0.41 | 0.696 · 0.82 | 0.732 · 1.78 | 0.794 · 1.84 |
| E5b | both + same-quarter recalibration | 0.649 · 0.27 | 0.678 · 0.36 | 0.664 · 0.57 | 0.624 · 0.58 |
| E5o | both + realized rate (diagnostic only) | 0.706 · 1.83 | 0.697 · 1.07 | 0.733 · 0.88 | 0.799 · 0.70 |
| size | size only | 0.665 · 0.33 | 0.657 · 0.58 | 0.670 · 0.87 | 0.691 · 1.28 |

All horizons, intervals, slopes, PR-AUC and lift are in the tables file. Interval widths for AUC are about ±0.02-0.03.

**What each correction did.**

- **Publication-aware data (E2 vs E0):**
  - AUC changes by -0.004 to +0.001.
  - Predicted levels fall 3-15%, because leaked late-listed findings had raised the training rate.
  - Small, as the measured leakage predicted.
- **Point-in-time sample (E1 vs E0):**
  - AUC changes by -0.019 to +0.002; predicted levels fall 10-20%.
  - Only part of the level change is the correction. The other part is sampling noise in this sample. Its 25%
    subsample of low-risk companies holds fewer events than the population. Two examples:
    - 1 Jan 2025: 172 estimated against 264 actual.
    - 12-month rate: 9.9 per 1,000 against 12.2.
  - Models trained on it therefore learn too low a level. The original weighted sample reproduces the population
    rate within 1% (it keeps every named company), but it chooses rows using later findings.
  - **The fix for the next version is to train on the full population**, which the scoring query now supports, or
    on a larger point-in-time sample.
- **Both corrections (E3 vs E0):**
  - AUC changes by -0.015 to -0.001: the leakage was worth at most about 0.015 AUC.
  - Calibration does not improve systematically.
- **2022 (E3x):** dropping 2022 from training changes AUC by +0.001 to +0.009 and 24-month levels in B. It is not
  estimable for fold A (only 2021 would remain), and it is not a reason to drop the period.
- **Cox (E4):** ranks worse than LightGBM in every fold (-0.02 to -0.05), and its calibration slopes are 0.4-0.7.

## 3. Calibration and the enforcement rate

**Errors of the aggregate-rate forecasts.** Mean |log(forecast / actual)| over the next 3, 6 and 12 months,
rolling cutoffs 2022-07 to 2026-04:

| Method | Development cutoffs (selection) | All cutoffs |
|---|---:|---:|
| Poisson, trend + quarter (chosen) | 0.95 | 0.76 |
| Poisson, recent level + quarter | 0.98 | 0.79 |
| Same quarter, last two years | 1.07 | 0.85 |
| Mean of last 6 months | 1.44 | 0.97 |
| Historical mean | 1.01 | 1.05 |
| Exponential smoothing with quarter effects | 1.69 | 1.18 |
| Same month last year | fails (months with zero findings) | fails |

- **The best method misses by a factor of e^0.76 ≈ 2.1 on average.**
- **SARIMA was not fitted.** statsmodels is not installed (installing it needs a download), and with 30-60
  mature monthly points its parameters would be poorly identified.
- **Negative binomial regression** shares the Poisson mean structure. It would change intervals, not these point
  errors.

**Evidence, by cause:**

| Cause | Evidence | Verdict |
|---|---|---|
| Reporting delay | median 4 days; leakage up to 4% of training events | minor |
| Evaluation | the weighted sample biased observed rates by 10-20%; fixed by full-population evaluation | real, corrected |
| Sampling noise in training | the point-in-time sample under-counts low-risk events by up to 35% on some dates | real; fix by full-population training |
| Seasonality | January prediction dates over-predicted 1.3-4.2× at 3 months in every year, with or without quarter terms | real, largest single pattern |
| Changing enforcement intensity | year-to-year rate tripled; forecasts miss by about 2× | dominant |
| Link between aggregate rate and company hazard | realized rate still leaves 0.7-1.9 (E5o) | real; findings come in bursts (one decision named 76 companies) |
| Company model | ranking stable across folds; slopes near 1 for LightGBM | not the main cause |

**Separate first-sanction and repeat models.** Of all findings, 80-90 per fold fall on companies already named
before. That is too few for a separate model. The pooled model is kept, and its first-time-finding performance
is reported with the predictions saved for post-hoc analysis (`exp_preds_*.parquet`).

## 4. The frozen configuration and the gates

- **F6 selection on folds A and B:**
  - mean |log p/o| per candidate: E3 0.737, E5b 1.035, E5a 0.489, E4 0.815;
  - so **E5a is frozen** (`docs/forecast/frozen_2026-11-24/frozen_config_2026-11-24.json`).

| Gate | Result |
|---|---|
| Ranking, 3/6/12 months | **pass, retrospective**: AUC 0.72/0.72/0.73 on the 2025 cohort, lower bounds above size alone. Re-evaluated cohort, so not independent; decision grade needs the prospective test |
| Calibration, 3/6/12 months | **fail**: 2025 cohort 1.39/1.39/1.78, fresh 2.44/1.84 |
| 24 months | **not validated**: fold B 0.93 but slope 0.78; fold A 0.29; no later mature cohort |
| Freshness | prediction date 1 Oct 2026 (live bids, contacts and officers to 19 Oct 2026): 54 days old on 24 Nov, register snapshot 57 days old, audit conclusions 136 days behind: **stale** |
| Prospective | pending: first snapshot written for 1 Oct 2026 (section 5); its 3-month window ends 1 Jan 2027 and matures 60 days later |

The thresholds were not changed. No configuration would have passed calibration under the frozen gates, and
none was tuned to try.

## 5. Production state

- **Prospective workflow** (`prospective.py score`):
  - checks freshness and picks the latest prediction date the live data support;
  - refits the frozen configuration using only findings listed before that date;
  - scores the whole eligible population from the live tables;
  - writes `data/gold/forecast/prospective/<date>/` (never overwritten) plus the files the API reads.
- **First snapshot** (`prospective/2026-10-01/`):
  - Population: 41,104 eligible companies, 4,916 flagged "insufficient data" (one bid, no registry match).
  - Model: refit on 397,804 company-dates with 6,673 findings listed before 1 Oct 2026, 250 rounds, commit `94b31b0`.
  - Average probability: 0.40% (3 m), 0.92% (6 m), 2.2% (12 m), 5.4% (24 m). **Not shown in the product.**
  - Drift against the last training date is small: weighted standardized differences under 0.2. The manifest's
    first figure (-0.47 for bids) used unweighted statistics; corrected in `manifest_erratum.json`, forecasts
    unaffected.
- **Live tables:** they agree with the dated tables month by month where they overlap. Bids per month fell from
  90-140k (late 2025) to 80-100k (Apr-Sep 2026).
- **Monitoring** (`prospective.py monitor`) evaluates each snapshot's windows once they mature.
- **API and page:**
  - probabilities are withheld while calibration fails or the data are stale;
  - the experimental rank, peer percentiles, risk factors and the reason are shown;
  - ended windows are history;
  - the scenario tool is held behind the same gate.

## 6. What would make probabilities defensible

1. **Train on the full population** (removes the sampling noise in section 2), then evaluate under F6 as before.
2. **Treat the enforcement rate as a scenario, not a forecast.** Show conditional probabilities ("if AMCU names
   companies at the rate of the last 12 months") with the observed range of rates. This answers a question the
   data can support; an unconditional forecast of AMCU's output cannot.
3. **Model the first-quarter trough and decision bursts explicitly** (counts of decisions, and companies per
   decision).
4. **Let the prospective log accumulate.** The first independent 3-month readout comes in March 2027 (window to
   1 Jan 2027, plus 60 days), if snapshots continue monthly.

## 7. Diagnostic: training on the full population (not a selection)

`experiment_fulltrain.py` → `data/gold/forecast/experiments_fulltrain.json`.
- **Setup:** every eligible company on all 22 dates (1,060,692 company-dates; 9 extra X-Small queries of about
  20 s each). Same specification, labels, publication rule and evaluation rows as section 2.
- **Status under F6:** it cannot replace the frozen E5a; only a new frozen version may adopt it.

**ROC AUC · predicted / observed (12 months):**

| Fold | E3, sample | E3, full population | E5a, sample (frozen) | E5a, full population |
|---|---|---|---|---|
| A (2023) | 0.703 · 0.34 | 0.700 · 0.30 | 0.701 · 0.41 | 0.705 · 0.42 |
| B (2024) | 0.700 · 0.51 | 0.716 · 0.61 | 0.696 · 0.82 | 0.711 · **0.90** |
| final (2025, re-eval.) | 0.718 · 0.91 | 0.723 · **1.02** | 0.732 · 1.78 | 0.732 · 2.02 |

- **Full-population training removes the sampling-noise bias.**
  - Predicted levels rise 10-20%, as section 2 predicted.
  - AUC improves by 0.005-0.02 in B and in the 2025 cohort, and changes by -0.01 to +0.004 in A. Most changes
    are within the intervals.
- **Best single fold.** E5a trained on the full population is the best-calibrated configuration in any one
  fold: B at 3/6/12/24 months gives 1.09/0.94/0.90/0.99, with slopes 0.90-0.99.
- **But not across years.** It under-predicts 2023 by 2-3× and over-predicts 2025 by 1.5-2×. E3 on the full
  population is close in 2025 (0.93/0.85/1.02) and far off in 2023.
- **Conclusion:** the sampling noise was real and is fixable. The calibration failure across years is not
  sampling: it is the change in AMCU's enforcement rate from year to year. **Recommendation for the next
  frozen version:**
  - train on the full population;
  - keep withholding unconditional probabilities;
  - add scenario-conditional ones (section 6).
