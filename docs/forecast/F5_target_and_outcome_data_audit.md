# F5. What the forecast predicts, and how good the outcome data are

24 November 2026. No model rerun. Sources: `forecast_audit.py` → `data/gold/forecast/audit.json` (queries in its
`log`); `amcu_point_in_time.py` → `data/gold/forecast/amcu_point_in_time.json` (section 3, when complete).

## 1. The target, precisely

The source is the data.gov.ua dataset `1b98d102-0b52-44ba-882f-5f6a559ff81c`, weekly files titled "Зведені
відомості АМКУ станом на DD.MM.YYYY". Each row lists a business **held liable by an AMCU body for
anticompetitive concerted actions that distorted tender results** (the list buyers check under Article 17 of the
procurement law), with the decision number and date, the AMCU body, and court-case fields when the decision was
appealed.

| Question | Answer from the data |
|---|---|
| Mention, investigation, finding or sanction? | **A finding of liability for bid rigging in an AMCU decision** (administrative board of a territorial office, numbers ending "р/к"). Not a mention, not an investigation. |
| Penalty amount | not in the register (`unavailable`) |
| Other competition-law violations | not in this register (`unavailable`) |
| Investigations opened | not observable (`unavailable`) |
| Appeals | court text for 424 of 6,929 rows: upheld 358, annulled 34, closed 12, unclear 18, remanded 2; 6,505 with no court record |
| Respondents per decision | 2 in 2,899 decisions, 1 in 335, 3 or more in 202 (one decision names 76) |

**So the forecast's event is "named as liable in an AMCU bid-rigging decision".** It is a finding by the
regulator, open to appeal; 34 findings were later annulled in court. It is not a penalty, and not a court-final
judgment. The product's wording ("names a company in a decision on anticompetitive concerted actions") is
accurate; "sanction" should be read as "finding of liability".

## 2. Outcome data quality (`audit.json`)

**Publication lag is short, except for 2022.** First weekly snapshot listing a row minus its decision date (rows
decided after the first snapshot, June 2021; 4,545 rows):

| Decision year | Rows | Median days | 90th percentile |
|---|---:|---:|---:|
| 2021 | 319 | 5 | 25 |
| 2022 | 178 | **204** | **277** |
| 2023 | 611 | 6 | 46 |
| 2024 | 1,125 | 4 | 6 |
| 2025 | 1,362 | 4 | 7 |
| 2026 | 950 | 4 | 6 |

Overall 92% are listed within 30 days and 95% within 60. 2022 decisions (wartime) appeared about seven months
late. **Consequence:** fold A's training labels (cutoff 1 Jan 2023) count 2022 decisions that were not public
until mid-2023. That look-ahead is real for fold A and negligible for later folds.

**The January-February 2026 gap is in the published register itself:** 6 rows dated Jan-Feb 2026 appear in any
snapshot, across 32 snapshots published after March 2026. The loader did not drop them; AMCU either issued
almost no such decisions or did not list them. Either way, outcome windows that include those months are
genuinely low.

**Enforcement intensity moves a lot, with a strong first-quarter dip.** Companies named within 3 months, per
1,000 eligible companies:

| Prediction date | Q1 | Q2 | Q3 | Q4 |
|---|---:|---:|---:|---:|
| 2021 | 0.53 | 0.90 | 0.94 | 1.26 |
| 2022 | 0.07 | 0.00 | 0.42 | 0.82 |
| 2023 | 0.45 | 1.10 | 1.71 | 1.71 |
| 2024 | 0.39 | 2.29 | 2.59 | 2.99 |
| 2025 | 1.04 | 4.83 | 3.15 | 2.76 |
| 2026 | 0.81 | 6.04 | | |

**Consequence for calibration:** the recalibration used by runs 1-3 matches the predicted rate to the last two
training dates (always a Q3 and a Q4). Applied to a Q1 prediction date, it over-predicts; applied to Q2 in a
rising year, it under-predicts. Part of the 0.27-2.33 range is this seasonal and trend mismatch, not the
company model. Section 4 tests that.

**Monthly decisions, companies named:** 2025-06 164; 07 98; 08 110; 09 130; 10 94; 11 60; 12 72; 2026-01 2;
02 3; 03 68; 04 134; 05 163; 06 209; 07 102; 08 108; 09 84.

## 3. Point-in-time register (pending `amcu_point_in_time.py`)

Rebuilt from the weekly snapshots: first and last sighting, gaps, retrospective additions, court-status changes,
rows dropped before ageing out, and how fast each month's decisions are complete (the outcome-maturation period
per horizon).

## 4. Where the calibration problem lies (to test after point-in-time labels)

| Candidate cause | Evidence so far | Test |
|---|---|---|
| Outcome data (reporting delay) | short except 2022; Jan-Feb 2026 gap is real | relabel with first-seen dates; measure the change in predicted/observed |
| Evaluation (immature or overlapping windows) | cohorts overlap; the 24-month cohort is complete only to 2024-07 | report only matured windows; cluster by decision |
| Model (baseline hazard) | Q1 dip and a threefold trend; recalibration copies the last two quarters | baseline with quarter-of-year and trend terms, forecast from known data only; compare with oracle intensity |
| Sampling | 8% of 2025-fold training rows selected on future events | resample on events known at each cutoff |

## 5. Production population and drift (`audit.json`, N)

- **Why 27,974 vs 41,721:** the panel is a case-cohort sample over 22 dates (every company ever named plus a
  fixed 20% of the rest), so 27,974 counts distinct sampled companies across dates. The score file is the full,
  unsampled population on one date. Both come from the same SQL; only the sampling filter differs. On
  1 Apr 2026 the sample's weighted size is 41,573, against 41,721 scored.
- **Drift against training dates 2021-2024 (standardized difference; PSI):**
  - value won: +0.43; 0.17
  - win rate: +0.35; 0.13
  - rivals already named: +0.37
  - company age: +0.28; 0.07
  - bids: +0.19; 0.02
  - Value drift partly reflects inflation, and rivals-named drift reflects more enforcement.
  - 1-3% of production companies fall outside the training range on a given feature.
  - The top industry (CPV 45, construction) is 12.7% of production against 17.8% of training rows.
- **Source freshness (24 Nov):**
  - bids (dated table) to 17 Apr 2026
  - bids, contacts and officers (live tables) to 29 Jul 2026
  - AMCU decisions to 24 Sep 2026
  - **state-audit conclusions to 18 May 2026**
