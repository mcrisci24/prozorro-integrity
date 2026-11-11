# Shadow bidding — research design

**Date:** 2026-09-28 · **Origin:** the supervising professor's line of questioning in meeting 1.
He asked the team to come back with *"our strategy for shadow bidding is going to be this."* This
is that strategy, with the data requirements made explicit and the unverified parts marked.

---

## 1. The mechanism, and why it is testable

**Claim (`reported`, from the meeting).** A bidder wanting to win uncontested submits extra bids
through companies it controls, so the tender does not appear to be single-bidder.

**Motivation, which the professor correctly insisted on pinning down.** A single-bidder tender is
disfavoured: in some cases the buyer must re-advertise until more than one bid arrives, and Ukraine
is under EU-accession pressure on exactly this indicator. So a manufactured second bid converts a
tender that would be retracted or re-advertised — risking genuine competition — into one that
closes cleanly.

**This motivation is itself an empirical claim and should be the first thing tested.** If
single-bidder tenders are *not* disproportionately retracted or re-advertised, the stated incentive
does not exist and the whole mechanism needs rethinking. Testable entirely inside the warehouse:
compare cancellation, re-publication and re-tender rates for one-bid versus multi-bid tenders. No
external data, no registry, no Ukrainian required.

**Do this before building any graph.** It is cheap, it is falsifiable, and a null result would
redirect the whole line.

## 2. The fork the professor identified

Everything downstream depends on one unanswered question: **are shadow bidders fictitious entities
or real companies colluding?** The two produce completely different detection strategies, and the
team does not currently know which it is.

| | Fictitious shells | Real companies colluding |
|---|---|---|
| Signature | Registered shortly before the tender; no revenue; no other activity | Established firms that repeatedly appear together and trade wins |
| Evidence needed | National company registry: registration date, status, filings, revenue | Co-bidding graph over time, plus market-opportunity controls |
| Method | Deterministic join on EDRPOU, then rule-based flags | Network analysis — the professor and Mark both landed here |
| Main hazard | Young companies are not inherently corrupt; new firms bid legitimately | Genuine specialists in thin markets look exactly like a cartel |

Both may be true in different proportions. Establishing the mix *is* the contribution.

## 3. Detection signals, ordered by cost

### Tier 1 — inside the warehouse, no new data

1. **Incentive test** (§1). Retraction and re-advertisement rates by bid count.
2. **Co-bidding graph.** Nodes are suppliers, edges are co-appearance on the same tender.
   Strictly lagged: an edge may only use tenders resolved before the tender being scored, or it
   leaks the outcome. Look for tight cliques with high internal co-occurrence and low external
   co-occurrence.
3. **Win rotation.** Within a recurring co-bidding group, does the winner rotate more evenly than
   chance? A clean statistic: compare the observed distribution of wins against a null in which the
   winner is drawn at random from the group, conditional on the number of appearances.
4. **Loser behaviour.** Cover bids are cheap to produce and are not meant to win. Are losing bids
   from suspected shells systematically closer to the ceiling, less complete, or filed later than
   losing bids in ordinary tenders?
5. **Exclusivity.** Does a supplier bid almost exclusively alongside one other supplier, or
   almost exclusively against one buyer?

### Tier 2 — requires the national company registry

6. **Registration age at bid time.** Days between company registration and first bid. The
   professor's example: registered a week before the tender.
7. **Existence of activity.** Has the company ever reported revenue, filed accounts, or won
   anything it then delivered?
8. **Shared officers or addresses.** The strongest single signal, and the one Matt reported
   already seeing by hand: *"these companies literally have the same officers listed."*

### Tier 3 — expensive, defer

9. Manual case construction for a handful of confirmed rings, to anchor the statistical work.

## 4. Data requirements

| Requirement | Status | Note |
|---|---|---|
| Bid-level records with supplier identity per tender | `reported` — `SILVER_BIDS`, ~2.3M bids | Must verify grain: one row per bid per lot, not per tender |
| Supplier identifiers (EDRPOU) | `reported` | Preserve leading zeros; UA-EDR, UA-IPN and foreign schemes are different namespaces and must not be coerced into one 8-digit format |
| Tender outcome and cancellation status | `reported` | Needed for the §1 incentive test |
| **Ukrainian national company registry (EDR)** | **`reproduced` — available, see §4a** | Bulk download, weekly, CC-BY 4.0, free. Carries registration date, EDRPOU, status, founders, beneficial owners and directors. **Tier 2 is feasible.** |
| Company revenue / filings | `contradicted` — not in the registry | Confirmed absent from the authoritative schema. Financial statements are a separate source (Derzhstat / tax service) and may not be open. The professor's "have they ever had revenue" test is **not** satisfiable from the registry alone. |

