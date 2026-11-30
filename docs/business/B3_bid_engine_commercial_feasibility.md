# Bid pricing engine: commercial feasibility and pilot protocol

Status: draft written before the first validation run. Model performance is reported in
`docs/bid/B2_model_validation.md` and is not repeated here. Evidence tags follow the project rules: `reported` =
from a cited public source, not re-checked here; `computed` = calculated in this session; `design` = a proposal.

## 1. What the product may claim

For one lot, from public Prozorro history:
- **the estimated chance of winning at each price**, from bids like this one (same procedure, CPV division, budget
  band; the firm's, the buyer's and the market's history up to the deadline);
- **the price with the highest simulated expected profit** for the cost the customer enters, with a no-bid answer
  when no price pays;
- **when to abstain**: too few comparable bids, a price outside the typical range, models that disagree, or a model
  that failed its checks (then only benchmarks or relative positions are shown).

It may not claim:
- that changing a price causes a change in the chance of winning (the curve is observational: firms choose prices
  strategically);
- realized savings, profits or win-rate gains (none have been measured; only a pilot can measure them);
- anything about a named competitor's private intentions.

## 2. Who would pay, and for what

| customer | job | what the engine adds |
|---|---|---|
| Small and mid-size suppliers on price quotations and simplified procurements | price many small lots quickly | a chance-at-price curve and a no-bid answer, without an analyst |
| Construction and works contractors (open tenders) | decide whether a large lot is worth preparing, then price it | bid or no bid with the preparation cost included; competition scenarios |
| Distributors bidding across many buyers | find buyers where newcomers lose more often | the familiarity effect, buyer by buyer (already in "Bid or no bid") |
| Lenders and guarantors to bidders (tab 11, existing) | judge how likely a client is to win and keep revenue | win-probability context next to the revenue-collapse score |

`design`: these segments are hypotheses. None has been interviewed for this product.

## 3. What exists already (`reported`)

- **Free descriptive tools.** BI Prozorro (Transparency International Ukraine) and SmartTender's competitor analytics
  show who bid, how often and at what prices; YouControl sells company dossiers and procurement checks. None of them,
  in the searches made on 2026-11-30, estimates the chance of winning at a given price.
  Sources: [TI Ukraine, BI Prozorro](https://ti-ukraine.org/en/project/analytics-for-procurement/);
  [SmartTender competitor analytics](https://smarttender.biz/en/academy/instructions-for-prozorro-suppliers/view/competitor-analytics);
  [YouControl services](https://youcontrol.com.ua/en/services/).
- **Price-to-win is an established paid category** in US government contracting (Deltek GovWin and similar).
  Source: [Deltek on price-to-win tools](https://www.deltek.com/en/blog/govcon-price-to-win-tools).
- **The modeling idea is old** (Friedman's competitive-bidding model) and its known errors are documented,
  which is why the engine validates calibration out of time instead of trusting the formula.
  Source: [ASCE, Friedman's model: errors and corrections](https://ascelibrary.com/doi/10.1061/%28ASCE%29CO.1943-7862.0001695).

Differentiation, if the validation holds: calibrated probabilities checked on a held-out year and on 2026, explicit
abstention, history counted only as it became public (no hindsight), and the buyer-familiarity effect.

## 4. Competition-law guardrails (`reported` plus `design`)

Under the European Commission's 2023 guidance on information exchange, a tool that each firm uses independently on
public data is lawful in principle; the risk is a hub that pools competitors' non-public prices or intentions
([HSF Kramer overview](https://www.hsfkramer.com/notes/crt/2023-08/overview-of-the-eu-commissions-guidance-on-information-exchange)).
Ukrainian competition law treats coordinated bidding as anticompetitive concerted action; the exact provisions were
not re-checked here. Design rules:
1. Models are trained on **public** Prozorro data only.
2. A customer's costs, margins, planned bids and pilot outcomes are **never** used in another customer's model or
   shown to anyone else, and are stored separately from the shared data.
3. No feature tells two customers bidding on the same lot about each other.
4. No recommendation targets a named rival; competition enters only as counts and price distributions.
5. Legal review before any multi-customer launch.

## 5. Pilot protocol (`design`, pre-registered before any customer data arrives)

**Question.** Are the engine's probabilities calibrated on the customer's own lots, and does pricing with it change
win rate and realized margin compared with the customer's usual pricing?

**Unit.** One lot the customer has decided to look at, before the deadline.

**Design.** Two arms by a hash of the lot id (the customer cannot choose the arm):
- *shadow* (control): the customer prices as usual; the engine's output is logged but not shown;
- *assisted*: the customer sees the engine's output and decides the price (the final decision stays with the
  customer).

Every lot is logged before its deadline: the engine's state, curve, recommendation or range, the customer's cost
estimate, and the bid submitted. Outcomes come from Prozorro after the award.

**Primary outcomes.**
1. Calibration on the customer's lots: predicted / observed win rate and the calibration slope, both arms pooled
   (the engine never changes the shadow arm's prices, so that arm is a clean calibration check).
2. Realized win rate and realized margin per lot, assisted vs shadow (intention to treat; lot-level bootstrap).

**Sample size** (`computed`, 95% two-sided, 80% power):

| goal | base rate | precision or effect | lots needed |
|---|---|---|---|
| observed win rate within ±5 points (calibration check) | 30% | ±0.05 | 323 |
| observed win rate within ±3 points | 30% | ±0.03 | 897 |
| detect a 10-point win-rate difference | 30% vs 40% | 10 points | 356 per arm |
| detect a 5-point difference | 30% vs 35% | 5 points | 1,377 per arm |

So a single small supplier can test calibration in one season, but a win-rate or margin effect needs several
customers or a year of lots. Margin effects need more still, because margins vary far more than win or loss.

**Stopping and reporting.** No interim looks at the arm difference; calibration is reviewed monthly for safety (a
pred/obs outside 0.8-1.25 on 100+ lots pauses the assisted arm). Results are reported whatever they show.

**Success criteria for a paid launch.** Calibration within 0.9-1.1 on the customer's lots, and no loss of realized
margin in the assisted arm. A win-rate gain is a bonus, not the bar.

## 6. Risks

- **Selected sample.** Ukraine withholds some procurement for national-security reasons during the war, so defense
  and security lots are under-represented; results on them are conditional.
- **Wartime drift.** Procedures and markets changed in 2022 and keep changing; the fresh-window check (2026) and the
  14-day freshness warning exist for this.
- **Strategic response.** If many rivals used the same tool, the price distribution it learned from would shift; the
  monitoring in section 5 would show it as falling calibration.
- **Thin cells.** Rare CPV divisions and very large budgets often have fewer than 200 comparable bids; the engine
  abstains there instead of guessing.
- **Data freshness.** The history table is rebuilt from the raw feed; until that is scheduled, it ages (the tool
  warns past 14 days).
