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

**Publication lag is short in every year.** First weekly snapshot listing a row minus its decision date, all 265
files (rows decided after the first snapshot, June 2021; 4,464 rows; `amcu_point_in_time.json`):

| Decision year | Rows | Median days | 90th percentile | 95th percentile |
|---|---:|---:|---:|---:|
| 2021 | 304 | 5 | 20 | 22 |
| 2022 | 157 | 6 | 11 | 33 |
| 2023 | 589 | 4 | 7 | 10 |
| 2024 | 1,108 | 4 | 6 | 7 |
| 2025 | 1,349 | 4 | 7 | 10 |
| 2026 | 948 | 4 | 6 | 10 |

Overall: median 4 days, 95th percentile 10; 98.9% of a month's findings are listed within 30 days of the month's end.

> **Correction (same day).** An earlier version of this file reported a 2022 median delay of 204 days and said fold A's
> training labels counted 2022 findings that were not public until mid-2023. That was our parser: it skipped 37 of
> the 265 files, 36 of them exactly the September 2022 to May 2023 files (a layout with no company-code column).
> With all files read, 2022 findings were listed in a median of 6 days. The one real hole is in our collection:
> **no snapshot exists between 21 Feb and 1 Aug 2022** (the portal lists no files for that period), so findings
> dated in or before that window cannot be dated more precisely than 1 Aug 2022. Whether AMCU published nothing,
> or published and later removed files, cannot be told from the portal.

**Leakage measured per fold** (reconciles F4, which said publication look-ahead affects every fold, with the first
version of this file, which put it mainly in fold A). Training rows of the point-in-time sample, by fold cutoff
(`data/gold/forecast/leakage_by_fold.json`):

| Fold (cutoff) | Training events, decision-date rule | Listed only after the cutoff | Rows whose co-bidder history changes | Original sample: rows chosen by later findings |
|---|---:|---:|---:|---:|
| A (2023-01) | 702 | 33 (4.0%) | 0.44% | 12.5% |
| B (2024-01) | 1,754 | 43 (2.4%) | 0.41% | 11.1% |
| final (2025-01) | 2,980 | 0 | 0.44% | 8.0% |
| fresh (2025-10) | 4,624 | 56 (1.2%) | 0.57% | 4.5% |

- Publication look-ahead exists in every fold but is small: at most 4% of training events, and under 0.6% of
  rows for any history feature (own prior findings: under 0.04%).
- The future-informed sample is the larger issue, at 4.5-12.5% of training rows.
- Appeal and review status are not used anywhere (tested). Court outcomes appear a median of 468 days after the
  decision, so using them would be strong look-ahead.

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

## 3. Point-in-time register (`amcu_point_in_time.py`, all 265 files)

| Item | Value |
|---|---|
| Files | 265 read (0 unreadable): 228 with company codes, 36 without codes (Sep 2022 to May 2023), 1 older layout (Jun 2021) |
| Rows from files without codes | 42,537 matched to a code by decision number, date and company name; 5 unmatched and excluded; ambiguous name keys excluded |
| Snapshot dates | 252 distinct dates, 14 Jun 2021 to 28 Sep 2026. Gaps over 10 days: Oct 2021 (23 days), **21 Feb-1 Aug 2022**, two of 14 days around Jan 2026 |
| Register entries (company, decision date, number) | 5,965: 2,872 decisions, 4,859 companies |
| Left-censored (first listed in the first snapshot) | 1,501 entries; their first sighting is an upper bound |
| Retrospective additions (listed more than a year after the decision) | 32 (mostly 2019-2020 decisions) |
| Entries missing from some snapshots between first and last sighting | 49 |
| Removed before the three-year window would expire | 341 |
| Entries with an AMCU review decision recorded | 154 |
| Appealed in court | 451: upheld 366, annulled 47, closed 11, remanded 5, unclear 21; 91 changed status over time |
| Agreement with the warehouse table | all 5,745 (code, decision date) keys of MC_AMCU_DECISIONS_V20261029 found; none extra |
| Loaded | `PROZORRO.DEV.MC_AMCU_PIT_V20261124`, 5,965 rows (query `01c8a21b-0104-3536-001b-805b02041332`) |

**Which outcomes can be modeled:**

- **Liability findings:** yes; this is the primary target.
- **Findings upheld on appeal:** only for old findings. Court outcomes arrive a median of 468 days later, so a
  "confirmed" target is unknown for most findings of the last two years.
- **Penalties:** not in the register (`unavailable`).
- **First vs. subsequent findings:** the first is observable. Subsequent findings are rare: 80 to 90 test events per
  fold.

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