## 4a. Registry verification — done 2026-09-28. `reproduced`.

Dataset `a1799820-195b-4982-8141-6e84f58103e7` on `data.gov.ua`, last updated **2026-09-22**,
licence **Creative Commons Attribution 4.0**, updated weekly, free.

| Resource | Size | Contents |
|---|---|---|
| `UO.zip` | 327 MB | Legal entities |
| `FOP.zip` | 453 MB | Individual entrepreneurs (ФОП) |
| `FSU.zip` | 0.2 MB | Branches of foreign entities |
| `*_schema.zip` | tiny | XSD field definitions |

~780 MB total. Laptop-scale, not a cloud project.

**Fields confirmed from `UO_schema.xsd` itself, not from a description of it:**

| Element | Meaning | Use |
|---|---|---|
| `EDRPOU` | Identification code | **Join key to Prozorro supplier identifiers** |
| `REGISTRATION` | Дата державної реєстрації — date of state registration, plus action number | **The professor's registration-age signal** |
| `STAN` | Стан діяльності — activity status | Active / terminated / in liquidation |
| `FOUNDERS` / `FOUNDER` | Founder name or entity, with their own EDRPOU | **Shared-founder detection across bidders** |
| `BENEFICIARY` | UBO: name, citizenship, type of influence, share % | Common-ownership detection |
| `SIGNER` | Director/authorised person, **with date of appointment** | **The "same officers listed" test Matt saw by hand** |
| `MEMBERS` / `MEMBER` | Name, position | Governing-body overlap |
| `TERMINATION_CANCEL_INFO`, `EXCHANGE_DATA` | Termination and liquidation records | Company lifecycle |

**Three constraints that change the design:**

1. **No financial data.** Revenue is absent from the schema. Signal 7 ("has the company ever done
   anything") cannot be answered from the registry. Drop it or find another source.
2. **Martial-law redaction removes address and activity type (КВЕД).** So the shared-registered-
   address test — usually one of the strongest shell indicators — is **unavailable** for the war
   period. Shared founders, beneficiaries and signers remain, and are the stronger evidence anyway.
3. **Publication was suspended from 24 February 2022 and resumed 19 January 2026.** No historical
   snapshots exist for the war years. `REGISTRATION` is immutable so registration age is safe, but
   **a company's status *at the time it bid* is not reconstructible for 2022–2026** — only its
   status now. Same point-in-time problem as everywhere else in this project, and it must be stated
   in any result rather than silently using current status as if it were contemporaneous.

**Operational notes.** The download returns **HTTP 403 to a default `urllib` user agent**; a browser
UA works. Do not use the OpenSanctions mirror (`ext_ua_edr`) — its coverage ends 2022-02-23.
`FOP.zip` matters as much as `UO.zip`: individual entrepreneurs are a separate identifier namespace
(UA-IPN, not UA-EDR) and a large share of Prozorro bidders, so a legal-entities-only join will
silently drop them.

**Registration eligibility, `reported` from the meeting:** a bidder does not have to be registered
in Ukraine, but must be registered somewhere, excluding Iran, Russia and North Korea. If true, a
non-Ukrainian bidder will not appear in the Ukrainian registry at all, and absence from it is
therefore **not** evidence of fictitiousness. This distinction must be built into any Tier 2 rule
from the start, or the method will systematically flag foreign suppliers as shells.

## 5. What this design must not claim

- A co-bidding clique is a **screening signal**, not a finding of collusion. Legitimate specialists
  in thin markets — three firms that are the only ones certified for a given medical device —
  produce the same graph signature as a cartel.
- A recently registered company with no revenue is **not** thereby fraudulent. Every real company
  was once a new company with no revenue.
- The correct framing is Q3 at best: association with structural indicators of restricted
  competition. Nothing here supports an accusation against a named firm, and per `CLAUDE.md` rule 8
  no individual is to be named in any output.
- Network similarity plus registration youth plus zero revenue is a **prioritised review list**,
  which is what an oversight body can act on. It is not a verdict.

## 6. Immediate next actions

1. **Verify the Ukrainian company registry is obtainable.** Is there a bulk EDR download, does it
   key on EDRPOU, does it carry registration date and status? This single fact decides whether
   Tier 2 exists. Nothing else in the design is blocked on it.
2. **Run the incentive test** (§1) as soon as Snowflake is connected. Cheap, falsifiable, and it
   validates or kills the premise before any graph work.
3. **Verify `SILVER_BIDS` grain and identifier schemes** before any graph is built on it. A
   one-row-per-lot table treated as one-row-per-tender will manufacture co-bidding edges that do
   not exist.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
