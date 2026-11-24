# P11. Validation audit: four problems in our own claims

**Found:** 24 November 2026, while auditing every risk indicator for the full assessment
(`docs/strategy/assessment_2026-11-24.md`, section 1).
**Status:** corrected on 24 November 2026 in the pitch, scorecard brief, X-ray tiles (dashboard and platform), market
segments and C21-C23 notes; history in `docs/CORRECTIONS.md`. The video script (Claude Doc) was corrected in place (revision 45).

## 1. "Unlawful rejection 11.1%" uses the wrong denominator. `contradicted`

In C21, C22 and C23, "coded" means `ARRAY_SIZE(violationType) > 0`. That is true exactly when DASU
found a violation (checked against `violationOccurred` for every year, 2018-2026: identical counts).
So 11.1% is the share **of audits that found some violation**, not of audited tenders.

Monitorings 2020-2024, tenders where the cheapest bid lost (query
`01c8a132-0104-35ea-001b-805b020349ba`):

| | Concluded audits | With a violation | Unlawful rejection | Of audits with a violation | Of all concluded audits |
|---|---:|---:|---:|---:|---:|
| Cheapest bid lost | 4,604 | 2,667 | 295 | 11.1% | **6.4% (1 in 16)** |
| Cheapest bid won | 4,518 | 2,971 | 3 | 0.1% | 0.1% (1 in 1,506) |

**Wrong in:**

- the pitch docx: "one in nine audited tenders where the cheapest bid lost";
- the video script: its plain-numbers table;
- the scorecard brief: rejection-indicator rates are "of coded audits", accurate but undefined;
- the X-ray tile and queue figure: "11.1% of audited tenders with this sign";
- C22 and C23.

## 2. The money estimate is overstated about twofold. `contradicted`

C22 divided the confirmed overpayment by the gap in audits **with a violation**. With all concluded
audits as the denominator (query `01c8a133-0104-35ea-001b-805b020349be`):

| Measure | Published | Corrected |
|---|---|---|
| Pooled share of the gap confirmed as unlawful rejection | 21.9% | **10.8%** |
| New overpayment in never-audited tenders, a year | ₴140-674M ($3-15M) | **₴66-338M ($1.5-7.5M)** |
| Corrected at DASU's recorded rate (26%) | ₴37-176M ($0.8-3.9M) | **₴17-89M ($0.4-2.0M)** |

The same discount (¼ to 1) and the same removal of the largest case apply. The pitch docx, the video
script and C22 carry the published figures.

## 3. The linked-bidder tile cites a cross-sectional figure. Overstated.

| Figure | Design | Rate | Risk ratio |
|---|---|---|---|
| On the tile (C17): both firms ever sanctioned by AMCU | contacts and sanctions from any period | 20.4% [14.6-27.8] vs 1.1% | 18.6 |
| Forward test (C19 D): contact tie from bids before 2023, first sanction 2023 or later | out of time | 9.8% [8.3-11.7] vs 3.3% | **3.0 [2.5-3.5]** |

The tile, the pitch and the video script should use the forward figure.

## 4. The state-auditor tile does not separate "audited, nothing found" from "in progress"

A concluded audit with no violation shows as "watch", the same state as an audit still running.
"Not audited" correctly shows "no record". It should show "clear: audited, no violation found".

## Also noted (not errors, but they need stating)

- **The flag is partly mechanical.** "Cheapest bid lost" has 99% recall and a risk ratio of 114
  against unlawful rejection partly by construction: an unlawful rejection usually requires a
  cheaper bid to have been rejected. Precision (6.4% of concluded audits) is the meaningful number.
- **The favored-supplier signals are in-sample.** The buyer and officer favored-supplier tests flag
  favoritism from the same wins whose audits are then scored. They have no out-of-time test.
  (Now tested: Part 2, S4.)

---

# Part 2. Audit results on the dated tables (24 November 2026)

Script: `analysis/studies/11_validation_audit/validation_audit.py`. Output: `data/gold/validation_audit.json`
(every query ID, duration and row count is in its `log`). Tables: bids `MC_V_LOT_BIDS_UNMASKED` (5 Nov 2026
build, bids 31 Dec 2019 to 17 Apr 2026), contacts V20261106, officers V20261107, AMCU decisions V20261029,
DASU monitorings as loaded (76,000). All `reproduced` unless marked.

## S1. Cheapest bid lost vs unlawful rejection: exact counts (query `01c8a1ac-0104-33df-001b-805b0203f2a2`)

