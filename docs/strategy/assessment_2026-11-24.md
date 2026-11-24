# Integrity Console: technical, competitive and commercial assessment, with roadmap

24 November 2026. Evidence tags: `reproduced` (our query or file), `reported` (a cited public source),
`assumption` (labeled judgment). Competitors are described from public documentation only; **none was tested
hands-on**, so nothing here claims a competitor is worse.

## Summary

1. **What holds up:** the cheapest-bid-lost check (unlawful rejection in 1 of 16 concluded audits against 1 in
   1,500), a forward linked-bidder signal (3x), and a new company forecast of AMCU action that ranks well beyond
   size on years it never saw (12-month AUC 0.72; top 1% about 6x the average rate).
2. **What does not:** most official risk indicators, our buyer-favoritism flag out of time, any signal for "should
   have rejected the winner", and every money figure beyond a wide scenario.
3. **Commercially:** the evidence is validated; willingness to pay is not. The next step is a measured pilot, not
   more features.

## 1. Statistical validation (`reproduced`; P11 parts 1-2, F3)

| Signal | Outcome | Result | Status |
|---|---|---|---|
| Cheapest bid lost | unlawful rejection, concluded audits 2020-24 | 295/4,604 (6.4%) vs 3/4,518 (0.07%); ratio 96.5 [31-301], buyer-clustered 35-304 | holds; 279 of 295 from 2023-24 |
| Shared contact before 2023 | first AMCU decision from 2023 | 9.8% vs 3.3%; 3.0 [2.5-3.5], decision-clustered 2.4-3.6 | holds, forward |
| Owner tie | same | 3.9, but the registry is a 2026 snapshot | look-ahead; sensitivity only |
| Buyer favored supplier, out of time | DASU "should have rejected winner" | 27.7% vs 18.1%; buyer-clustered 0.96-2.10 | not robust |
| Officer favored supplier | same | 50% vs 25% on 28 audits | too few |
| Official indicators | violation found | 3 of 48 indicator-years above baseline | mostly weak (C23) |
| Incremental value among audited tenders | three outcomes | only cheapest-bid-lost adds (unlawful rejection, PR-AUC +0.024 to +0.044) | our relationship signals too rare there |
| Company forecast | AMCU decision within 3-24 months | final 2025: AUC 0.724 [0.706-0.742], beats size by 0.04-0.07; fresh 6-month AUC 0.783 | validated ranking; calibration varies 0.27-2.33 |

Audit status is consistent at row level (0 disagreements among 76,000 monitorings); "concluded, no violation"
is now its own state and never shown as cleared.

## 2. Competitive landscape (`reported`, public documentation)

| Offering | What is public | Validation published? | Price public? |
|---|---|---|---|
| Prozorro / DASU risk indicators | rule-based flags (prozorro-risks code on GitHub) | we scored them: mostly weak | free |
| BI Prozorro | Qlik analytics on Prozorro | not found | free |
| Clarity Project, YouControl, Opendatabot | procurement analytics, company checks (Ukraine) | not found | not for all tiers |
| Arachne (EU Commission), ProACT | 100+ / 19 indicators; ProACT 46 countries | not found for outcome validation | Arachne free to member states |
| BRIAS (Korea FTC), Cérebro (Brazil CADE) | regulators' in-house screens since 2006 and 2013-14 | case counts reported (BRIAS: 10 cases in 8 years) | not sold |
| Tussell (UK), GovSpend (US) | market intelligence on public contracts | not applicable | £11,400 per licence; ~$11.6k median (Vendr) |
| Academic screens | Huber & Imhof 2019 (IJIO); Huber, Imhof & Ishii 2022 (JRSS-A); Fazekas & Kocsis 2020 (BJPS); Fazekas, Tóth, Wachs & Abdou 2025 (IJIO, doi 10.1016/j.ijindorg.2025.103228); García-Rodríguez et al. 2022 | yes, on labeled cartels | n/a |

**Position, stated without claiming superiority:** we found no public, out-of-time validation of a company-level
forecast of competition-authority action for Ukraine. Absence of public evidence is not evidence that others
lack it.

## 3. Revenue streams (all `assumption` until a pilot)

