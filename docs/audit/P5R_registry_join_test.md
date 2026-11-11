# EDR registry → Prozorro supplier join: feasibility test

**Date:** 2026-09-28 · **Status:** `reproduced` on local data. Not yet run against Snowflake.

**Scope caveat, stated first.** Supplier records come from
`archive/early-models/prozorro-v6_50Charts/data/processed/suppliers_{train,val,test}.parquet` —
**archived** early-model data, not a current warehouse pull. Everything below is a proof of concept
about the *join*, not a finding about the current cohort. Re-run against Snowflake before citing.

**Prior-work note.** `infrastructure/external-harvester/README.md` already harvests this exact
dataset (`edr`, data.gov.ua `03cc1239-…`) for the air-raid-alerts program. The registry is not new
to the project. What does not appear to exist is a **join from the registry to Prozorro bidders**:
`papers/cartel-screening` builds ties from behaviour, contact points and addresses in
`BRONZE_RAW_TENDERS` with the AMCU register as ground truth, and does not use EDR founders,
beneficial owners or registration dates.

---

## 1. The registry parses cleanly and fast

| | |
|---|---|
| `UO.zip` | 319 MB compressed, 3,165 MB XML |
| Entities parsed | **2,019,044** |
| Parse time | **62 s** streaming, no extraction |
| With a usable registration date | 2,014,251 (**99.8%**) |

Streamed with `iterparse` + `clear()` directly from the zip member. Output
`edr_entities.csv` carries `edrpou, reg_date, stan, name`. Script: `data/edr/parse_edr.py`.

## 2. The join works on legal entities

3,621,822 supplier-lot rows → **242,648 distinct supplier codes**.

| Code length | Count | Share | Scheme | Matched to `UO.zip` |
|---|---|---|---|---|
| 8 chars | 102,587 | 42.3% | EDRPOU, Ukrainian legal entity | **94,771 (92.4%)** |
| 10 chars | 119,995 | 49.5% | RNOKPP, sole trader (ФОП) | 0 — these live in `FOP.zip` |
| 9, 11–12 chars | 12,661 | 5.2% | foreign registration numbers | 0 |
| everything else | 7,405 | 3.0% | malformed — see §5 | 0 |

**92.4% on 8-character codes is a clean join.** The registry is usable as a supplier attribute
source.

## 3. HALF of Prozorro's distinct suppliers are sole traders

119,995 of 242,648 distinct supplier codes (49.5%) are 10-character RNOKPP — individual
entrepreneurs, not legal entities. They are in a **different registry file** and a **different
identifier namespace**.

Any analysis that joins on EDRPOU alone silently drops half the bidder population, and it drops it
non-randomly: sole traders are small, and small suppliers are exactly where single-bidder and
threshold-adjacent behaviour concentrates. This applies to any supplier-level work in the program,
not only to registry joins.

### 3a. INFEASIBILITY — sole traders cannot be joined to the registry at all. `reproduced`.

`FOP.zip` was downloaded (453 MB, 5,349 MB XML, windows-1251 encoded) and its record structure
scanned across **203,758 records**. Every record carries exactly these fields:

    RECORD  NAME  STAN  FARMER  REGISTRATION  ESTATE_MANAGER
    TERMINATED_INFO  TERMINATION_CANCEL_INFO  EXCHANGE_DATA

**There is no identifier field. No RNOKPP, no tax number, no code of any kind.** `RECORD` is an
internal sequence number with no relationship to the RNOKPP that appears in Prozorro. A sole
trader's tax number is personal data for a natural person and is withheld from the open-data
release.

The only available join key is the person's **name**, which is unreliable (transliteration
variants, name changes, homonyms across 2M+ records) and is precisely the personal data that
`CLAUDE.md` rule 8 restricts.

**Conclusion: the registry approach has a structural ceiling of ~42% of distinct Prozorro
suppliers.** The 49.5% that are sole traders are unjoinable, and the ~8% foreign and malformed
codes are too. This is not a data-cleaning problem and more effort will not fix it.

Consequences worth carrying into any registry-based work:

- Registration-age, founder-overlap and beneficial-owner signals **exist only for legal entities**.
- The excluded half is not random. Any rate computed on the joinable half and presented as a
  supplier-population rate will be biased toward larger firms.
