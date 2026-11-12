# C17. Sole traders, shared contacts and subcontract chains

`reproduced`, 2026-11-06. Raised by Mark after C16: the subcontract test matched rivals by an
8-digit company code or a quoted company name, and sole traders (ФОП) have neither, so they,
and chains of subcontracting, were invisible.

**Sources, all public.** Prozorro bids (a 10-digit personal tax number, РНОКПП, marks a sole
trader); the contact details on every bid; the state register of sole traders (open EDR file
`FOP.zip`, 7,037,935 records: status, registration and termination dates, no tax number, so
matched by full name); the company owner register (founders and directors by name).

**Code.** `analysis/pipeline/warehouse/build_bid_contacts.py` -> `PROZORRO.DEV.MC_BID_CONTACTS_V20261106`
(query `01c83c12`, 1,470s; 5,273,299 tender-bidder rows; phone 99.7%, email 99.99%, street
95.5%, contact person 98.9%). `analysis/pipeline/silver/parse_fop_register.py` ->
`data/silver/fop_register_match.csv` and `PROZORRO.DEV.MC_FOP_REGISTER_V20261106` (query
`01c83c15`). `analysis/studies/7_buyers_officers_contacts/sole_traders.py` (queries `01c83c2b-*`) ->
`data/gold/sole_traders.txt`, `sole_trader_links.csv`.

## A. Who the sole traders are

| | bidders | bids | wins | median award |
|---|---|---|---|---|
| pre-war, companies | 54,178 | 1,469,051 | 570,300 | 138,200 UAH |
| pre-war, sole traders | 37,045 | 499,282 | 199,823 | 82,000 UAH |
| wartime, companies | 43,452 | 2,513,895 | 1,034,407 | 210,320 UAH |
| wartime, sole traders | 32,663 | 917,834 | 371,147 | 107,400 UAH |

56,307 sole traders in all, a quarter of all bids. They were never unlabelled: the code
length marks them. What was missing was any way to link them to anyone.

## B. The state register

Of 56,307 sole traders, 29,254 match exactly one register record by full three-part name,
22,828 share their name with several records (namesakes, or one person who closed and
reopened), 3,911 are not found. Of the 29,254: 9.5% registered 0-90 days before their first
bid (4.0% within 30 days), 20.5% are now terminated, 2.8% closed within 180 days after their
last win.

**A lead, not a finding:** 62 sole traders won 650 lots (148.8m UAH) more than 30 days after
the termination date on their register record. The median gap is 1,545 days, which looks more
like a name mismatch (the bidder's own record missing from the open file, leaving one
namesake) than a sole trader trading while terminated. Each needs checking against the live
register first. `inspected`, not `reproduced` as a violation.

## C. Shared phone or email on the same lot

Pairs of bidders on the same lot whose bids give the same phone (last 9 digits) or email.
Contacts used by more than 5 different bidders anywhere are ignored as tender agents' or
accountants'.

| firm pairs that met on 3+ lots | linked | not linked | both found guilty by AMCU | one always wins |
|---|---|---|---|---|
| company-company | 142 | 176,280 | **20.4% vs 1.1%**, p = 3e-28 | 53.3% vs 29.2% |
| company-sole trader | 158 | 110,456 | **13.3% vs 0.6%**, p = 5e-21 | 47.6% vs 34.8% |
| sole trader-sole trader | 211 | 59,964 | **9.5% vs 0.8%**, p = 9e-16 | 23.2% vs 34.8% |

- **The strongest screen so far.** 20.4% of linked company pairs have both firms sanctioned by
  AMCU, against 10.11% for the 188 ownership pairs (C5) and 1.1% for unlinked pairs here.
- **It finds different pairs.** Only 11 of the 188 ownership pairs are contact-linked on 3+
  lots. The screens complement each other: ownership catches a register trail, contacts
  catch a shared office.
- **It reaches sole traders**, which the ownership screen cannot.
- Lot-level links: 1,228 company-company, 1,468 company-sole trader, 3,349 sole trader-sole
  trader lot pairs; 1,331 linked bidder pairs listed in `sole_trader_links.csv`.

## D. A sole trader bidding against a company it is personally tied to

- Sole trader is a founder or director of the rival company: 402 pairs, 1,528 lots (300 pairs
  where the name is on 3 or fewer companies nationally). One of the two won 36.5% of these
  lots, no higher than the 37.1% for all company-sole trader lot pairs.
- Sole trader is the contact person on the rival company's bid: 49 pairs, 298 lots.
- Any tie (owner, contact person, phone or email): 747 pairs, 2,702 lots.

## E. Subcontracting and sole traders

- Winner names a sole-trader rival from the same lot: **4 lots** (by code 2, by full name 4,
  by surname and initials 0).
- Every code in every winning declaration that belongs to a real party (in the company
  register or a Prozorro bidder; corrected 2026-11-07, the first count also took 8-digit CPV
  product codes such as 45230000 for companies): 4,677 lot mentions, 1,700 distinct
  winner-to-named pairs. 136 name a sole trader; 1,457 name a party that is itself a
  Prozorro bidder; 15 name a party that bid on the same lot.
- **Chains** (W names S, and S names T on its own wins): 436, through 133 middle firms; 17 end
  in a sole trader. **Reciprocal** (W names S and S names W): 11 pairs. (First pass, before
  the correction: 2,409 pairs, 410 sole traders, 492 chains; `contradicted`.)
- As declared, subcontracting to a sole trader who lost the same lot is close to absent.
  Post-award subcontracting remains `unavailable`.

## What changes in the recommendations

1. **Recommendation 1** gains a second check that needs no register: the same phone or email
   on two bids for one lot, ignoring agents' contacts. It covers sole traders and validates at
   20.4% against 1.1%.
2. **Recommendation 7** names the identifier for both kinds of subcontractor, EDRPOU for a
   company and РНОКПП for a sole trader, so declarations can be matched by code rather than
   surname, and the automatic flag also fires when the paid party shares a phone, email or
   owner with the winner, or passes the work on again.

## Limits

Name matching to the sole-trader register is ambiguous for common names, hence the one-record
rule. A shared phone can be a shared accountant with five or fewer clients; the AMCU contrast
says most links are not that. Masked martial-law tenders are excluded. The csv carries codes,
including personal tax numbers as Prozorro publishes them, not names.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
