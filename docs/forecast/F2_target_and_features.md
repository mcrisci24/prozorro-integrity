# F2. Sanction forecast: target, population, features and validation design

Fixed on 24 November 2026, before any test result was seen. Code: `analysis/studies/12_sanction_forecast/`.

## The question

For a company and a prediction date t: **what is the probability that an AMCU decision names it within
3, 6, 12 and 24 months of t**, given only what public records showed about it before t?

## The event

| Item | Definition |
|---|---|
| Event | An AMCU decision on anticompetitive concerted actions in tenders naming the company's EDRPOU code (`MC_AMCU_DECISIONS_V20261029`) |
| Event date | The decision date. Publication date and conduct dates are not in the data (`unavailable`) |
| Known on | Decision date + 30 days (`PUB_LAG`), for every feature built from decisions |
| First vs subsequent | "First" = no decision before t - 30 days. "Subsequent" = the company already had one |
| Excluded | 76 undated decision rows |
| Not the event | Guilt, corruption, collusion, a court outcome. A decision can be appealed (court fields exist but are not used as the event) |

## Population and sampling

- **Eligible at t:** any EDRPOU (8 digits, legal entity; 10 digits, sole trader) with at least one lot
  bid in the 12 months before t. Prediction dates: quarterly, 1 Jan 2021 to 1 Apr 2026 (22 dates).
- **Not eligible:** companies with no bid in the past year (no current behavior to score), and suppliers
  only to redacted defense tenders (not visible).
- **Training sample (case-cohort):** every company AMCU ever named, plus a fixed 20% of the others chosen
  by a hash of the code (the same companies at every date), weighted 5. Weighted results equal the full
  population. The scoring population at the last date is never sampled.

## Follow-up and censoring

- Outcomes are observed to **31 August 2026** (`ADMIN_END`).
- When a model is trained with cutoff c, outcomes after c are unknown: the row is **censored at c, never
  a negative** (`survival.outcome`). Follow-up is capped at 24 months.
- A row is evaluated at horizon h only if it has an event by h or follow-up of at least h
  (`survival.horizon_label`; `fit_models.evaluate` asserts this for every test row).
- **Companies that stop bidding stay at risk**: AMCU sanctions past conduct. Liquidation dates are not in
  the registry, so liquidation cannot be treated as censoring. This can make censoring informative.

## Features (all as of t)

| Group | Features | Source and rule |
|---|---|---|
| Activity and size | lot bids in 3, 6, 12, 24 months; distinct buyers; value won (12 months); growth against the prior 12 months | bids dated before t |
| Winning | win rate; strength (contested wins against par); share of wins with no competitor | bids before t |
| Pricing | share of priced lots where it was cheapest and lost; share of wins where it was not cheapest; mean premium over the cheapest | bids before t |
| Concentration | top-buyer share and buyer HHI of bids; top-buyer share of wins; top-officer share of wins | bids and tender officers before t |
| Co-bidding network | distinct co-bidders; top co-bidder share; co-bidders met 5+ times; co-bidders already named by AMCU | bids before t; decisions before t - 30 days |
| Shared contacts | links through a phone or e-mail used by 2-5 firms; uses a service contact (6+ firms) | contacts on bids before t, firm counts recomputed at every t |
| History | prior AMCU decisions; days since the last one; DASU conclusions on tenders it won, and the share with a violation | decisions before t - 30 days; conclusions published before t |
| Company | age (registration date); in the registry; sole trader; months since first and last bid | registry registration date; bids before t |
| Industry, region | main CPV division; main buyer region | bids before t |

**Excluded, and why**

| Feature | Reason |
|---|---|
| Owners, shared owners, ownership change | The registry is a 2026 snapshot: using it at earlier dates leaks the future |
| Company status (active, terminated) | Current status only: leaks the future |
| Strict pairs, quiet pairs (precomputed tables) | Built on 2019-2022 bids: leak into 2021-2022 dates. Their as-of equivalents are the co-bidding features |
| DASU risk indicators | Exist only inside audits, not for every tender |
| Calendar time | Would let the model memorize enforcement waves it cannot know in advance |

## Models compared on the same rows and dates

1. Historical rate: weighted Kaplan-Meier, one curve for everyone.
2. Historical rate by prior sanction (the "already sanctioned" rule).
3. Size only: discrete-time logistic hazard on activity and value.
4. Console indicators + size: adds contacts, repeated co-bidders, cheapest-bid-lost, single-bid share,
   strength.
5. Full, discrete-time logistic hazard (ridge).
6. Full, Cox proportional hazards (ridge, Breslow).
7. Full, LightGBM discrete-time hazard (gradient-boosted survival).
8. LightGBM without sanction history (does history do all the work?).

Also: separate first-sanction and repeat-sanction models against the pooled one. Random survival forests
were not run: scikit-survival is not installed, adding it needs a download, and gradient boosting on the
same hazard covers the nonlinear case. Deep survival models are not justified (C12: seven learners within
0.01; few events a quarter).

Probabilities rise with the horizon by construction (products of interval survival in the hazard models,
S0(h)^exp(xb) for Cox).

**Recalibration (training data only).** Enforcement intensity changes from year to year. Each model's
interval hazards are scaled by one odds factor so the predicted 3-month rate matches the observed rate on
the last two training dates with 3 months observed. Raw and recalibrated calibration are both reported.

## Validation

| Fold | Training dates (outcomes cut at) | Test dates | Horizons |
|---|---|---|---|
| A | 2021-01 to 2022-10 (1 Jan 2023) | 2023-01, 04, 07, 10 | 3, 6, 12, 24 |
| B | 2021-01 to 2023-10 (1 Jan 2024) | 2024-01, 04, 07 | 3, 6, 12, 24 |
| Final, untouched | 2021-01 to 2024-10 (1 Jan 2025) | 2025-01, 04, 07 | 3, 6, 12 |

- **Selection** on folds A and B only: max of mean 12-month PR-AUC + mean 12-month ROC-AUC - 10 × mean
  integrated Brier. Written to `data/gold/forecast/selection.json` before the final fold runs.
- **Metrics:** Harrell C (weighted), ROC-AUC and PR-AUC at each horizon, Brier and integrated Brier,
  calibration by decile, calibration-in-the-large and slope, precision, recall and lift in the top 1%, 5%
  and 10%, per test date, and by size, sole trader vs entity, first vs repeat, industry and region.
- **Uncertainty:** 200 bootstrap resamples over clusters = companies merged through shared decisions.
- **LightGBM rounds** are chosen by early stopping on the last 12 months before each cutoff, then refit.

## Deployment gate (final fold, 12 months; all must hold)

| Check | Threshold |
|---|---|
| ROC-AUC | at least 0.70 |
| Better than size only | clustered 95% interval of the ROC-AUC difference above 0 |
| Calibration-in-the-large | predicted / observed within 0.67-1.5 |
| Calibration slope | within 0.7-1.3 |
| Tests | the leakage and unit tests pass |

If the gate fails, the product shows the validation result and **no company probabilities**.