| Denominator | Cheapest bid lost | Cheapest bid won | Ratio [Katz 95%] | Ratio, buyer-clustered bootstrap (3,784 buyers) |
|---|---|---|---|---|
| All concluded audits | 295 / 4,604 = **6.41%** [5.74-7.15] | 3 / 4,518 = 0.07% | **96.5** [31.0-300.7] | [34.9-304.2] |
| Audits with a violation | 295 / 2,667 = 11.06% [9.93-12.31] | 3 / 2,971 = 0.10% | 109.5 [35.2-341.2] | |

- **114 vs 96.5 reconciled.** 114 = (295/2,667)/(3/3,088): violation-found denominators on the live table of
  19-24 Nov, where the unflagged count was 3,088. On the dated table the same definition gives 109.5; the
  correct definition (all concluded audits) gives 96.5. Use 96.5 with its interval, and lead with the
  precision (6.4%), not the ratio: three unflagged cases make the ratio's interval span a factor of ten.
- **Dependence.** No single buyer holds more than 1.7% of the flagged findings; buyer clustering barely
  widens the rate interval (5.69-7.23%).
- **Time.** 279 of the 295 flagged findings are from 2023-2024 audits (3, 9, 4 in 2020, 2021, 2022). The
  precision is a 2023-24 figure.

## S2. Audit status at row level (query `01c8a1ac-0104-33df-001b-805b0203f2a6`)

| status | conclusion | violationOccurred | violationType | rows | class |
|---|---|---|---|---:|---|
| addressed | yes | true | non-empty | 49,472 | violation found |
| completed | yes | true | non-empty | 4,280 | violation found |
| declined | yes | false | null | 14,745 | concluded, no violation |
| closed | yes | false | null | 6,637 | concluded, no violation |
| active | no | null | null | 863 | in progress |
| stopped | no | null | null | 3 | stopped, no conclusion |

**Zero rows disagree** (violationOccurred true with an empty or null type, or false with a type). No empty
arrays exist. The product classes are: no audit record / in progress / stopped / concluded, no violation
found / violation found. "Concluded, no violation found" is a finding about the stages DASU examined, not a
clearance of the tender. Since 2025, DASU records almost every violation as `other` (9,115 of 9,121 codes):
specific codes such as unlawful rejection exist only for 2020-2024 audits.

## S3. Linked bidders, forward in time (query `01c8a1ac-0104-3912-001b-805b0204233a`)

Firms with bids before 2023, never sanctioned before 2023: 46,562; first AMCU decision 2023 or later:
1,627 firms in 1,096 decisions. The decision-clustered bootstrap treats co-defendants as one cluster.

| Tie (from bids before 2023) | Sanctioned / firms | Untied | Ratio [Katz] | Decision-clustered |
|---|---|---|---|---|
| Shared contact with a rival | 117 / 1,188 = 9.85% | 1,510 / 45,374 = 3.33% | 2.96 [2.47-3.54] | [2.35-3.60] |
| Shared owner (EDR of 2026, look-ahead) | 44 / 332 = 13.3% | 3.42% | 3.87 [2.93-5.12] | [2.70-5.15] |
| Quiet pair | 435 / 6,557 = 6.63% | 2.98% | 2.23 [2.00-2.48] | [1.97-2.51] |
| Any tie | 551 / 7,740 = 7.12% | 2.77% | 2.57 [2.32-2.84] | [2.30-2.88] |

The owner tie uses the 2026 registry snapshot: owners recorded after 2022 leak into a "pre-2023" feature, so
it is a sensitivity figure, not a clean forward result. The contact screen counts service contacts over all
years (minor look-ahead).

## S4. Favored suppliers, rolling out of time (queries `S4 ...` in the JSON log)

Flags from bids before 1 January T only; outcome = DASU "should have rejected the winner"
(`corruptionAwarded`) among concluded audits of year-T tenders at the same buyers or officers.

| Unit | Favored, pooled 2021-24 | Others | Ratio [Katz] | Unit-clustered |
|---|---|---|---|---|
| Buyer | 31 / 112 = 27.7% | 381 / 2,105 = 18.1% | 1.53 [1.12-2.09] | **[0.96-2.10]** |
| Officer | 14 / 28 = 50.0% | 109 / 438 = 24.9% | 2.01 [1.34-3.01] | [1.03-3.19] |

