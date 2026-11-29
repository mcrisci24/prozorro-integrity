# C24. The money outcome: public-revenue collapse, and what the integrity signals add

29 November 2026. Study `analysis/studies/13_money_outcome/revenue_collapse.py` (in `run.py`, warehouse).
Outputs in `data/gold/money/`: `firm_year_panel.csv.gz`, `revenue_collapse_results.json`, `collapse_scores_2025.csv`.
Panel query `01c8bebf-0204-42a9-001b-805b02096026` (22 s). National newcomer query `01c8becb-0204-4249-001b-805b02093376`.

## Why

Mark's pivot (29 Nov): build the tool for companies, lenders, guarantors, investors and insurers, not only the state.
These buyers care about money, so the outcome changes from "AMCU will sanction this firm" (which mostly tracks firm
size) to a financial one that Prozorro itself records: **did the company's public-contract revenue collapse the next
year?**

## Method

- **Panel.** Every awarded contract in GOLD, 2016-2025, aggregated per company and year. That gives revenue, number
  of contracts and buyers, the largest buyer's share, the direct-award share, last year's revenue and age.
  - Companies only: 8-digit codes, so no sole traders. Scores are about firms, never people.
  - Firm-years with at least 1M UAH.
  - 150,859 firm-years and 51,850 companies for 2017-2024, plus 20,708 companies in 2025, which are scored but have
    no outcome yet.
- **Outcome.** `collapse` means next year's revenue is below 20% of this year's (an 80% fall, exit included).
  - Rate by year: 26-30%, except 46.6% for 2021, when the 2022 invasion hit.
  - Test-year base rate: 25.3%.
- **Signals**, as known at the end of each year:
  - an AMCU decision public (point-in-time register `MC_AMCU_PIT_V20261124`);
  - a repeated rival with the same owner (`MC_V_STRICT_PAIRS`);
  - a repeated rival sharing a rare phone or email, used by 2-5 firms;
  - a DASU violation on a won competitive tender.
- **Back-test.** Logistic regression trained on 2017-2022 and tested once on 2023-2024.
  - The baseline uses only what a lender sees: size, buyers, dependence, growth and age.
  - The full model adds the four signals.

## Results (`reproduced`, test years 2023-2024, 39,441 company-years)

| model | ROC AUC | PR AUC | top 10%: precision / recall (TPR) / F1 / FPR / lift | lost revenue caught by top 10% |
|---|---|---|---|---|
| size only | 0.517 | 0.263 | 26.9% / 10.6% / 0.153 / 9.8% / 1.06x | 0.3% |
| baseline (business signals) | 0.731 | 0.467 | 57.1% / 22.6% / 0.324 / 5.7% / 2.26x | 24.7% |
| full (plus integrity signals) | 0.736 | 0.470 | 57.2% / 22.6% / 0.324 / 5.7% / 2.26x | 26.4% |

- The full model scores the same in both test years: 0.735 (2023) and 0.738 (2024).
- The integrity signals add **+0.0055 AUC** (bootstrap 95% CI +0.0039 to +0.0070): real, but small.
- What drives collapse (standardized coefficients):
  - fewer contracts (−0.41);
  - dependence on one buyer (+0.32);
  - a sudden jump in revenue (+0.26).
- **Risk bands** (the full model on the test years):

  | band | share of firms | collapse rate |
  |---|---|---|
  | high | top 10% | 57.2% |
  | elevated | next 15% | 42.4% |
  | normal | rest | 17.6% |

**Each signal on its own**: Mantel-Haenszel odds ratio within revenue quintile and year, 2017-2024.

| signal | firm-years flagged | collapse if flagged | collapse otherwise | odds ratio |
|---|---|---|---|---|
| AMCU decision public | 1,111 | 55.1% | 29.2% | 3.22 |
| shares an owner with a repeated rival | 810 | 25.3% | 29.4% | 0.76 |
| shares a rare phone or email with a repeated rival | 1,129 | 25.0% | 29.4% | 0.76 |
| DASU violation on a won tender | 18,890 | 27.2% | 29.7% | 0.93 |

**What this means.**

- **Revenue collapse is predictable,** mostly from business signals a lender cannot easily assemble: how many
  contracts a company has, how dependent it is on one buyer, and whether its revenue just spiked. The top 10% flagged
  collapse at 2.3 times the base rate.
- **An AMCU decision is the one integrity signal with a large revenue effect.** A sanctioned company's public revenue
  collapses 55% of the time.
- **Collusion links do not predict revenue loss: linked firms are more stable.** They keep winning, which fits
  collusion. For a lender this is a legal risk rather than a revenue risk: firms with an owner-sharing rival are both
  later sanctioned 8.4 times as often (C2), and a sanction brings the 55% collapse.
- **This is not a default model.** A collapse can be benign (a project ends, or a firm leaves public work), and there
  are no loan outcomes in the data. A bank would need its own default labels to turn this into credit risk.

## Bidders: the newcomer penalty, live

Competitive lots where every bid is priced, from the live tables (current to 29 Nov 2026):

| cheapest bidder | lots | how often the cheapest bid lost |
|---|---|---|
| had won at this buyer before | 165,675 | 15.2% |
| had never won at this buyer | 220,616 | 33.5% |

This is the national baseline for the bid-or-no-bid tool. The tool computes the same two rates for any one buyer.

## Guarantees (checked 29 Nov, `inspected` from secondary sources)

- Ukraine's procurement law allows tender security only as a guarantee, most commonly a **bank guarantee**.
  Ukreximbank, for example, sells such guarantees to bidders.
- **Performance security** is capped at **5% of the contract value**. Only one source gives the 5% (SmartTender);
  confirm it against the consolidated law before quoting it as fact.
- No source here confirms that insurers issue procurement guarantees. Do not claim it.
- Sources: [unofficial translation of Law 922-VIII, Ministry of Economy](https://me.gov.ua/download/d0aa44a3-4983-4123-9738-914de7b23d52/file.pdf);
  [SmartTender, bank guarantee registration](https://smarttender.biz/en/academy/instructions-for-prozorro-suppliers/view/bank-guarantee-registration);
  [Ukreximbank, guarantees for tenderers](https://eximb.com/eng/menu/products-for-non-residents/for-tenderers/guarantees.html).

## The tools (dashboard tab 11, "For business")

Tested headless with Streamlit AppTest on 29 Nov: no exceptions in any of the three tools.

- **Counterparty check** (lenders, guarantors, insurers): a company's risk band with its back-tested collapse rate,
  2025 revenue and change, largest buyer's share, contract count, revenue history and integrity signals.
- **Bid or no bid** (bidders): for one buyer, how often the cheapest bid lost when it came from a new firm vs a
  familiar one, against the national rates; plus the buyer's concentration and direct-award share.
- **Due-diligence report** (investors): the company's largest buyers for 2023-2025 with direct-award shares, revenue by
  year, AMCU decisions, the risk band and signals, downloadable as Markdown.

## Limits

- **Ownership and contacts come from today's register and bids,** so the two link signals are not strictly
  point-in-time. That would inflate them, and they still add nothing to revenue risk.
- **DASU covers competitive lots only,** through the lot-bid table.
- **Freshness of the inputs:**
  - GOLD (the revenue source) ends in April 2026, so 2025 is the latest complete year;
  - the Prozorro feed is live, but the revenue panel is not yet rebuilt from it;
  - AMCU's register refresh is failing (data.gov.ua refuses this machine), and DASU is not refreshed.
- **Not a credit rating.** Every flag is a reason to look.
