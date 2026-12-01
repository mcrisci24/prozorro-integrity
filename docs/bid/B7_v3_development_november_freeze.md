# B1 v3: development comparison, freezes and the November check (2026-12-01)

Protocol: `B1_validation_protocol_v3.md` (committed 1905fa0, locked 6f311d4, v3.1 revision 0ce7836). Availability
audit: `B6_availability_audit.json`. Console: unchanged, relative only (`current.json` hash 240c4d796bbaf4d1 before
and after every step).

## Development comparison (deadlines 2026-07-01 to 2026-10-31, 341,756 resolved bids; training ends 2026-07-01)

Experiment `data/gold/bid/experiments/bid_v3_20261201_112946_development/`. Late labels removed: 5,273 (dev cutoff),
5,413 (production cutoff 2026-11-01).

| stage | candidate | log loss | ROC AUC | pred/obs | slope | intercept |
|---|---|---|---|---|---|---|
| final | a: frozen v2 | 0.5690 | 0.7781 | 0.893 | 0.892 | +0.235 |
| final | b: frozen + Platt | 0.5624 | 0.7781 | 0.957 | 0.931 | +0.093 |
| final | b: frozen + isotonic | 0.5626 | 0.7780 | 0.957 | 0.926 | +0.092 |
| final | c: refit, none | 0.5604 | 0.7819 | 0.933 | 0.908 | +0.146 |
| final | **c: refit + Platt (chosen)** | **0.5572** | 0.7819 | 0.991 | 0.942 | +0.014 |
| final | c: refit + isotonic | 0.5576 | 0.7818 | 0.992 | 0.939 | +0.013 |
| initial | a: frozen v2 | 0.5661 | 0.7774 | 0.925 | 0.887 | +0.159 |
| initial | b: frozen + Platt | 0.5660 | 0.7774 | 0.918 | 0.922 | +0.183 |
| initial | b: frozen + isotonic | 0.5662 | 0.7773 | 0.918 | 0.919 | +0.183 |
| initial | c: refit, none | 0.5589 | 0.7834 | 0.931 | 0.919 | +0.154 |
| initial | **c: refit + Platt (chosen)** | **0.5558** | 0.7834 | 0.971 | 0.993 | +0.070 |
| initial | c: refit + isotonic | 0.5560 | 0.7834 | 0.971 | 0.987 | +0.070 |

Chosen by the locked rule (lowest log loss; within 0.002 the simpler). Rebuilt with data through 2026-10-31 and
outcomes published before 2026-11-01; frozen as `bid_v3_20261201_112946` at 2026-12-01 16:39:44 UTC.

## November check (retrospective, secondary; run once on the first freeze)

Experiment `bid_v3_20261201_112946_november_retrospective`.

| stage (scope) | resolved bids | unresolved lots | resolved lot share | ROC AUC [CI] | pred/obs [CI] | slope | calibration (v3) | ranking (as then defined) |
|---|---|---|---|---|---|---|---|---|
| final (price quotations) | 59,857 | 367 | 98.6% | 0.778 [0.774, 0.782] | 0.969 [0.962, 0.976] | 1.116 | pass | fail |
| initial (auction procedures) | 24,781 | 2,947 | 85.2% | 0.772 [0.766, 0.777] | 0.944 [0.936, 0.953] | 1.137 | pass | fail |

Every procedure and new / returning slice was inside its calibration bound (0.93-0.97). Ranking failed only because the
comparator was the post-bid price position (whether the bid turned out lowest), which no pre-bid model can beat
(differences -0.148 to -0.139 and -0.069 to -0.053 AUC). All-loss sensitivity: calibration held for price quotations
and failed for auctions, where 14.8% of lots were still unresolved.

## Change prompted by November, and the final freeze

Logged as B1 v3.1 (protocol section 10, `CORRECTIONS.md`): the ranking comparator is a pre-bid price-only M1 fitted on
the same production training rows. Model files unchanged (byte-identical). Re-frozen as
`bid_v3_20261201_112946_v31` at **2026-12-01 16:44:22 UTC** (protocol sha 03fcd366..., git 6dfcc5e). November is not
evidence for the revised rule and was not re-scored under it. Prospective eligibility: bid deadlines after that
timestamp to 2027-01-31; decision 2027-04-01. First snapshot (2026-12-01 16:44 UTC): 0 eligible bids.
