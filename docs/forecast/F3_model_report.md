# F3. Sanction forecast: model comparison, validation and production status

24 November 2026. Design fixed in F2 before testing. Code `analysis/studies/12_sanction_forecast/`; results
`data/gold/forecast/model_report.json` (run 3), selection `selection.json`, production status
`forecast_status.json`. Every number here is `reproduced` from those files.

## Verdict

**A forecast of AMCU action that ranks companies well beyond their size, validated out of time; its absolute
probabilities depend on how hard AMCU is enforcing and are labeled approximate.** It passed the pre-set gate
on the final fold in run 3 and was confirmed on fresh dates never evaluated before. It is deployed in the
product as a ranked estimate with its validation shown next to it.

It predicts enforcement, not misconduct: a company AMCU never names may still collude, and a named company's
decision covers only the conduct AMCU examined.

## Data

| | Value |
|---|---|
| Panel | 236,922 company-dates (case-cohort sample), 27,974 companies, 22 quarterly dates 2021-01 to 2026-04; query `01c8a1c0-0104-3912-001b-805b0204234a` (v2, fixed windows) |
| Weighted population | 1.05 million company-dates |
| Events by date, within 12 months | 73 (Jan 2022) to 519 (Oct 2024) companies in the full population |
| Scored population | 41,721 companies eligible on 1 Apr 2026 |

## Results, 12 months (LightGBM discrete-time hazard, chosen on folds A and B)

| Fold (test dates) | ROC AUC [cluster 95%] | vs size only | PR AUC (base) | Top 1%: precision, lift | Pred / obs | Slope |
|---|---|---|---|---|---|---|
| A (2023) | 0.707 [0.678-0.732] | +0.023 to +0.069 | 0.025 (0.006) | 5.3%, 8.4x | 0.35 | 0.99 |
| B (2024) | 0.716 [0.695-0.735] | +0.045 to +0.072 | 0.030 (0.011) | 5.4%, 5.1x | 0.64 | 0.87 |
| Final (2025) | **0.724 [0.706-0.742]** | **+0.039 to +0.068** | 0.036 (0.012) | 7.2%, 5.9x | **1.00** | **0.95** |
| Fresh (Oct 2025, Jan 2026; 6 months) | **0.783 [0.761-0.805]** | **+0.066 to +0.119** | 0.042 (0.005) | 13.7x | 1.54 | 1.06 |

Final fold, top 5%: precision 4.8%, recall 19.9%; top 10%: 3.7%, recall 30.3%. Harrell C: 0.705, 0.706, 0.722,
0.781. Clusters: companies merged through shared decisions (10,236 in the final fold).

**Baselines on the final fold (12 months, ROC AUC):** historical rate 0.50; "already sanctioned" rule 0.52;
size only 0.670; console indicators + size 0.693; LightGBM 0.724.

**Deployment gate** (final fold, 12 months): AUC ≥ 0.70 yes; better than size, interval above 0 yes;
calibration-in-the-large 0.67-1.5 yes (1.00); slope 0.7-1.3 yes (0.95). **Passed.**

## What the comparison shows

- **Behavior adds to size, modestly.** Size alone ranks at 0.66-0.69; the full model adds 0.03-0.07 on rolling
  folds and 0.07-0.12 on fresh dates. The console's own indicators plus size add about half of that.
- **Boosted trees beat the linear models once features are time-consistent** (run 3: Cox and logistic 0.68-0.69
  on fold A, LightGBM 0.71). Deep survival models were not tried: few events a quarter and C12's finding that
  learners cluster within 0.01 do not justify them. Random survival forests were not run (scikit-survival not
  installed; adding it needs a download).
- **Sanction history matters little for ranking.** LightGBM without history features: 0.697 and 0.709 on folds A
  and B, against 0.707 and 0.716 with them.
- **One pooled model is enough.** First-sanction rows: pooled 0.696 vs separate 0.696 (A), 0.707 vs 0.702 (B).
  Previously sanctioned (41 and 51 test events): pooled 0.774 and 0.731, separate 0.569 and 0.571.
- **Calibration is the weak point.** Predicted / observed ranged from 0.27 to 2.33 across folds and horizons.
  AMCU's output tripled from 2023 to 2025, which no model trained on earlier years can foresee; the 2025 match
  (1.00) is partly luck. The fresh check over-predicts (1.5-2.3), consistent with the near absence of
  decisions dated January-February 2026 in the source.
