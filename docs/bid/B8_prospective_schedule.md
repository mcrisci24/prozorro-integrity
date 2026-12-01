# B8. Prospective test: scheduled scoring and outcome joins

Frozen bundle `bid_v3_20261201_112946_v31` (B1 v3.1, frozen 2026-12-01 16:44:22 UTC). `current.json` is unchanged
(sha256 prefix 240c4d796bbaf4d1) and the console stays relative-only. Nothing here can promote a bundle.

## Tasks (registered 2026-12-01; `analysis/studies/14_bid_intelligence/ops/register_bid_tasks.ps1`)

| Task | Schedule | What it does | Log |
|---|---|---|---|
| `\Integrity\Bid prospective snapshot` | daily 04:00, hourly until 16:00, through 2027-02-07 | `prospective_job.py daily`: scores once per successful nightly feed refresh | `data\logs\bid_prospective_daily.log` |
| `\Integrity\Bid prospective outcomes` | Mondays 05:00, hourly until 11:00, through 2027-04-05 | `prospective_job.py weekly`: joins awards and cancellations, then writes the monitoring report | `data\logs\bid_prospective_weekly.log` |

Task Scheduler does not treat a non-zero exit as a failure, so the hourly repetition is the retry.

## Retry safety

- **Gate.** The daily job scores only when the last `mode: feed` entry in `data/bronze/prozorro_feed/refresh_log.jsonl` started today with status `ok` and no `refresh.lock` is present. Otherwise it defers (exit 3).
- **Each refresh is consumed once.** The job records the refresh's `finished` time in `job_log.jsonl`, and later starts exit at once. Checked 2026-12-01: a repeated start logged "already done".
- **A missed day is caught up.** Every snapshot covers all deadlines from the freeze to now and skips bids already saved, matched on (tid, lot_id, bid_id). A late bid is still saved, but if its lot was already decided it is flagged `prospective = 0` and counted as missed (feed too late).
- **Predictions are never rewritten.** Files are named to the second (`snap_YYYYMMDDHHMMSS.parquet`). The job refuses to run if the target file exists, writes to `.part` and then renames. Outcomes files follow the same rule. Reports are new files each run.
- **One job at a time.** `job.lock` is stale after 6 h. The job checks `current.json` is unchanged at the end of every run.

## What each prediction carries

- `predicted_at_utc`.
- `inputs_first_available_utc`: the first feed fetch whose tender carried bids. The feed keeps every fetched version, and `FETCHED_AT` is US Pacific wall time, converted to UTC. History inputs were public before the deadline, so the bid record is the last input to arrive.
- `deadline_utc`: Kyiv wall time, converted to UTC.
- `frozen_bundle` and `bundle_sha256`.
- `prospective`: 1 if the lot was undecided when first seen.
- `p_final` / `p_initial`, and the M1 baselines `p_base_*`.

## Counts in the ledger (`ledger.jsonl`, per snapshot, separately for price quotations and auctions)

- New bids, scored bids, eligible bids (scored and undecided when first seen).
- Missed because the feed arrived too late: the lot was already decided when first seen.
- Window bids whose price is unavailable: no final price, final price outside 0.05–1.2 of budget, or no initial price for auctions.
- Window bids use the target definition without the price conditions: in scope, single-lot, UAH, budget > 0, active or disqualified.
- Bids hidden until an auction are not in the feed at all. They appear later and are then either saved, or counted as feed too late.

## Alerts

`alerts.jsonl`, plus an `ALERT` line in the daily log, when a procedure group has zero eligible bids in 2 consecutive snapshots. Snapshots covering less than 24 h since the freeze are not judged. The earliest possible alert is 2026-12-04.

## First nonempty batch

The first snapshot with eligible bids writes `first_batch.json` in `data/gold/bid/prospective/bid_v3_20261201_112946_v31/`. It holds, per group:
- counts;
- min, median and max of the prediction time, inputs-available time and deadline;
- the bundle ID and hashes;
- five example bids.

## Checks run 2026-12-01

- **Dry run** (`inspected`): pre-freeze window 2026-11-29 14:00 Kyiv to 2026-12-01 21:30. Written to the scratchpad only, not to the prospective folder.
  - Price quotations: 5,318 scored; 2,102 eligible; 3,216 already decided when first seen.
  - Auctions: 1,089 scored; 895 eligible; 194 already decided.
  - Price unavailable: 0 and 0 (1 auction bid out of range).
  - Median deadline to inputs available: 10.1 h. Inputs before the deadline: 0. The `first_fetched` join had 0 nulls.
  - This dry run lagged up to 2 days. Daily runs should miss fewer.
- **Caveat** (`inspected`): eligibility (undecided when first seen) over-represents slower-deciding lots, most of all among price quotations. The decision report states its results as conditional on that.
- **Production snapshot 20261201193358** (via the registered task): 0 bids. The last feed refresh (03:14 EST) predates the freeze. Repeated daily and weekly starts were no-ops.
- **Tests:** 46 offline tests pass (`analysis/tests/test_bid_engine.py`).

## Timing groups (B1 v3.2 section 11, added 2026-12-01)

**In each prediction file:**
- `predicted_at_utc` is the real scoring time, catch-up runs included.
- `price_first_available_utc` is the first fetch carrying that bid's scored price.
- `history_cutoff_utc` is the deadline.
- `timing_at_scoring` is one of: `pre_deadline`, `post_deadline_pre_decision` (provisional), or
  `after_decision_or_uncertain`.

**In each ledger entry**, per procedure group:
- `scored_by_timing`;
- `pre_deadline_verified`.

**Daily log lines** state all three counts. **Alerts** list the pre-deadline count of each snapshot.
**`first_batch.json`** shows `scored_before_deadline_verified` and `scored_by_timing` per group.

**Weekly join.** Each lot's first decision timestamp (UTC) is taken from every fetched version, along with its source
(award, cancellation or tender unsuccessful) and `decision_date_lost`. The report then lists `timing_groups` per
procedure, and the release counts use only `pre_deadline` and `post_deadline_pre_decision`.

**From the feed, `pre_deadline` is 0 by construction:**
- open tenders are never fetched;
- Prozorro withholds bids until the deadline;
- history is cut at the deadline.

Console capture is assessed in `B9_console_capture_assessment.md`.

### Dry run of the timing groups (2026-12-01, `inspected`, scratchpad output only)

Pre-freeze window 2026-11-29 14:00 to 2026-12-01 21:53 Kyiv, scored up to 2 days late. The pipeline ran snapshot, then
outcomes, then report.

| | pre_deadline | post_deadline_pre_decision | after_decision_or_uncertain |
|---|---|---|---|
| Price quotations | 0 | 2,095 | 3,223 |
| Auctions | 0 | 895 | 194 |

**Input availability.** All 6,407 bids had a price-availability time, and none before its deadline. No prediction was
saved before a deadline.

**Decision timestamps.**
- Lots: 3,222, of which 1,608 resolved.
- No resolved lot lacked a decision time. Sources: award 1,612, cancellation 2; the remaining 1,608 lots have no
  decision yet.
- 13 lots had a decision date lost to a later award cancellation.
- 6 unresolved lots already had a decision before scoring (a disqualification). Their 7 price-quotation bids moved
  from group 2 to group 3.
- Median deadline-to-first-decision time: 8.1 h.

**Report.** Group-2 bids had no resolved outcomes yet, because the join ran minutes after scoring. The report shows 0
counted resolved bids and "enough evidence: no". `current.json` was unchanged throughout.
