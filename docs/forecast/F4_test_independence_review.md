# F4. Was test-set independence compromised in the three forecast runs?

24 November 2026. No model was rerun or changed for this review. Sources: `analysis/studies/12_sanction_forecast/`
(code as committed in `e601e36`), the three saved reports (`data/gold/forecast/model_report_run1_defective.json`,
`model_report_run2_calendar_leak.json`, `model_report.json`), their selection files, the run logs
(`data/logs/forecast_fit.log`, `_run2.log`, `_run3.log`), and a read-only overlap count on the panel.

**Limitation of the record:** the code was committed once, after run 3. The code of runs 1 and 2 is not in git;
the changes between runs are reconstructed below from the session record, the saved reports and the logs.

## Short answer

Run 3 is a **corrected re-evaluation after two independently identifiable defects**, not test-set-driven
optimization in the narrow sense: no model, feature set or hyperparameter was chosen by comparing results on the
2025 fold, and the model finally selected had never been scored on that fold before. But the 2025 fold is **not
an untouched holdout**. It was scored twice before, its gate outcomes were known when the fixes and one extra
candidate were added, and the "fresh" check shares most of its companies and decisions. Two data-level
look-aheads also affect every fold. The honest label is **retrospective validation with repeated evaluation**.

## Exact temporal splits (`fit_models.py:49-52`)

| Fold | Training rows | Training labels known until | Test dates | Horizons |
|---|---|---|---|---|
| A | dates 2021-01 to 2022-10 | 2023-01-01 | 2023-01, 04, 07, 10 | 3, 6, 12, 24 |
| B | dates 2021-01 to 2023-10 | 2024-01-01 | 2024-01, 04, 07 | 3, 6, 12, 24 |
| final | dates 2021-01 to 2024-10 | 2025-01-01 | 2025-01, 04, 07 | 3, 6, 12 |
| fresh (run 3 only) | dates 2021-01 to 2025-07 | 2025-10-01 | 2025-10, 2026-01 | 3, 6 |

- Training rows: `df.t < cutoff` (`fit_models.py:291`). Labels: `survival.outcome(..., cutoff, ADMIN_END)`
  (`fit_models.py:293`): a decision on or after the cutoff is censored, never a negative.
- Test labels: full information to 31 Aug 2026 (`fit_models.py:189`); every test row must have complete
  follow-up at each horizon (asserted).
- LightGBM rounds: early stopping on training dates in the 12 months before the cutoff, with labels cut at the
  cutoff (`fit_models.py:133-137`), floor 50.
- Recalibration factor: the last two training dates whose 3-month outcome ends before the cutoff
  (`fit_models.py:140-145`).
- Imputation medians and category levels: training rows only (`survival.py:92-94`, `fit_models.py:122`).

## Model selection (`fit_models.py:294`, `340-347`)

All candidates are fitted on folds A and B. After fold B, the script picks
`max(mean 12-month PR-AUC + mean 12-month ROC-AUC - 10 × mean integrated Brier over A and B)`, writes
`selection.json`, and only then runs the final fold, with the chosen model and four baselines. The rule was
written before run 1 and never changed.

| Run | Candidates on A and B | Chosen | Scored on the 2025 fold |
|---|---|---|---|
| 1 | 8 | full (Cox, ridge) | historical rate (2), size only, console indicators + size, **Cox ridge** |
| 2 | 9 (+ Cox, stronger ridge) | full (Cox, stronger ridge) | baselines, **Cox stronger ridge** |
| 3 | 9 | full (LightGBM hazard) | baselines, **LightGBM** (first time on this fold) |

## The six questions

**1. Were selection, tuning and feature choice done only on folds A and B?**
Selection: yes, mechanically, in every run. Tuning: LightGBM settings, logistic C, the first Cox penalty, the
recalibration rule and the gate thresholds were all fixed before run 1. LightGBM rounds come from early
stopping inside the training window. **Exception:** the "Cox, stronger ridge" candidate was added after run 1.
Its stated reason was fold A's calibration slope (0.65), but run 1's 2025 gate result (all four checks failed,
slope included) was already known. No data-driven feature selection was done. The feature sets changed once,
in run 3, as part of the window fix (question 3).

