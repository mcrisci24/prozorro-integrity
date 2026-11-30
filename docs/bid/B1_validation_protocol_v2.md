# B1 v2: validation protocol, revised 2026-11-30 before any holdout was computed

This revision supersedes `B1_validation_protocol.md` where listed below; every other section of B1 stands. It
follows the independent code review of 2026-11-30 (`B2a_code_review.md`, 26 of 34 findings confirmed). No model had
been scored on a holdout or fresh window when it was written: the only runs before it were on synthetic test data.

## Changes

1. **The final price is pre-bid only without an auction** (review leakage-1). In auction procedures `value` is set
   after the deadline and partly by rivals, so B1's equation of the final price with the walk-away price is dropped.
   Stage F is reported for all procedures but also separately for price quotations, auction lots with 2+ bids and
   single-bid lots. The product prices auctions on stage I (the initial submission); a stage-F curve for an auction is
   shown only as conditional, with no recommendation (engine state `conditional_auction`).
2. **2026 windows end on 2026-03-31** (review leakage-2). The live feed stored no cancelled tenders after 17 April
   2026, so from May 2026 lots without an award are missing (coverage profile in the dataset manifest). Stage F fresh
   = 2026-01-01 to 2026-03-31; stage I holdout = 2026-01-01 to 2026-03-31. The windows return to October once the feed
   stores cancelled tenders and the tables are rebuilt; that change to the scheduled ingestion needs Mark's approval.
3. **Availability** (leakage-3, leakage-4, engine-6). Awarded lots count from the active award's date. Lots without
   an active award count from the tender's last modification, never earlier than their final state. Lots undecided in
   the snapshot never enter history or the market statistics. Lag variants use the later of deadline + k days and the
   actual date, so a lag only delays.
4. **Calibration is forward-only** (protocol-8). For every window, the calibrators (none, Platt, isotonic) are fitted
   on the last quarter of its training window, scored by a model fitted on the first three quarters, then applied to the
   full-window model. The choice rule is unchanged: lowest mean log loss over folds A and B, ties within 0.002 to the
   simpler model (M1, M2, M4, M3) and calibration (none, Platt, isotonic).
5. **Gates of the shipped stage-F model** (protocol-1). The configuration must pass on the 2025 holdout and the shipped
   model (refit through 2025) must pass on the 2026 Q1 fresh window; the product state uses the weaker. Stage I ships
   its holdout model, gated on the 2026 Q1 holdout. Procedures with fewer than 200 evaluation bids are not validated
   and get relative positions only (protocol-9).
6. **M4** (protocol-5) is the mixture P(win) = P(lowest) x P(win | lowest) + (1 - P(lowest)) x P(win | not lowest),
   with P(lowest) = exp(-lambda G(r)) and both conditional rates fitted without price. It contains B1's P(not rejected)
   and also carries lots that are never awarded.
7. **Market reference** (protocol-7): last year's median winning ratio and mean bidders in the CPV division *and
   procedure*, falling back to the training median.
8. **Firm family** (protocol-6) now has wins and rejections in the CPV division and in the region, as B1 froze it.
   Ablation families are self-contained (protocol-3).
9. **Economic value** (protocol-11, protocol-12) is simulated for both stages: stage F on price quotations only, stage I
   on all procedures; the sample is whole lots in random order across the holdout year.
10. **Holdout once** (protocol-13): a second run of a stage under this protocol stops unless given a stated correction,
    which is written to `CORRECTIONS.md`.
11. **Reporting** (protocol-2, protocol-14, protocol-17): Brier skill against the base-rate forecast's Brier on the
    scored rows; lot-bootstrap intervals also for PR AUC, Brier skill, calibration intercept and slope, ECE and
    top-scored-bidder accuracy; experiments keep the stage, rejection and award outcomes, the development models,
    calibrated development scores and the dataset manifest.
12. **Freshness** (protocol-16): measured from the newest bid in the history table, in the API and the console.