| Stream | Buyer | Unit | Evidence today |
|---|---|---|---|
| Company integrity profile (forecast + evidence) | foreign contractors, lenders, insurers, due-diligence firms | per report and subscription | product exists; no buyer yet |
| Portfolio monitoring | funders and donors | annual contract | scorecard brief as opener |
| Oversight deployment | auditors, ministries, state companies | donor-funded deployment | none |
| Rejected-bidder alerts | firms whose cheapest bid lost | self-serve subscription | 16,734 such firms 2023-25 (`reproduced`) |
| API / data licensing | due-diligence providers | volume | none |

## 4. Market size, Ukraine (bottom-up; counts `reproduced` or `reported`, prices `assumption`)

| Segment | Count | Assumed take-up and price | Annual |
|---|---|---|---|
| Foreign firms, lenders, insurers | ~300 (assumption) | $5k | $1.5M |
| Funders | 15 (assumption) | $50k | $0.75M |
| Rejected low bidders | 16,734 | 10% × $300 | $0.5M |
| Large buyers (₴1bn+ awarded) | 296 | $10k, donor-funded | $3.0M |
| Regular bidders (10+ tenders) | 22,290 | $200 | $4.5M |
| Oversight bodies | ~6 | $50k | $0.3M |
| Banks | 58-60 | $10k | $0.6M |
| **TAM** | | | **≈ $11M a year** |
| **SAM** (segments served by the current product: first five except bidders, plus oversight) | | | **≈ $6M** |
| **SOM, 18 months** (targets in `market_segments.md`) | 20-50 firms, 2-3 funders, 300-500 bidders, 5-10 deployments | | **≈ $0.35-0.65M** |

Prices are benchmarked loosely on Tussell and GovSpend; Ukrainian willingness to pay is likely lower. Each
figure moves one-for-one with its price assumption.

## 5. International expansion

- **Bid-level data public:** Ukraine, Colombia (SECOP II bidder lists), Chile (OCDS API). The full method applies.
- **Partial:** EU eForms (BT-710/711 lowest and highest tender values, number of tenders; may be withheld).
  Price screens are weaker; forecasts need national enforcement data.
- **Award only:** United States (FPDS "number of offers"), United Kingdom (losing bids not collected). Only
  award-level indicators, the kind ProACT already offers.
- **Ownership data:** the CJEU (WM and Sovim, 22 Nov 2022) restricted public access to EU beneficial-ownership
  registers, which limits owner-tie signals in the EU.
- Every country is its own data and validation project; Moldova (MTender) and Brazil (PNCP) bid availability is
  unverified.

## 6. Product strategy

- **One shared core:** dated warehouse tables, the signal library, the validation harness (`validation_audit.py`,
  the forecast's rolling folds and gate), country adapters. The forecast is a module on that core, not a new
  stack.
- **Infrastructure we control** before any customer: the warehouse is in a collaborator's account.
- **Lead with rank and evidence, not probabilities:** calibration drifts with enforcement intensity.
- **Efficiency is unmeasured.** No time-saved figure is claimed. A timed trial (below) would measure it.

## 7. Validation roadmap (prioritized)

| # | Study | Answers | Cost |
|---|---|---|---|
| 1 | Random audit of about 300 flagged tenders with an auditor partner | true rate of unlawful rejection where nobody chose to look; fixes the money scenario | partner time |
| 2 | Timed trial: analysts find leads with and without the console | minutes per confirmed lead (efficiency) | a week |
| 3 | Log forecasts every quarter before outcomes exist | prospective validation, calibration drift | none |
| 4 | Request DASU remediation amounts and AMCU case-selection records | recovered money; enforcement selection | letters (draft in `docs/cartel/AMCU_data_request_draft.md`) |
| 5 | Ownership history (paid registry extracts) | owner ties without look-ahead | data purchase |
| 6 | One second country with bid-level data (Chile or Colombia) | does the method travel | months |

## Recommendations, in order

1. Present the evidence as validated and the money as a scenario (done in the pitch, deck and product).
2. Run studies 1 and 2 with one auditor or funder; they turn the strongest check and the forecast into a
   measured value.
3. Move to infrastructure under our control, then sell the company integrity profile (forecast plus evidence) to
   foreign contractors and funders first.
4. Defer new signals and new infrastructure until a pilot shows which ones customers act on.