- **Subgroups (final, 12 months):** 1 bid 0.711; 2-5 bids 0.682; 6-20 bids 0.649; 21+ bids 0.649; sole traders
  0.725; legal entities 0.725; first sanction 0.713; previously sanctioned 0.716. It ranks less well among the
  busiest firms, where exposure differences are smaller.

## Three runs (all kept)

| Run | Finding | Effect |
|---|---|---|
| 1 | Day-count months dropped rows followed exactly to a cutoff, leaving only events in long intervals | discrete-hazard calibration off 30-50x; fixed |
| 2 | Features with longer history at later dates acted as a calendar clock | linear-model AUCs inflated by about 0.06; fixed with 12-month windows |
| 3 | Fixed design | passed the gate |

The final fold was evaluated in runs 1 and 2 before run 3, so its result is less pristine than a single look;
the fresh fold was evaluated only in run 3. Both defects were found from diagnostics (implausible calibration,
in-sample hazards), not from the final-fold score.

**Independence, reviewed in F4 (24 Nov):** the 2025 fold is a re-evaluated holdout, not untouched; run 1's gate
outcome and run 2's full 2025 metrics were known when the fixes and the stronger-ridge Cox candidate were added.
The fresh check is not independent: 85% of its companies and 242 of its 267 event decisions are shared with the
2025 cohort, over an overlapping window. Two data-level look-aheads (outcome-dependent sampling; decision dates
instead of publication dates) affect every fold. See `F4_test_independence_review.md`.

## Dependence and selection

- Repeated dates of one company and co-defendants named in one decision are resampled together.
- **Enforcement selection is not removed.** AMCU acts on complaints, referrals and its own screening, with
  capacity that fell sharply in 2022 and rose after. The model learns who AMCU names, which mixes conduct
  with visibility. A random-audit sample or the AMCU's own case-selection records would be needed to separate
  them (`unavailable`).
- Companies supplying only redacted defense tenders are not in the bid data (rule 3).

## Production module

- `fit_models.py --score-only` refits the chosen specification on every date (outcomes to 31 Aug 2026; 409
  rounds by the same early-stopping rule; recalibration factor 1.21) and scores the 41,721 companies eligible on
  1 Apr 2026, the last date the dated bid table supports.
- Outputs: `forecast_scores_sf-b1d4b92912-20261124.parquet`, the model as JSON trees and as a LightGBM file,
  checksums in `forecast_status.json`. The JSON trees reproduce LightGBM to 1e-6 (checked on every build and in
  the API test suite).
- API: `GET /api/v1/forecast/status`, `/search?q=`, `/company/{code}`; `POST /company/{code}/scenario` (analyst
  role and above; inputs limited to activity and history; labeled an association, not cause or advice).
- Web: Investigate → Sanction forecast. It shows probabilities at four horizons, the curve against the
  average, the six factors with the most weight (TreeSHAP), percentiles against industry and size peers, the
  company's history, data completeness and dates, and the validation summary. If a future build fails the gate,
  the page shows the validation result and no probabilities.
- **Refresh:** rebuild the dated bid table, set `N_ORIGINS` to add the new quarter, run `panel.py`, `panel.py
  --score`, then `fit_models.py` (full comparison) or `--score-only`.

## Tests

`analysis/tests/test_sanction_forecast.py` (21): SQL leakage guards for every feature source, the publication
lag, censoring at the cutoff, the calendar-month fix, interval boundaries, monotone curves, Kaplan-Meier, Cox
sign recovery, C-index against brute force, lift, cluster bootstrap. `platform/apps/api/tests/unit/test_forecast.py`
(6): tree evaluation, missing-value rules, no probabilities without validation, scenario allowlist, served trees
equal the scored file.

## Limits

- The prediction date (1 Apr 2026) is behind today because the dated bid table ends 17 Apr 2026; a refresh moves it.
- Absolute levels are approximate (calibration range above); rank and peer percentiles are the firmer output.
- Ownership history is not available, so ownership change and owner networks over time are not features.
- Event = decision date; publication and conduct dates are unavailable; appeals are not used.
