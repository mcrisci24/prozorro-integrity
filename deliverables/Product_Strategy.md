# From research to tools: what oversight bodies could use, and what it would take

Mark Crisci, 12 November 2026. Draft for discussion. Every performance figure is from the
project's held-out tests (Methods_and_Model_Performance.docx, write-ups C6 to C21).

## The short answer

Three of the project's results are strong enough, and different enough from what exists, to be
products.

1. **A coding assistant for audit findings.** DASU's own violation codes stopped at the end of
   2024. The model restores them at precision 82.1%, recall 85.6% (ROC AUC 0.987). It is the
   strongest model in the project and the easiest to sell, because it saves auditors time
   rather than accusing anyone.
2. **A tender X-ray.** One tender in, eight checks out, each with its own validation number.
   Auditors and journalists start from "what is wrong with this tender?". Today the answer
   means opening Prozorro, the company register, AMCU's decisions and DASU's monitorings one by
   one.
3. **A sanction-evasion monitor.** 14.2% of firms sanctioned by AMCU have a successor: a new
   company code linked by founder, director, phone, email or name. Among firms that stopped
   bidding, sanctioned ones had a successor 2.4x as often as the rest. Any body that keeps an
   exclusion list has this problem.

The rest of the console is supporting evidence or a second tier:

- linked-bidder screening;
- favouritism tests;
- the cheapest-bid-lost queue;
- the review flag.

## What each tool does, and how well

| tool | what it does | evidence | who would use it |
|---|---|---|---|
| **Audit-finding coder** | Suggests violation codes for a conclusion's text; codes a whole backlog; exports a CSV | precision 82.1%, recall 85.6%, F1 0.838, FPR 1.6% on later conclusions (dashboard version 77.7% / 86.5%) | DASU; audit offices; anyone analysing DASU findings |
| **Tender X-ray** | Eight checks on one tender: cheapest bid lost, linked bidders, AMCU history, successor firm, buyer's and officer's favoured supplier, review priority, DASU result | each check validated on its own (below) | DASU, AMCU and NABU analysts; journalists; donors' integrity teams |
| **Sanction-evasion monitor** | Finds new company codes linked to a sanctioned firm by founder, director, phone, email or name | 19.3% vs 8.2% of firms that stopped bidding (2.4x, p = 2e-12); counting successors, wins recover to 23.5% of the year before, against 5.6% for the firms' own wins | AMCU (Article 17 exclusions); buyers before an award; donors with debarment lists |
| **Linked-bidder screen** | Flags bidders on the same lot who share an owner, phone or email | shared phone: both sanctioned 20.4% vs 1.1%; rule precision 10.4%, 8.6x | buyers before an award; central purchasing bodies |
| **Cheapest-bid-lost queue** | Lots won by a bid that was not the cheapest, ranked by amount at stake | 99% of DASU unlawful-rejection findings had this sign; 2.0x among audited tenders | DASU risk-based selection |
| **Favouritism test** | A buyer or officer whose supplier wins far beyond its record elsewhere | DASU found a bid that should have been rejected in 54.6% vs 37.6% (buyer), 54.5% vs 41.7% (officer) | DASU; internal audit of large buyers |

**What did not make the cut, and why.**

- **The AMCU forecast** (AUC 0.752) mostly ranks firms by size.
- **The winner model as a detector** failed as first specified (C21).
- **Random forests, boosting and neural networks** never beat logistic regression.

Selling any of these would sell a weakness.

## What is new compared with what exists

From memory, not checked in this session. This needs one conversation with DASU or Prozorro
to confirm (open item in the results document).

- **What exists.**
  - DASU selects monitorings partly by automatic risk indicators.
  - Prozorro's analytics module reports aggregates.
  - Ukrainian commercial due-diligence services show company founders and their links.
  - Civil-society platforms collect complaints about tenders.
- **What this adds.**
  1. **Validation.** Every check carries its precision and lift against an independent
     outcome: AMCU decisions, DASU findings, NAZK's register. Most risk indicators are not
     published with their hit rates.
  2. **The tender as the unit.** The checks are joined on one tender, including the officer
     who ran it, rather than shown one register at a time.
  3. **Successor detection** tied to sanctions.
  4. **Restored statistics:** DASU's violation codes, which no longer exist after 2024.
  5. **Officer-level favouritism,** which 43% of the time is invisible at the buyer level.

## Who might pay, and how

| buyer | what they need | likely form |
|---|---|---|
| DASU | backlog coding, risk-based selection, case files | pilot with one regional office, then a licence |
| AMCU | Article 17 enforcement: who came back under a new code | licence for the monitor; data feed |
| Large buyers and central purchasing bodies (including defence) | a pre-award check of the bidders | per-seat licence; an API check before signing |
| Donors and lenders funding reconstruction | integrity due diligence on contracts they finance | per-project licence; reports |
| Journalists and civil society | the X-ray | free or grant-funded tier |
| Other governments that publish in the Open Contracting Data Standard | the same checks on their data | adaptation project, then licence |

The methods depend on Prozorro only through standard fields: bids, awards, buyers, company
codes. Any country that publishes procurement in the Open Contracting Data Standard and has
a company register could run them. Each country's validation would have to be redone on its
own enforcement data.

## What it would take

1. **Independence.**
   - The pipeline must run without Matt's Snowflake account (`docs/INDEPENDENCE_PLAN.md`).
   - Public sources only: the Prozorro API, the company register, AMCU, DASU, NAZK and the
     court register.
   - No product can depend on access someone else controls.
2. **A proper deployment.**
   - Sign-in for each agency, and an audit log of who looked at what.
   - Hosting that meets Ukrainian requirements for government data.
   - An API for pre-award checks.
   - Streamlit is fine for a pilot, not for an agency system.
3. **Legal review** (Roman):
   - processing officers' and founders' names for screening under the personal data law;
   - how flags may be used in a decision;
   - liability if a firm is harmed by a false flag.
4. **Prospective validation.** Every number above is retrospective. A pilot should measure
   the share of X-ray flags that auditors confirm, and the auditor hours saved. The review
   flag needs AMCU decisions from 2027 for a clean test.
5. **Protection of the work.**
   - Licence the tools; do not publish the code.
   - Keep the methods in the private repository with the copyright notices already in place.
   - Register the copyright if a sale becomes likely.

## A first step

Offer DASU a three-month pilot with one regional office:

- **What they get.**
  - The coder runs on their backlog.
  - The X-ray is used on every tender they open.
- **What is measured.**
  - auditor-confirmed precision of the X-ray checks;
  - time to open a case;
  - agreement between the coder and the auditors' codes.
- **Why it is cheap and safe.** It needs no change to how DASU works, and a result either way
  is publishable evidence.

## Limits to say out loud

- **The labels are enforcement outcomes.** A tool that predicts them partly predicts who gets
  investigated.
- **Careful actors leave no trace these checks can see:** nominee owners, separate phones,
  new names. Recall is low by design.
- **What is not published cannot be checked.** That covers masked tenders, secret defence
  purchases, and subcontracts after the award.
- **No output is a probability of corruption.** Every flag is a reason to look closer.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