- **The buyer signal is not robust out of time.** With buyer clustering the interval includes 1. By origin:
  2021 44% vs 27%, 2022 22% vs 18%, 2023 13% vs 16%, 2024 16% vs 9%. The in-sample figure
  (137 / 251 vs 1,004 / 2,667) should not be cited as predictive. `contradicted` as a forward claim.
- **The officer signal survives narrowly, on 28 audits.** Too few to rely on.
- **Selection.** Favored relationships are audited more often (2021: 10.1% vs 5.4% of tenders; 2022: 14.1%
  vs 6.0%), so conditional rates are not population rates.

## S5. Incremental value among audited tenders (query `01c8a1ad-0104-3536-001b-805b0204128a`)

Concluded audits of tenders in the bid table: 41,120. Train: audits opened 2020-22 (21,221). Test: 2023-24
(19,899). Logistic regression on nested feature sets; PR-AUC differences with a buyer-clustered bootstrap
(500 resamples). This measures **conditional audit yield** (which audited tenders turn out to have a
finding), not population screening.

| Outcome (test base rate) | Basic | + official indicators, audit reasons | + cheapest bid lost | + linked, AMCU history, favored |
|---|---|---|---|---|
| Any violation (64.8%) | AP 0.747, AUC 0.660 | 0.727 (worse) | 0.716 | 0.716 |
| Unlawful rejection (1.54%, 306) | AP 0.049, AUC 0.807 | 0.046 | **0.078, AUC 0.854** (+0.024 to +0.044) | 0.074 (-0.007 to -0.001) |
| Should have rejected winner (26.4%) | AP 0.235, AUC 0.44 | 0.241 | 0.234 | 0.234 |

- **Cheapest bid lost is the only signal that adds measurable value**, and only for unlawful rejection.
  As a single rule: precision 6.6%, recall 91% on the 2023-24 test.
- **Our relationship signals add nothing measurable at the tender level** among audited tenders, mainly
  because they are rare there: shared contact 0.09%, owner pair 0.02%, favored 0.8%, prior AMCU 1.8%.
- **"Should have rejected the winner" is not predictable out of time** from any of these features (AUC
  below 0.5 on the test years): what drove it in 2020-22 reversed in 2023-24.
- **Official indicators and audit reasons do not improve the basic model** for any outcome on the test years.

## S6. What the money estimate can and cannot say (queries `01c8a1ad-...36b62`, `...36b66`, `...4a5e`, `...4a62`)

**What DASU's "elimination" records.** `eliminationResolution` (16,940 monitorings) holds `result`
(completely / partly / none), `resultByType`, a description and a date: DASU's assessment of whether the
**buyer remedied the violation** (cancelled the award, amended the contract), not money recovered. Of the 538
unlawful-rejection findings in 2020-24 audits, 159 are "completely" eliminated, 2 "partly", 6 "none", and
**371 have no resolution recorded**. The "26%" in C22 is a share of the gap among findings, mostly
undocumented; it is not a recovery rate. `contradicted` as a recovery figure.

**Four different quantities**, never interchangeable:

| Quantity | Measured? | Value |
|---|---|---|
| Bid gap: winner's price minus the cheapest bid, flagged tenders never audited, 2023-25 (gap at most 100% of the cheapest) | yes | ₴4.71bn a year |
| Share of audited flagged gap in tenders where DASU confirmed an unlawful rejection | yes, 2020-24 audits | 10.8%, buyer-clustered 95% CI [3.1%-20.8%] |
| Avoidable expenditure (preventable if caught in time) | no | `unavailable` |
| Actually recovered | no | `unavailable`: no data on amounts returned |

**Extrapolation is a scenario, not an estimate.** Audited tenders are selected; applying their rate to
never-audited tenders assumes selection on observables. Scenarios, a year, never-audited flagged tenders:

| Method | No discount | ×½ | ×¼ |
|---|---|---|---|
| Pooled share (10.8%) | ₴510M | ₴255M | ₴127M |
| Post-stratified (buyer kind × value band × bidder count; strata with 30+ audits: 29 of 74) | ₴389M | ₴194M | ₴97M |

The statistical interval for the pooled share alone (3.1-20.8%) spans ₴146M to ₴980M a year before any
selection discount. Defensible wording: "never-audited tenders that look like those where DASU confirmed an
unlawful rejection carry roughly ₴0.1-0.5bn a year of price gap; how much of it is overpayment, avoidable or
recoverable is not measured."
