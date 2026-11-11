# C9. Who holds which data, and why Matt's count and mine differ

Status of every claim below: `reproduced` unless marked otherwise.
Written 2026-10-22 after Matt reported finding "several hundred" linked officers against
a number in the thousands attributed to this work.

## 1. The short answer

**We are not disagreeing. We are quoting two different numbers, and both are right.**

| what | count | who can compute it |
|---|---|---|
| co-bidding pairs linked by a shared owner, 10-firm name cap | **188 to 195** | me only |
| firms drawn in the ownership network *picture* | 1,618 | me only |
| people on 2+ ownership records, uncapped | 614,532 | me only |

Matt's "several hundred" and my 188 are **the same finding**. The number in the
thousands is the ownership-network visual, which is not a count of suspect firms: it is
367 seed firms plus, for each linked person, up to 14 of their other companies, added so
the picture shows context around each link. The headline on that page says
"1,618 companies against 740 owners" with no indication that most of those companies are
context rather than findings. That label invited the misreading and I have fixed it.

## 2. Separately: we are also running on different data

Even where we ask the same question, we cannot be running the same query, because the
registers this work depends on are not in the warehouse.

### What is in Snowflake (Matt has this, I have this)

`reproduced` from `docs/reference/warehouse_inventory.csv`, 92 tables across 6 schemas:

| schema | tables | size | what it is |
|---|---|---|---|
| BRONZE | 3 | 105.6 GB | raw Prozorro OCDS payloads, 28,779,842 rows |
| GOLD | 1 | 4.1 GB | `GOLD_FEATURE_ENRICHED_TENDERS`, 28,753,062 rows, 103 columns |
| PLATINUM | 21 | 0.8 GB | modelling tables and the `R_*` result registers |
| DETECTION | 51 | <0.1 GB | artifacts |
| BUNCHING | 9 | <0.1 GB | threshold-bunching work |
| DOZORRO | 7 | 0.1 GB | DASU monitorings incl. `VIOLATION_TRAINING_SET` |

**There is no company register in the warehouse.** No table in any schema has a name
containing owner, officer, founder, director, contact, person, beneficial or EDR. The
only ownership-adjacent object anywhere is a single precomputed GOLD column,
`FLAG_BIDDER_SANCTIONED_BY_AMCU`, which is a flag, not a register: it tells you a firm
was sanctioned, not who owns it.

### What is only on my machine (Matt does not have this)

| data | size | source | obtained |
|---|---|---|---|
| `edr_owners.csv` | 474 MB, 6,262,548 rows | EDR bulk open data, data.gov.ua | 2026-09-28 |
| `edr_entities.csv` | 329 MB | same | 2026-09-28 |
| `UO.zip`, `FOP.zip` | 772 MB | the original register archives | 2026-09-28 |
| AMCU bid-rigging register | 432 MB | rebuilt from ~300 weekly data.gov.ua snapshots, hashes in `data/amcu/manifest.json` | Oct 2026 |

The owner register covers **2,183,677 distinct owner names over 1,831,389 firms**. None
of it is in Snowflake, and nothing in the warehouse can substitute for it.

### The consequence

Whatever Matt ran, it did not use the EDR owner register, because he does not have it.
He was working from something else in the warehouse. So the two tests are not the same
test, and the fact that they land in the same order of magnitude is reassuring rather
than troubling. **Before either number goes in a paper we should run one query, on one
definition, against one register.** That means getting him the EDR extract.

## 3. Why the name cap is the whole ballgame

`reproduced`, `analysis/edr/shared_officer_count.py`, 2026-10-22. A name attached to
hundreds of firms nationally is a common name, not a tycoon. Capping by national
frequency is the single biggest lever on every count in this work.