- A cartel comprising sole traders is invisible to this method by construction.

## 4. The registration-age signal exists and is measurable

Days between state registration and first award, n = 94,664 matched legal entities:

| Percentile | Days |
|---|---|
| p1 | 25 |
| p5 | 97 |
| p10 | 213 |
| p25 | 881 |
| p50 | 3,160 |

| Threshold | Suppliers | Share |
|---|---|---|
| First award **before** registration date | 60 | 0.06% |
| within 30 days | 1,172 | 1.24% |
| within 90 days | 4,366 | 4.61% |
| within 180 days | 8,238 | 8.70% |
| within 365 days | 13,885 | 14.67% |

The professor's example — a company registered shortly before the tender — is a **concrete,
enumerable population of ~1,200 suppliers** at the 30-day threshold. That is small enough for manual
case review and large enough for statistics.

**The 60 suppliers awarded before their own registration date are a data-quality flag**, not a
finding: likely legal successors, re-registrations, or code reuse. They need explaining before any
age-based rule is trusted.

## 5. Two data-quality findings that affect other work

- **60 awards precede registration.** See above.
- **The supplier code field contains free text.** Distinct codes run up to **527 characters**, with
  a long tail from 13 to 192 characters. Some rows have names or addresses in the identifier field.
  Any exact-match join silently drops these; any fuzzy join risks false merges. Quantified:
  ~7,400 codes (3.0%) are neither 8, 9, 10, 11 nor 12 characters.

## 6. Status mix — and why it cannot be used as-is

Among matched suppliers: 89.7% `зареєстровано` (registered), 7.0% `припинено` (terminated), 3.1%
in termination, 0.2% in bankruptcy proceedings.

**This is current status, not status at bid time.** EDR publication was suspended from 24 February
2022 and resumed 19 January 2026, so no contemporaneous snapshot exists for the war years. A
supplier shown as terminated today may have been in good standing when it bid. Registration date is
immutable and therefore safe; status is not, and using it as though it were contemporaneous would
be the same point-in-time error found elsewhere in this project.

## 7. What this does and does not support

Supported: the registry joins at 92.4% on legal entities; registration age is computable for ~95k
suppliers; a young-at-first-award cohort can be enumerated.

**Not supported:** that any of these firms are shells. A recently registered company with a quick
first award is a *screening candidate*. 14.67% of matched suppliers won within a year of
registration — most of those are ordinary new businesses. Per `CLAUDE.md` rule 8, no individual is
named in any output, and per rule 1 none of this is a corruption probability.

## 8. Next

1. Finish `FOP.zip` and re-run for the other half of the supplier population.
2. Re-run against Snowflake rather than archived parquet.
3. Extract `FOUNDER` / `BENEFICIARY` / `SIGNER` from the XML — the fields that would let
   behaviourally-inferred cartel ties in `papers/cartel-screening` be checked against actual
   ownership. That is the question this join makes askable and nothing in the repo currently asks.

---

## 9. Ownership validation of cartel-screening — the enrichment is real and non-circular

**Question.** `papers/cartel-screening` infers hidden ties between rival firms from behaviour,
contact points and addresses. Do the firms it scores highly actually share *registered* owners?
The registry has never been joined to those scores, so this has not been asked.

**Method.** Extracted `FOUNDER`, `BENEFICIARY` and `SIGNER` parties from `UO.xml`:
**6,262,548 party rows across 1,831,389 firms**, 86 s streaming. Names normalised for matching
only; no individual appears in any output (`CLAUDE.md` rule 8) — the unit of analysis is
*overlap counts between firms*. Parties linked to more than 50 firms were dropped as institutional
(8 such parties). Firms were split into score deciles and shared-party pair density computed within
each decile from an inverted party→firms index.

Scores are per-firm from `results/_archive/v3.3_before_identity_fix/scores/F1__*.parquet`.
37,385 of 60,466 scored firms (61.8%) have registry parties.

**Result — shared-party pairs per 1,000 firms, top decile vs mean of bottom five deciles:**

| Model | Uses identity features? | Top decile | Bottom-5 mean | Ratio |
|---|---|---|---|---|
| `M2_identity` | **yes — partly circular** | 378.4 | 138.4 | 2.73× |
| `M0_activity` | no | 415.4 | 133.6 | **3.11×** |
| `M1_screens` | no | 385.1 | 132.7 | **2.90×** |
| `M1_lr` | no | 421.2 | 133.0 | **3.17×** |
| `M1c_cri` | no | 182.1 | 160.5 | 1.13× |

