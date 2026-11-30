# B1. Bid-intelligence validation protocol (frozen 30 November 2026, before any model result)

Changes after this date need a new dated version of this file and a line in `docs/CORRECTIONS.md`. The protocol follows
the forecast protocol F6, adapted to bids. The data facts behind it are in B0.

## 1. Questions and targets

- **Q1, final price (stage F).** P(a bidder wins a single-lot lot | its final price as a share of the published budget,
  plus what was public at the bid deadline).
  - For auctions, the final price is the bidder's walk-away price.
  - For price quotations it is the submission.
  - Years 2022-2026, all in-scope procedures.
- **Q2, initial submission (stage I).** The same, with the initial submitted price (`initialValue`). Years 2025-2026
  only, where the field exists.
- **Auxiliary targets:** P(the bid is rejected, i.e. has an unsuccessful award); P(the lot ends with no award).
- **Not claimed.** The probability-versus-price curve is observational: firms choose prices strategically. It is not
  the causal effect of changing a bid, and simulated alternative bids are not observed outcomes or savings.

## 2. Population (dataset v2)

| | |
|---|---|
| Lots | Single-lot tenders (no lots, or one), budget > 0, UAH |
| Procedures | priceQuotation, aboveThreshold, belowThreshold, aboveThresholdUA, aboveThresholdEU |
| Bids | Status `active` or `unsuccessful`; bidder code present; price / budget in (0.05, 1.2] |
| Dates | Bid deadline 2022-01-01 to 2026-10-31. The last month is left out so its awards can be decided |

**Availability of history:**
- Every historical bid, win and rejection counts from its lot's **first active award date**, or else its first award
  decision.
- Lots with no award decision count from deadline + 30 days.
- Fixed 30, 60 and 90-day lags are a sensitivity check only.

## 3. Splits (whole lots, by deadline)

| | stage F | stage I |
|---|---|---|
| fold A (choices) | train 2022-2023, evaluate 2024 H1 | train 2025 Jan-Jun, evaluate 2025 Jul-Sep |
| fold B (choices) | train 2022-2024 H1, evaluate 2024 H2 | train 2025 Jan-Sep, evaluate 2025 Oct-Dec |
| holdout (reported, never used for a choice) | 2025 | 2026 Jan-Oct |
| fresh (reported) | 2026 Jan-Oct | none |

Training may use a lot-clustered hash sample. Evaluation uses every lot of an evaluation sample of at least 40% of
lots.

## 4. Candidates (fixed list)

- **B0a.** The training base rate.
- **B0b.** An expected-competition benchmark: 1 / (1 + the buyer's historical mean number of rivals), falling back to
  the market's.
- **B0c.** Empirical price benchmarks: win rate by bins of price / budget relative to last year's median winning
  ratio in the CPV division. Also compared as pricing policies:
  - the market median discount;
  - the buyer's own median;
  - the firm's own median.
- **M1.** Price only: logistic regression on a spline of log(price / budget).
- **M2.** Logistic regression on every family:
  - price;
  - tender: budget, procedure, CPV division, region, month;
  - firm: bids, wins and rejections overall, in the CPV division and in the region;
  - buyer familiarity: bids, wins and rejections with this buyer, and days since the last bid, with empirical-Bayes
    shrinkage of the firm's win rate with the buyer toward its overall rate;
  - buyer: lots, mean bidders, award rate, rejection rate;
  - market: last year's median winning ratio and mean bidders.
- **M3.** LightGBM on the M2 features, **monotone decreasing in price**.
- **M4.** Structural simulation:
  - rivals ~ Poisson(the buyer's or market's expected number of rivals);
  - rival prices drawn from the empirical prices in the same CPV division and procedure last year;
  - P(win) = P(lowest) x P(not rejected | features).
- **Calibration options:** none, Platt or isotonic, fitted out of fold on the development folds.

## 5. Mechanical choice

1. The winner is the lowest mean log loss over folds A and B.
2. Ties within 0.002 go to the simpler candidate in the order M1, M2, M4, M3.
3. The calibration method is chosen the same way.
4. The holdout is computed once, after the choice is written to `selection.json`.

## 6. Reported (holdout and fresh)

- ROC AUC, PR AUC, Brier, Brier skill against the training base rate, log loss.
- Calibration intercept and slope, predicted to observed, expected calibration error and reliability table.
- 95% intervals from a bootstrap over lots.
- Top-scored-bidder accuracy, and each lot's probabilities summed.
- **Slices:**
  - new vs returning supplier at the buyer;
  - budget terciles;
  - new vs established buyer (fewer than 20 earlier lots);
  - the 10 largest CPV divisions;
  - region;
  - procedure;
  - expected-competition terciles;
  - quarter.
- **Ablations:** without buyer familiarity, without firm history, without buyer history, without market, price only.
- The incremental value of buyer-supplier history = the familiarity ablation.

## 7. Gates (each sets a product state)

| gate | rule (holdout) | if it fails |
|---|---|---|
| ranking | AUC at least 0.70, and the lot-bootstrap lower bound above M1's AUC | show benchmarks only |
| calibration | predicted / observed 0.9-1.1 with its interval containing 1; slope 0.8-1.2; intercept within ±0.2; every procedure and new/returning slice within 0.8-1.25 | withhold absolute probabilities; show relative competitiveness and historical benchmarks |
| support (per query) | the proposed price / budget lies within the 5th-95th percentile of at least 200 comparable bids (same CPV division, procedure, budget band) | abstain, marked as extrapolation |
| recommendation (per query) | the expected-profit optimum moves by at most 2 points of budget across M2/M3 and calibration variants, and lies inside support | show a range or abstain |
| freshness | live feature data no older than 14 days | warn |

## 8. Economic value

- Policies are compared on holdout lots where the firm actually bid. Only these are reported:
  - calibration-based expected values under a stated cost assumption, labeled **simulated**;
  - observed win rates of the price bins each policy would have chosen.
- No realized profit or savings are claimed. A customer pilot is the only way to measure them.

## 9. Preservation

Each experiment is written once to `data/gold/bid/experiments/<id>/` and never overwritten. It contains:
- parquet predictions with string ids, the stage, the fold, outcomes, and raw and calibrated scores;
- the configuration;
- the dataset manifest and hash;
- the cutoffs;
- the calibrators;
- model artifacts as JSON;
- checksums, with the manifest written last.

`index.jsonl` records each experiment. A correction gets a new id.
