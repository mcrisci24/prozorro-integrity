# C23. Do the state's own risk indicators find violations?

`reproduced`, 2026-11-24. Script: `analysis/studies/10_official_indicators/official_indicators.py`
(`py -3.12 analysis/run.py official_indicators`). Output: `data/gold/official_indicators.csv` and `.json`.
First query `01c8a0fc-0104-35ea-001b-805b0203495a`; all six are logged in the JSON.

Indicator names come from Prozorro's public code, `github.com/ProzorroUKR/prozorro-risks`
(commit 03c9920, 5 Oct 2026). The pre-2022 `RISK1/RISK2` codes are not in it and are shown by code.

## Short answer

**Most official indicators do not find violations more often than ordinary audits do.**

- **Most fail:** of 48 indicators with 30+ concluded DASU audits, only **3** find a violation more
  often than same-year audits opened with no indicator. **19 find violations less often**, and
  26 show no clear difference (Holm-corrected binomial tests). Median lift: 0.90.
- **Overall:** audits that carried any indicator found a violation in 64.3% of cases, against
  72.2% expected from same-year audits without one.
- **The one current indicator that clearly works** is `sas24-3-10`: the winner was not rejected
  although it failed to publish required documents. It found a violation in 87.5% of 1,201
  audits, against 64.8% (1.35x, Holm p ≈ 6e-70). In 43.6% of its coded audits the violation was
  "a bid that should have been rejected".
- **The most-used current indicator does worse than average.** `sas24-3-2` fires when at least two
  bids other than the winner's are rejected. It accounts for 2,799 audits, the most of any
  indicator, and found a violation in 44.4% against 64.4%.
- **But it finds what it targets.** Unlawful rejection turned up in 10.8% of its coded audits,
  against 1.1%. The rejection indicators steer auditors to that specific violation.