**The enrichment is not an artefact of the identity features.** It is *stronger* in the
behaviour-only models than in the model that already uses contact points and addresses. Firms that
merely *behave* like coordinated bidders are about three times more likely to share a registered
founder, beneficial owner or director with another high-scoring firm — and those models never saw
ownership data.

This is external validation of the screening mechanism against an independent source, which the
paper currently lacks.

**`M1c_cri` is the informative exception** at 1.13×. Whatever that scorer ranks on, it is not
picking up ownership-linked firms. That discriminates between scoring approaches and is worth a
line in the paper.

### 9a. What does not hold up, and must be reported with it

- **The relationship is not monotonic.** Decile 1 is elevated in every model (194–275 per 1,000),
  making a U-shape rather than a gradient. Party count per firm is flat across deciles (4.02–4.52,
  median 3 everywhere), so firm size does not explain it. Unexplained, consistent across models, so
  it is a property of the population rather than of any one score. A plausible hypothesis worth
  testing: the lowest decile contains near-dormant firms, and dormant firms are
  disproportionately members of holding structures that share owners by construction.
- **Shared ownership is not collusion.** Corporate groups legitimately share founders and bid
  separately. This is a screening signal, Q3 at best.
- **Coverage is 61.8% of scored firms**, excluded non-randomly (§3a).
- **Provenance:** these are archived v3.3 scores from a single fold (F1), taken from *before* the
  v3.4 identity fix. Re-run against the current scores and all folds before citing.
- Name-based matching can merge homonyms. The 50-firm cap removes institutions but not common
  personal names.

## 10. Follow-ups, 2026-09-28

**Current v3.4 scores give identical numbers.** The committed
`results/scores/F1__*.parquet` (current) reproduce the archived v3.3 figures exactly, same n,
same rates. The v3.4 identity fix did not change these firm-level scores. Corrects the earlier note
that only archived scores were available; both are committed.

Adding the explicitly identity-free model:

| Model | Ratio | Decile 1 |
|---|---|---|
| `M1_lr` | 3.17x | 241.8 |
| `M0_activity` | 3.11x | 194.2 |
| `M1_screens` | 2.90x | 212.1 |
| `M2_identity` | 2.73x | 216.1 |
| **`M3b_no_identity`** | **2.53x** | 206.5 |
| `M1c_cri` | 1.13x | **274.9** |

`M3b_no_identity` is the cleanest non-circularity check available and still shows 2.53x.

### 10a. Decile 1: two hypotheses tested, both rejected

**Dormant shells: rejected.** Decile-1 firms are *older* at first award than decile-10 firms
(median 4,040 days vs 1,811), carry a median of 10 won lots, and only 6.7% have a single lot. They
are established firms with modest procurement activity, not shells.

| Decile | Median lots | Mean lots | % 1 lot only | Median age at 1st award | % terminated |
|---|---|---|---|---|---|
| 1 | 10 | 23.2 | 6.7% | 4,040 d | 8.7% |
| 10 | 40 | 168.1 | 2.3% | 1,811 d | 5.2% |

**Holding groups: rejected.** If decile 1 were dominated by corporate groups, its shared-owner
clusters would be larger. They are not. Decile 1 has *fewer* clusters and *more* pure pairs than
decile 10:

| Decile | Clusters | Mean size | % size 2 | % size >= 5 |
|---|---|---|---|---|
| 1 | 223 | 2.55 | 76.7% | 5.4% |
| 10 | 415 | 2.69 | 68.9% | 7.0% |

Decile 10's elevation comes from both more clusters and larger ones, which is the pattern a genuine
coordination signal would produce. Decile 1's elevation has no such explanation.

Note `M1c_cri`, whose decile 1 (274.9) exceeds its own top decile (182.1). Decile-1 elevation
therefore looks like a property of the low-score population that is largely independent of which
model produced the score.

**Status: unexplained.** Two hypotheses tested and rejected. Next candidates: whether decile-1 firms
concentrate in particular CPV divisions or buyers, and whether the activity score's lower tail is
picking up firms whose procurement is incidental to a larger non-procurement business.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
