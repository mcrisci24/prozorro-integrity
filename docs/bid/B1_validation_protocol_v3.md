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

**Selection rule (locked).** Within each stage the six candidates are (a) frozen; (b) frozen + Platt; (b) frozen +
isotonic; (c) refit + none; (c) refit + Platt; (c) refit + isotonic, in that order of simplicity. The choice is the
lowest log loss on development evaluation (deadlines 2026-07-01 to 2026-10-31, lots resolved at the 2026-12-01
snapshot); a candidate within 0.002 of the lowest that comes earlier in the order wins. No other metric is used to
choose. The chosen option is then rebuilt with data through 2026-10-31 (for b: the map refit on frozen predictions for
deadlines 2026-01-01 to 2026-10-31; for c: the model refit through 2026-10-31, with forward calibration of the chosen
kind). Development results are reported but are not release evidence: July-October 2026 was scored once already
(restored-period check).

**Label availability (locked; audit `B6_availability_audit.json`).** A model fitted at a cutoff may learn only from
lots whose outcome was public before it. The audit found later information: 5,273 of 1,735,953 decided lots with
deadlines before 2026-07-01 (0.30%) had their award, disqualification or cancellation first published on or after
2026-07-01. They are removed from development training and from the recalibration fit. The production rebuild uses
cutoff 2026-11-01, so the frozen model knows nothing published in November: 5,413 of 1,915,203 decided lots (0.28%)
are removed (lists in `data/gold/bid/v3/late_labels_<cutoff>.parquet`). History features already count only outcomes
public before each target's deadline; a recount of 300 development targets from the bids table matched on every
count. Lots unresolved at the snapshot are excluded from fitting and evaluation.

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

## 7a. Order of steps (locked)

1. Commit this protocol. 2. Run the development comparison and choose by the rule above. 3. Rebuild and freeze the
chosen bundle (`freeze_manifest.json`). 4. Score November once (section 8). 5. If November prompts a change to the model
or a rule, log the change and its reason in `CORRECTIONS.md`, rebuild, and freeze again; November then cannot be used
as evidence for the revised bundle. 6. Start prospective scoring only for deadlines after the last freeze timestamp.

## 8. November 2026 (retrospective, secondary)

November deadlines were never in a training set, an evaluation window or a prediction: every sample and window ended
2026-10-31 23:59, and the frozen bundle's training cutoff (2026-11-01) excludes outcomes published in November. Their
only contacts: (1) the cancelled-tender backfill census (`B4_cancelled_backfill_coverage.json`) counted 2,464 in-scope
tenders cancelled with November deadlines (price quotation 1,599; open tender under wartime rules 640; simplified
procurement 211; open tender 8; other 6) to confirm coverage, counts only; (2) the V20261130C bids table holds their
records, unscored; (3) the availability audit counted November lots unresolved at the snapshot: 3,316 of 47,021
(7.1%). November is scored once, after the freeze: resolved lots only, unresolved lots reported, with the all-loss
sensitivity of section 6. November is therefore scored once with the frozen
model as a retrospective check, labeled as such, reported next to the prospective results and never used for release.

## 9. Changes logged

`CORRECTIONS.md` records this as a planned revision; the prospective scripts refuse to write `current.json`.

## 10. Revision v3.1 (2026-12-01, after the November check; logged before any prospective scoring)

**What November showed.** The frozen bundle `bid_v3_20261201_112946` passed the calibration gate on November in both
stages (price quotations: predicted / observed 0.969 [0.962, 0.976], slope 1.116; auction procedures: 0.944
[0.936, 0.953], slope 1.137) but failed ranking. ROC AUC was 0.778 and 0.772, above 0.70, but below the
"price-position-only baseline" by 0.139-0.148 and 0.053-0.069. As implemented, that baseline was whether a bid turned
out to be the lowest in its lot, which uses rivals' prices revealed only after bidding (AUC about 0.92 for price
quotations). No pre-bid model can beat it by construction, so the rule tested the wrong thing.

**Rule change.** Section 7A.1 now reads: prospective ROC AUC >= 0.70, and its lot-bootstrap lower bound above the AUC of
a **pre-bid price-only baseline**: M1 (logistic regression on the bidder's own log price / budget, hinge basis), fitted
on the same production training rows as the frozen model. This is the comparator B1 v2 used. The post-bid
price-position AUC stays in the reports for context, never as a gate.

**Re-freeze.** The model files are unchanged (byte-identical, same hashes); the M1 baselines are added and the bundle is
frozen again with a new timestamp and this protocol's hash. November is not evidence for the revised rule and is not
re-scored under it. Prospective eligibility starts after the new freeze timestamp. No other rule changed.

## 11. Revision v3.2 (2026-12-01, after the freeze, before any prospective bid was saved or any outcome joined)

The freeze manifest of `bid_v3_20261201_112946_v31` records the hash of this file as of section 10. This section is
added afterwards. It changes no model, threshold or window, only how a saved prediction is classified by time. At the
time of writing the prospective folder held no predictions (snapshots 202612011644 and 20261201193358 both found 0
bids), so nothing here was chosen with knowledge of a prospective result. The text as frozen stays in git (commit
7e3befb).

**Three timing groups**, reported separately for price quotations (final stage) and auction procedures (initial
stage) in every snapshot ledger entry, the first-batch report, alerts and every monitoring report.

1. **pre_deadline**: the saved prediction time (`predicted_at_utc`, the clock time when the bid was scored, never
   backdated, including catch-up runs) is before the bid deadline. It is also verified that every required input had
   reached us by that time:
   - the price being scored (`price_first_available_utc`: first feed fetch carrying that bid's final price for price
     quotations or initial price for auctions);
   - the history cutoff (`history_cutoff_utc`).
2. **post_deadline_pre_decision**: saved at or after the deadline, with the same input check, and before the lot's first
   recorded decision. An undecided lot has no decision yet.
3. **after_decision_or_uncertain**: everything else. This covers:
   - a prediction saved after the decision;
   - a resolved lot with no decision timestamp;
   - a decision time lost to a later cancellation;
   - any missing timestamp or input-availability failure;
   - files written before these fields existed.

**Decision timestamp** (UTC): the earliest, over every fetched version of the tender, of:
- an award made active or unsuccessful (its date);
- a cancelled award's complaint-period start, which equals the decision date where both exist;
- an active cancellation of the tender or the lot;
- the tender turning unsuccessful.

A pending award (the system queueing the cheapest bid at the deadline) is not a decision. A cancelled award that was
never seen decided and has no complaint period sets `decision_date_lost`.

**Counting.**
- Release evidence (sections 6 and 7) uses resolved bids in groups 1 and 2 only. This makes section 5's "purity" rule
  operational with recorded decision timestamps instead of the award state at snapshot time.
- Group 3 is reported, never counted.
- All minimums in section 6 apply to the counted set.

**What groups 1 and 2 can show.**
- From the Prozorro feed, group 1 is empty by construction: the feed stores tenders only after bidding closes (status
  filter), Prozorro withholds bids from open tenders, and the history cutoff is the deadline. Section 5 already scores
  bids after their deadline.
- Evidence from group 2 therefore tests the frozen model out of time on pre-bid inputs. It does not show the product
  working before a bid is submitted.
- A claim about pre-bid use needs predictions captured before the deadline. They are not part of this protocol and
  are not used for evaluation until a separate revision defines them (see `docs/bid/B9_console_capture_assessment.md`).
