# B1 v3: prospective validation protocol (planned revision, written 2026-12-01 before any v3 scoring)

Supersedes B1 v2 for the next release decision only. B1 v2 and its results stay as they are: run
`bid_20261130_105559` (holdout and fresh windows), the restored-period check `bid_20261130_105559_restored_2026Q2Q4`,
and their gate outcome (ranking pass, calibration fail). The console stays in **relative only** mode until this
protocol's release criteria are met. Nothing in this protocol promotes a model automatically: promotion is a separate,
manual step taken after the decision report exists.

## 1. Why this revision

Under B1 v2 the calibration gate required the lot-bootstrap 95% interval of predicted / observed wins to contain 1.
With 300,000-600,000 evaluation bids that interval is about +-0.003 wide, so a model 2% off in total fails it even
though predicted / observed (0.952 and 1.067), slope and intercept all passed. The rule measured sample size more than
fitness for use. v3 replaces it with an equivalence test, but because that change was decided after seeing v2 fail, v3
is judged only on lots that did not exist, or were not scored, when this protocol and the model were frozen.

## 2. The calibration tolerance, and why +-10% in total predicted wins is acceptable

Gate: the whole 95% lot-bootstrap interval of predicted / observed wins lies inside [0.90, 1.10]; calibration slope in
[0.8, 1.2]; intercept within +-0.2; every procedure slice and the new / returning supplier slices have intervals inside
[0.80, 1.25].

Why +-10% in total is enough for this use:
1. **It does not move a recommended price.** The engine maximizes expected profit p(b) x (net revenue(b) - cost).
   Multiplying p by a constant k scales every candidate equally, so the best price is unchanged. Only the *shape* of
   the curve across prices moves the optimum, and shape is gated separately (slope here; price bins in section 7).
2. **It rarely flips bid or no bid.** A total error of k changes simulated expected profit by the same factor, which
   matters only when expected profit is within 10% of the bid preparation cost. The engine already shows a range or
   abstains near such edges.
3. **It is smaller than the uncertainty a user faces anyway.** Each lot is won or lost: a displayed 40% that is truly
   36-44% leads to the same decision. The yearly base rate itself moved more than that (price quotations: 31.5% won in
   2025, 36.7% in 2026), so a tighter total tolerance would fail on ordinary drift, which the monthly monitor watches.
4. **It is not loose where it matters.** The whole interval, not only the point, must be inside the band; slope,
   intercept and every procedure and newcomer slice are still gated.

## 3. Development comparison on data through October 2026 (decides which model is frozen)

Data: V20261130C (after the cancelled-tender backfill), decided lots only. Development training ends 2026-06-30;
development evaluation is deadlines 2026-07-01 to 2026-10-31. Candidates, per stage (final, initial):
- **(a) frozen**: the B1 v2 shipped bundle, unchanged;
- **(b) recalibration alone**: the frozen model plus a Platt or isotonic map fitted on its predictions for decided lots
  with deadlines 2026-01-01 to 2026-06-30;
- **(c) full refit**: M3 (and M2 as the alternative) refit on training data through 2026-06-30 with B1 v2's features,
  settings and forward calibration (last quarter of the training window).

Choice: lowest development-evaluation log loss; ties within 0.002 go to the simpler option (a, then b, then c). The
chosen option is then rebuilt on all data through 2026-10-31 (for b: the map refit on 2026-01-01 to 2026-10-31; for c:
the model refit through 2026-10-31). Development results are reported but are not release evidence: July-October 2026
was scored once already (restored-period check).

## 4. Freeze

The rebuilt model, its calibrator, alternatives (for the stability gate), support table and price bins are written to
`data/gold/bid/models/<v3 run>/` with `freeze_manifest.json`: UTC freeze timestamp, SHA-256 of every bundle file, git
commit, this protocol's SHA-256, data version and cutoffs. `current.json` is not touched. Any later change to these
files voids the prospective test.

## 5. Prospective window

- **Eligible lots**: in-scope procedures, single-lot, UAH, budget > 0, with a bid deadline strictly after the freeze
  timestamp and on or before **2027-01-31**; bids active or disqualified, price within 5-120% of budget (B1 v2 filters).
- **Predictions**: a daily snapshot scores every eligible bid whose deadline has passed and whose bids are published,
  using bid-time inputs only: the bid's own price and history that was public before the deadline (the same point-in-
  time definitions as training). Each prediction is saved with its inputs, the bundle hash and the snapshot time.
- **Purity**: a prediction counts only if it was saved before the lot's first award decision (award state recorded at
  snapshot time). Lots already decided when first seen are logged and excluded.
- **Outcomes**: awards, disqualifications and cancellations are joined later from the live feed, which now stores
  cancelled tenders.

## 6. Unresolved lots and when to decide

- A lot is **resolved** when it has an active award, or its tender or lot is cancelled, unsuccessful or complete
  without an award. Others are unresolved and excluded from the metrics, never counted as losses.
- **Decision date: 2027-04-01** (60 days after the window closes), one look. Monthly reports before then are
  monitoring only and cannot release anything.
- **Enough evidence** at the decision date requires all of: at least 95% of eligible lots resolved; at least 20,000
  resolved bids in at least 6,000 lots for each stage released (final: price quotations; initial: auction procedures);
  at least 1,000 resolved bids in every slice the gates name. Otherwise the decision waits one month (at most two
  waits), and a procedure that never reaches its minimum stays relative only.
- **Sensitivity**: metrics are recomputed with unresolved lots counted as all-loss lots; if a gate passes in the main
  analysis but fails in this one, the decision waits a month.

## 7. Release criteria (separate)

**A. Display win probabilities** (state moves from relative only to explore / range), per stage:
1. Ranking: prospective ROC AUC >= 0.70, and its lot-bootstrap lower bound above the price-position-only baseline.
2. Calibration: section 2.
3. Applies only where the stage is valid before bidding: final prices for price quotations, initial submissions for
   auction procedures.

**B. Recommend a single price** (requires A, plus):
1. Price-shape calibration: in every decile of price / budget with at least 500 resolved bids, predicted / observed
   inside [0.85, 1.15]; and among lots with 2+ bids, observed win rates fall with price as predicted (Spearman >= 0.8
   across the deciles).
2. Calibration at recommended prices: on prospective lots, predicted / observed for bids within 2 points of the price
   the engine would have recommended (under the protocol's stated cost assumptions) inside [0.85, 1.15].
3. The per-query gates stay: historical support, stability across the alternative models within 2 points, no boundary
   optimum. Expected profit stays labeled simulated.

## 8. November 2026 (retrospective, secondary)

November deadlines were never in a training set, an evaluation window or a prediction (every sample and window ended
2026-10-31 23:59). Their only contact: the backfill census counted cancelled November tenders (2,464) for the coverage
check, and the V20261130C bids table holds their records, unscored. November is therefore scored once with the frozen
model as a retrospective check, labeled as such, reported next to the prospective results and never used for release.

## 9. Changes logged

`CORRECTIONS.md` records this as a planned revision; the prospective scripts refuse to write `current.json`.