| name cap | people on 2+ firms | firms touched | of those, natural persons | co-bidding pairs linked |
|---|---|---|---|---|
| none | 614,532 | 1,437,775 | 591,263 | 308 |
| <= 100 | 613,984 | 1,351,904 | 590,747 | 308 |
| <= 50 | 612,895 | 1,316,055 | 589,760 | 290 |
| <= 20 | 607,607 | 1,245,347 | 584,827 | 250 |
| <= 10 | 592,408 | 1,156,077 | 570,526 | **195** |
| <= 5 | 541,454 | 986,377 | 521,869 | 146 |
| <= 3 | 451,250 | 771,303 | 435,108 | 88 |
| <= 2 | 327,496 | 528,626 | 315,696 | 41 |

Read the first column and the last column together. **Six hundred thousand people share
an owner record with another firm. Three hundred of them are on two firms that actually
bid against each other repeatedly.** Sharing an owner is ordinary; sharing an owner and
then meeting at the same auction is not.

The 188 in the hand review and the 195 here differ by seven pairs because the review
applied an extra filter. Both are the same object. Quote 188 for the hand-reviewed set.

Matt's instinct about same-name-different-person is correct and is the reason this cap
exists. It already produced one withdrawn claim in this project: a 3.06x ownership
enrichment that was common names, not common control (C2).

## 4. What the 188 actually are

`reproduced`, `data/amcu/cobid_pairs_cap10_DETAIL.csv`.

| | count |
|---|---|
| linked by a shared natural person | 179 |
| person plus a corporate parent | 5 |
| corporate parent only | 4 |
| one side is a public body | 10 |
| both firms carry an AMCU decision | 19 |
| either firm carries an AMCU decision | 38 |

146 of 188 pairs share a name token. These are mostly **openly related companies**, not
concealed ones. That does not make them innocent, but it does mean the screen is not
detecting concealment, and a paper should not say it is.

## 5. What this says about the method, and what to do next

The screen requires a link that is **visible in a public register**. Anyone running a
deliberate scheme who reads the register once will put a different name on the second
company. So this screen, by construction, catches the version of the scheme that was not
hidden, and the 188 are a floor on a quantity whose real size we cannot see from here.

That argues for prioritising the signals that do not need a registered link:

1. **`SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP`** in GOLD. Already computed, never used
   by us. Shared document metadata between two bidders is evidence of joint preparation
   and it survives the counterparty putting a different name on the register. This is the
   single highest-value unused object in the warehouse.
2. **Bid timing and price structure without an ownership link.** Cover bidding is already
   measured for the linked pairs; the same measurement over unlinked pairs is where the
   hidden version would show up.
3. **Shared address, phone and bank details** in the EDR entity file. Cheaper to fake than
   a director, harder to remember to fake than a name.

A pair that shares an owner is the easy case. A pair that shares a PDF author field and
nothing else is the interesting one.

---

# C9b. Are the shared owners just people with the same name?

`reproduced`, `analysis/edr/name_collision_audit.py`, 2026-10-22.

Asked directly by Mark on 2026-10-22, and it is the right question: it is the failure
mode that already cost this project one withdrawn claim (C2).

## The data limitation, stated plainly

**Ukraine's open EDR extract publishes the owner's name and nothing else.** No RNOKPP,
no date of birth, no address on the ownership row. The file has three columns: `edrpou`,
`role`, `party_norm`. Identity therefore has to be inferred from a string, and for any
single link that inference can never be made certain from this data alone.

## What makes it survivable: the register stores full three-part names

Not bare surnames. The shared owners look like `КОВАЛЬЧУК РУСЛАНА МИКОЛАЇВНА`, that is
surname, given name, patronymic. **170 of the 188 pairs are linked by a full three-part
name**; the other 18 are corporate parents or names the register stored short.

A surname alone would be worthless. The ten commonest cover hundreds of thousands of
rows, exactly as the list of typical Ukrainian surnames suggests:

| surname | person-firm rows | distinct full names with it |
|---|---|---|
| ШЕВЧЕНКО | 11,459 | 2,354 |
| МЕЛЬНИК | 10,034 | 2,477 |
| БОНДАРЕНКО | 8,802 | 2,079 |
| КОВАЛЕНКО | 8,661 | 2,048 |
| КОВАЛЬЧУК | 6,250 | 1,831 |

