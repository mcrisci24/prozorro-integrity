# P11. The four numbers on the closing slide, verified

30 November 2026. Script `analysis/studies/13_money_outcome/closing_claims.py` (in `run.py`, warehouse).
Output `data/gold/money/closing_claims.json`.
Queries:
- newcomer `01c8bf24-0204-4249-001b-805b020934ae`;
- pairs `01c8bf24-0204-42ad-001b-805b020951fa`;
- timing `01c8bf24-0204-42ad-001b-805b020951fe`.

Slide: `deliverables/Prozorro_Final_Presentation.pptx`, slide 10. It is now titled **"Who would pay for this, and
why"**, because none of the four numbers measures money saved.

All four numbers reproduce (`reproduced`). None is a measured saving, a reduced loss or an improved return: no customer
has used the checks. The slide and its notes now say so.

## 1. "57% vs 25%" (lenders and guarantors: counterparty check)

| | |
|---|---|
| Outcome | Public-contract revenue the next year below 20% of this year's (an 80%+ fall; leaving public work counts) |
| Population | Companies (8-digit codes, no sole traders) with at least 1M UAH of awarded public contracts in the year (GOLD, nominal UAH, by tender creation year) |
| Timeframe | Test years 2023 and 2024; outcomes measured in 2024 and 2025 |
| Validation | Temporal holdout: one logistic regression fitted on 2017-2022, applied once to 2023-2024 (ROC AUC 0.736). "High band" = top 10% of test predictions |
| Result | 2,257 of 3,945 high-band company-years collapsed: **57.2%** (95% CI 55.6-58.9%, bootstrap over companies) |
| Baseline | All 39,441 test company-years: **25.3%** (24.8-25.8%). Difference +31.9 points (30.4-33.4) |
| By year | 2023: 58.8% (2,088) vs 27.7%. 2024: 55.4% (1,857) vs 22.8% |

**Limitations:**
- A revenue collapse is not a default or a credit loss; there are no loan outcomes in the data.
- Some collapses are benign: a project ends, or a firm leaves public work.
- Public revenue only, not total revenue.
- The band is relative within the cohort.
- The signal is mostly business: few contracts, dependence on one buyer, a sudden revenue spike. The integrity signals add +0.005 AUC.

## 2. "34% vs 15%" (bidders: bid or no bid)

| | |
|---|---|
| Outcome | The lowest-priced bid on the lot did not win |
| Population | Competitive lots in the live lot-bid table with 2+ bids, every bid priced and a recorded winner; 17,898 buyers. "Never awarded" = the cheapest bidder had no recorded win at this buyer dated before the lot |
| Timeframe | Lot dates 2019-2026 |
| Validation | Descriptive national rates, no model, no holdout |
| Result | 220,511 lots with a new cheapest bidder: **33.5%** lost (33.0-34.0%, bootstrap over buyers) |
| Baseline | 165,615 lots with a familiar cheapest bidder: **15.2%** (14.6-15.7%). Ratio 2.2 (2.14-2.28) |
| By year (new vs familiar) | 2020 25.1% vs 8.1%; 2021 28.6% vs 8.5%; 2022 32.7% vs 10.3%; 2023 36.7% vs 16.9%; 2024 35.2% vs 16.7%; 2025 35.1% vs 16.8%; 2026 31.2% vs 16.6% |
| By procedure (new vs familiar) | aboveThreshold 36.0% vs 16.6%; aboveThresholdUA 26.6% vs 8.0%; aboveThresholdEU 7.8% vs 3.4%; belowThreshold 29.3% vs 15.8% |

**Limitations:**
- **Not causal.** Newcomers fail qualification and paperwork more often, and some procedures weigh non-price criteria.
- **Stored prices may be the final prices after an auction.** The bid-engine audit is checking this.
- **"Familiar" uses tender dates with no lag**, so a win not yet public can count.
- **Left-censored.** Wins before the table starts (2019-2020) are invisible, so early "new" firms include some that were not new.
- **Missing procedures.** The lot-bid table holds prices only for tenders with a `lots` array (see `docs/bid/B0_data_audit.md`, section 1), so price quotations and other tenders without lots are not in this population.
- **The slide's wording is an approximation.** "Never awarded the firm a contract" means "no earlier win at this buyer in our data".

## 3. "55% vs 29%" (investors: due-diligence report)

| | |
|---|---|
| Outcome | As claim 1: next year's public-contract revenue below 20% of this year's |
| Population | The same panel's company-years 2017-2024. Signal = an AMCU bid-rigging decision naming the company was public by the end of the year (point-in-time register `MC_AMCU_PIT_V20261124`; left-censored decisions dated decision + 30 days) |
| Timeframe | 2017-2024, outcomes 2018-2025 |
| Validation | Descriptive association over all labeled years, not a holdout prediction. Mantel-Haenszel odds ratio within revenue quintile x year: **3.22** |
| Result | 1,111 company-years (683 companies): **55.1%** collapsed (51.4-59.2%, bootstrap over companies) |
| Baseline | 149,748 other company-years: **29.2%**. Difference +26 points (22.2-30.0) |
| Test years only | 2023-2024: 48.7% (513) vs 25.0%. Smaller, still about double |

**Limitations:**
- Association, not cause.
- AMCU sanctions can carry consequences that cut public revenue directly, so part of the collapse is the sanction itself. That is the relevant risk for an investor, but it is not a forecasting feat.
- The slide states the period (2017-2024).

## 4. "8.4x" (insurers: underwriting flag)

| | |
|---|---|
| Outcome | Both firms of a pair are named in AMCU bid-rigging decisions (latest register) |
| Population | 150,994 recurring co-bidding pairs (`MC_V_PAIR_FEATURES`). Shared owner = the 188-pair strict set (`MC_V_STRICT_PAIRS`: a rare registered owner name in common) |
| Timeframe | Co-bidding 2019-2026; decisions in the latest register snapshot |
| Validation | Cross-sectional comparison (Fisher test in C2, p = 3.0e-12); no temporal holdout |
| Result | **19 of 188** shared-owner pairs: 10.1% (Wilson 6.6-15.2%) |
| Baseline | All recurring pairs 1,821 of 150,994: **1.21%**. Lift **8.4x** (5.4-12.6x from the Wilson bounds). Against pairs outside the strict set (1,802 / 150,806): 8.5x |
| Timing | In **all 19** pairs both firms' first decisions came **after** the pair first bid together, so "later" on the slide holds |

**Limitations:**
- Small count (19).
- AMCU investigates larger and more visible firms.
- Ownership comes from the current register, not a point-in-time one.
- No insurance loss data: the underwriting use is a proposal, and the legal risk (fines, bans) is not measured in money.

## What changed on the slide and in the notes

- **Title:** from "Who would pay for this, and what it saves" to "Who would pay for this, and why".
- **Label:** from "THE PRACTICAL PAYOFF" to "THE PRACTICAL USE".
- **Subtitle:** "These are back-tested signals, not measured savings."
- **Each card names its population and period:**
  - "(2024-25 back-test)";
  - "(2019-2026)";
  - "(2017-2024)";
  - "later sanctioned by AMCU (10.1% vs 1.2%)".
- **Bottom line:** "No customer has used these checks yet, so savings are not measured; a paid pilot would measure losses avoided and bids saved."
- **Speaker notes:** rewritten in the same terms. The story slide's notes now say the last slide shows "who would pay for it, and why".