- **Our own "cheapest bid lost" rule** is no better than the state's rejection indicators at this:

  | Rule | Unlawful rejection, of coded audits |
  |---|---|
  | `sas-3-2` (all bids but the winner's rejected) | 28.2% |
  | `sas-3-5` (two or more bidders rejected) | 18.3% |
  | `sas24-3-5` (two or more rejected without the 24-hour fix) | 12.7% |
  | **Our "cheapest bid lost"** | **11.1%** |
  | `sas24-3-2` (two or more bids besides the winner's rejected) | 10.8% |
  | Baseline | 1.1% |

  Our rule's strength is reach and money, not precision: it covers every fully priced lot and puts
  a hryvnia amount on each case.

## Method

DASU's monitoring records (`PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS`, 76,000
monitorings, 2018 to 2026) keep the indicator IDs that fired on each monitored tender. They come
from three generations of the system:

- `RISK1/RISK2`, 2018 to 2023;
- `sas-3-*`, 2023 to 2024;
- `sas24-3-*`, from November 2024, set by Ministry of Finance Order No. 476 of 27 Sep 2024.

For each indicator:

- **Violation rate:** the share of its concluded audits where DASU found a violation, compared
  with audits that carried no indicator **in the same years**. Each indicator's baseline is
  weighted by its own mix of years, because DASU's overall finding rate falls from about 91%
  (2019) to about 63% (2024 to 2026).
- **Violation type:** the share of its coded audits that recorded unlawful rejection or "should
  have been rejected". DASU recorded violation codes only in 2020 to 2024.
- **AMCU follow-up:** for audits opened 2019 to 2023 (so two full years of AMCU decisions follow),
  the share whose winning bidder was sanctioned for bid rigging within 730 days.

## Results by indicator (30+ concluded audits)

### 2024 set (current)

| Indicator | What it flags | Audits | Violation found | Same-year baseline | Lift | Unlawful rejection* |
|---|---|---:|---:|---:|---:|---:|
| sas24-3-10 | Winner not rejected although it failed to publish required documents | 1,201 | **87.5%** | 64.8% | **1.35** | 2.4% |
| sas24-3-4 | Price raised and term changed more than once in 90 days | 134 | 67.2% | 65.4% | 1.03 | 0% |
| sas24-3-14-1 | No open tender for goods or services worth 400k UAH+ a year | 200 | 63.5% | 62.7% | 1.01 | 0% |
| sas24-3-7 | Works contract completed under 60 days after signing | 808 | 61.5% | 64.4% | 0.96 | 0% |
| sas24-3-2-1 | At least two bids other than the winner's rejected (works) | 439 | 56.9% | 63.6% | 0.90 | 2.9% |
| sas24-3-11-1 | Contract signed outside the e-system after an open tender | 86 | 57.0% | 65.3% | 0.87 | 0% |
| sas24-3-1 | Complaints-body decision not carried out on time | 68 | 52.9% | 65.1% | 0.81 | 0% |
| sas24-3-5 | At least two bidders rejected without the 24-hour chance to fix errors | 1,090 | 45.8% | 65.2% | **0.70** | **12.7%** |
| sas24-3-2 | At least two bids other than the winner's rejected (goods, services) | 2,799 | 44.4% | 64.4% | **0.69** | **10.8%** |
| sas24-3-15 | At least two bidders rejected while a complaint was pending | 201 | 40.8% | 65.1% | **0.63** | 5.6% |
| sas24-3-9 | Bidder re-awarded after the complaints body ruled against it | 633 | 40.0% | 65.3% | **0.61** | 1.4% |
| sas24-3-14-2 | No open tender for works worth 1.5M UAH+ a year | 93 | 37.6% | 62.7% | **0.60** | 0% |

\* Of coded audits. The current set overlaps the coded years only in late 2024.

Bold lifts differ from 1 at Holm p < 0.05. AMCU follow-up is not yet possible for this set.

### 2022-23 set

| Indicator | What it flags | Audits | Violation found | Baseline | Lift | Unlawful rejection | Winner later sanctioned by AMCU (baseline 4.6%) |
|---|---|---:|---:|---:|---:|---:|---:|
| sas-3-4 | Unit price changed more than once in 90 days | 54 | 83.3% | 64.0% | 1.30 | 0% | 0 of 8 |
| sas-3-3 | One supplier under 4+ item codes | 372 | 54.3% | 63.4% | 0.86 | 2.0% | 3.8% (n=80) |
| sas-3-2 | Every bid but the winner's rejected | 73 | 53.4% | 64.3% | 0.83 | **28.2%** | 8.3% (n=36) |
| sas-3-6 | Expected value inflated (award 30%+ below it) | 625 | 48.6% | 63.8% | **0.76** | 6.2% | **9.9%** (n=203) |
| sas-3-5 | At least two bidders rejected | 506 | 47.4% | 64.1% | **0.74** | **18.3%** | **9.7%** (n=216) |
| sas-3-9 | Bidder re-awarded after a complaints-body ruling | 187 | 46.0% | 64.0% | **0.72** | 1.2% | **14.3%** (n=77) |
| sas-3-8 | 24-hour fix used after a complaints-body ruling | 89 | 43.8% | 63.9% | **0.69** | 2.6% | 6.1% (n=33) |

The AMCU rates are indicative only: the samples are small and untested.

### Pre-2022 set (codes only)

- **29 indicators were scored.**
- **Two beat the baseline:** `RISK-1-18` (100% vs 77.8%, n=54) and `RISK1-12` (99.3% vs 91.4%,
  n=276).
- **Seven fall below it,** for example `RISK2-17_2` (68.4% vs 90.4%, n=206) and `RISK-2-15`
  (51.5% vs 76.6%).
- **AMCU follow-up** for this set sits near its 3% baseline throughout.
- The full table is in `data/gold/official_indicators.csv`.

## What limits this

- **Precision when audited, not prevalence.** Only monitored tenders carry indicator IDs, so this
  cannot say how often an indicator fires across all tenders.
- **The baseline is not random.** Audits without an indicator were opened for fiscal reasons, on
  complaints or after media reports. Those triggers carry their own information, so beating them
  is a high bar. A lower violation rate can also mean an indicator targets a narrower issue.
- **"Any violation" is broad.** DASU finds something in 63-91% of audits, much of it procedural.
  The violation-type columns matter more for the rejection indicators.
- **Codes stop at the end of 2024,** so the current set's violation types rest on late-2024 audits
  only (for example 637 coded audits for `sas24-3-2`, 18 for `sas24-3-15`).
- **Indicators overlap.** One audit can carry several, and each is counted for each.

## What this changes

1. **A concrete offer to DASU and donors:**
   - which official indicators earn their place: `sas24-3-10` clearly, the rejection indicators
     for unlawful rejection;
   - which do not: 19 find violations less often than ordinary audits.
   No other tool reviewed (P10, free-alternatives comparison) reports this.
2. **Our own claims.** "Cheapest bid lost" should be presented as equal to, not better than, the
   state's rejection indicators at finding unlawful rejection. Its value is that it covers every
   priced lot and quantifies the money.
3. **Next.** The same test on all tenders needs indicator results for unaudited tenders.
   Prozorro's risk service computes them, but its API is on a Ukrainian government host this
   machine cannot reach. Computing the simpler rules ourselves from bids is possible (for example
   `sas24-3-2` and `sas24-3-5`).

## Correction, 24 November 2026

This write-up is kept as published. Its figures are corrected as follows: rates of unlawful rejection here are shares of audits that found a violation (2020-24), not of all audits. On all concluded audits the cheapest-bid-lost rate is 6.4%, not 11.1%. The indicator rankings are unaffected because every rate uses the same base. Full history: `docs/CORRECTIONS.md`.