The patronymic is what carries the identity, and how much it carries is measurable.

## Measuring it without a model

An earlier version of this audit estimated collision risk from the product of component
frequencies. **That calibration was circular** and I discarded it: observed name sharing
is inflated both by people who genuinely own several firms, which is the quantity being
measured, and by the register storing 1.56 rows per person-firm for the founder, signer
and beneficiary roles. It produced a nonsense 132x correction factor.

Replaced with two counted quantities, no model:

- **pool** = distinct patronymic variants the register holds for that surname + given name
- **sg_firms** = distinct firms carrying that surname + given name in any variant

Neither is a headcount of humans, and the difference matters. **A pool of 1 does not
prove the two firms list the same person**: two unrelated people with an identical triple
would still appear as one name string. What a low pool and a low `sg_firms` do say is
that the surname and given name combination is itself rare, so a collision on the whole
triple is improbable.

## Result: the 188 are mostly rare names

| pool | meaning | pairs | share |
|---|---|---|---|
| 1 | one patronymic variant only | 76 | 40.4% |
| 2 to 5 | rare, collision unlikely | 46 | 24.5% |
| 6 to 20 | moderate, worth a check | 39 | 20.7% |
| 21 to 100 | common, do not rely on the name alone | 9 | 4.8% |

Median pool across the 170 triples is **2**. The strongest links sit on names carried by
exactly two firms in the entire register (`КУЛЕШІР ОЛЬГА ІВАНІВНА`, `ФИЩУК НЕЛЯ
ЄВГЕНІЇВНА`). The weakest are exactly the names the question anticipated:

| sg_firms | name |
|---|---|
| 312 | ХАРЧЕНКО ОЛЕКСАНДР АНДРІЙОВИЧ |
| 279 | МОРОЗ ОЛЕКСАНДР ГРИГОРОВИЧ |
| 165 | МЕЛЬНИК ДМИТРО ВАДИМОВИЧ |
| 151 | САВЧУК ОЛЕКСАНДР ІВАНОВИЧ |

**9 pairs out of 188 rest on a name too common to carry the claim on its own.** Those are
flagged in `data/edr/name_collision_audit.csv` and should not appear on any shortlist
without a second identifier.

## The test that settles it

If common names were manufacturing the 8.4x AMCU enrichment, the lift would fall as the
common-name links are stripped out. It does not.

| subset | pairs | both sanctioned | rate | lift | p |
|---|---|---|---|---|---|
| all 188 | 188 | 19 | 10.11% | 8.4x | 3.0e-12 |
| full three-part names only | 170 | 16 | 9.41% | 7.8x | 4.3e-10 |
| pool <= 20 | 161 | 16 | 9.94% | 8.2x | 1.9e-10 |
| pool <= 10 | 140 | 14 | 10.00% | 8.3x | 2.4e-09 |
| pool <= 5 | 122 | 13 | 10.66% | 8.8x | 4.0e-09 |
| pool == 1 | 76 | 7 | 9.21% | 7.6x | 4.0e-05 |
| surname+given on <= 50 firms | 154 | 16 | 10.39% | 8.6x | 9.9e-11 |
| surname+given on <= 10 firms | 113 | 12 | 10.62% | **8.8x** | 1.6e-08 |

The lift is flat between 7.6x and 8.8x across every stratum, and the point estimate
drifts slightly **up** as the names get rarer. **The finding is not a name-collision
artefact.** The p-values weaken only because the subsets get smaller, which is expected
and is not evidence against the result.

## What this does and does not license

It licenses the aggregate claim: pairs of recurring co-bidders that share a rare owner
name carry AMCU decisions at roughly eight times the base rate, and that is not explained
by common names.

**It does not license naming any individual.** A rare name makes a collision improbable,
not impossible, and this register cannot distinguish two people with the same triple.
Any name that leaves this project for a referral needs a second identifier, from the
EDR entity file (shared address, registration office) or from the Prozorro filing itself.
That verification has not been done and is the gate before any name is used externally.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