**2. Did 2025-fold results directly influence selection, features or hyperparameters?**
Not through any comparison: no two variants were ever compared on the 2025 fold. Indirectly, the analyst knew
run 1's gate booleans and run 2's full 2025 metrics (Cox stronger ridge: AUC 0.699, predicted/observed 1.51,
slope 0.53) when deciding the next changes. That knowledge cannot be ruled out as an influence.

**3. Were the two corrections independently identifiable defects?**
- **Run 1, month arithmetic:** yes. Follow-up as days / 30.44 put a row followed exactly to a cutoff at 23.98
  months, so it was dropped from the last interval and only events remained. It was found from fold A's table
  (predicted/observed of 22 to 51 at 12-24 months for discrete hazards) and is reproduced by a unit test on
  synthetic data (`test_follow_up_to_a_cutoff_reaches_the_interval_end`).
- **Run 2, calendar leak:** yes. The 24-month windows, growth and months-since-first-bid existed only for later
  dates, so their presence told the model the period, which the design (F2) excluded. It was found on fold B
  training data (in-sample 12-24 month hazard 0.185 against 0.0047 observed) and follows from the feature
  definitions alone.
- Neither fix was chosen by comparing alternatives on the 2025 fold. The specific replacements (12-month
  windows for contacts and audits, a 6-month trend) were analyst choices made after seeing run 2's 2025 results.

**4. Did the fresh evaluation share companies, outcome windows or decisions with the 2025 fold?** Yes, heavily
(counts from the run-3 panel):

| Cohort | Rows | Companies | Event decisions in window | Window |
|---|---:|---:|---:|---|
| A (24 m) | 33,341 | 11,761 | 772 | 2023-01 to 2025-10 |
| B (24 m) | 27,163 | 10,512 | 816 | 2024-01 to 2026-07 |
| final (12 m) | 26,838 | 10,562 | 547 | 2025-01 to 2026-07 |
| fresh (6 m) | 18,292 | 10,002 | 267 | 2025-10 to 2026-07 |

- 85.2% of fresh companies are in the final cohort.
- 242 of the 267 fresh event decisions (91%) are also final-cohort event decisions.
- The outcome windows overlap from Oct 2025 to Jul 2026.
- The fresh model's training data include the final fold's dates (cutoff 2025-10-01).
- The fresh check is new only in its prediction dates; it is not independent confirmation.
- The rolling folds also overlap: A and B share 535 event decisions, B and final 463.

**5. Were final-period data used in training, preprocessing, feature selection or recalibration?**
Not through labels, imputation, category levels, early stopping or recalibration (all cut at the cutoff). There
are two data-level look-aheads that apply to every fold, not just the 2025 one:
- **Outcome-dependent sampling.** The case-cohort sample keeps every company ever named in the register
  (through Sep 2026) at weight 1, and 20% of the rest at weight 5 (`panel.py:82-83`). In the 2025 fold's
  training data, 14,554 rows (8.0%; 1,651 companies) are weight-1 rows whose company is first named on or after
  2025-01-01: their inclusion depends on test-period events. The weights make the expected training loss equal
  to the full population's, so no systematic advantage is expected, but it is information from after the
  cutoff and should be removed (sample on events known at each cutoff).
- **Publication timing.** Labels and prior-sanction features come from the register as published by Oct 2026,
  keyed on decision dates (`panel.py:145`, `147`; features lag decisions by an assumed 30 days). A decision
  dated before a cutoff but first published after it counts as known. Its size is being measured with the
  point-in-time register rebuilt from the 265 weekly snapshots (`amcu_point_in_time.py`).

**6. Can run 3 be called a corrected evaluation rather than test-set optimization?**
Yes, with the qualifications above, and it should be described exactly that way. Do not call the 2025 fold
untouched, and do not present the fresh check as independent. The 2025 gate pass is a pass on a re-evaluated
holdout, near its thresholds on discrimination (AUC 0.724, gate 0.70).

## What follows (not done yet; no model touched)

1. Correct the wording in F3 and the deck appendix (A5) to match this review.
2. Quantify the publication look-ahead with the point-in-time register; rebuild labels and prior-sanction
   features on first-seen dates.
3. Replace the ever-named sample with a sample defined by events known at each cutoff.
4. Freeze the specification, then evaluate only on prediction dates and outcomes that no run has touched
   (prospective log), as the independent test.
