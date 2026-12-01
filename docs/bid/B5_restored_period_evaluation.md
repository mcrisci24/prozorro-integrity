# Restored period (deadlines 2026-04-01 to 2026-10-31), models and rules frozen

Run `bid_20261130_105559` bundles exactly as shipped (no refit, no recalibration, B1 v2 thresholds), scored by
`analysis/studies/14_bid_intelligence/eval_restored.py`; results in
`data/gold/bid/experiments/bid_20261130_105559_restored_2026Q2Q4/` (100 lot-bootstrap replicates). Data: before the
cancelled-tender backfill (V20261130B) and after it (V20261130C; coverage in `B4_cancelled_backfill_coverage.json`).

| stage | data | bids | won rate | lots without award | ROC AUC | pred/obs [95% CI] | slope | intercept | ranking | calibration |
|---|---|---|---|---|---|---|---|---|---|---|
| final | before backfill | 610,181 | 0.455 | 6.1% | 0.789 | 0.892 [0.890, 0.893] | 0.928 | 0.245 | pass | fail |
| final | after backfill | 623,948 | 0.449 | 7.2% | 0.786 | 0.902 [0.900, 0.904] | 0.912 | 0.210 | pass | fail |
| initial | before backfill | 610,181 | 0.455 | 6.1% | 0.787 | 0.926 [0.925, 0.928] | 0.923 | 0.161 | pass | fail |
| initial | after backfill | 623,948 | 0.449 | 7.2% | 0.784 | 0.937 [0.934, 0.939] | 0.908 | 0.128 | pass | fail |

- The backfill added 13,767 bids, raised the share of lots without an award from 6.1% to 7.2% and lowered the win
  rate from 45.5% to 44.9%, moving calibration slightly toward 1. Ranking is unchanged within 0.003 AUC.
- Both frozen models under-predict wins in this period (pred/obs 0.90 and 0.94), most in September-October (final
  0.876-0.883; initial 0.911-0.918), which is also where 0.45% of October lots are still undecided.
- Final prices on auction lots with 2+ bids: pred/obs 1.335 (price quotations 0.861), consistent with showing final
  prices for auctions only as conditional.
- Gates as applied: ranking passes (AUC >= 0.70; the comparison with M1 was not re-run because M1 is not shipped);
  calibration fails. The product state stays "relative only" for both stages.
