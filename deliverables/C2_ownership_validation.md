# Contribution 2, external ownership validation

**Date:** 2026-10-02 · **Status:** `reproduced`.
**Addresses referee issues R7 (enforcement selection untested) and R8 (no working independent
check).** Partially informs R6 (the identity signal is not decomposed).

---

## The objection being answered

The paper's outcome is "caught by AMCU". AMCU catches cartels partly through identical documents
and shared contact details, which are also the model's strongest features (R6). So the model may
be learning **what AMCU looks for** rather than collusion. The referee calls this untested, and
judges the paper's only independent check (DASU) to measure monitoring selection rather than
violations, instructing that "independent check" be dropped from the heading.

So the paper currently has no working external validation.

## The test

Use a source with no connection to AMCU, to bids, or to procurement: the state company register.
If the firms a model ranks highly are genuinely linked, that should appear in **who owns and
directs them**, information no model in the paper has ever seen.

- Owners: 6,262,548 founder, beneficial-owner and director records across 1,831,389 firms, from
  the Ministry of Justice EDR open data (`data.gov.ua` `a1799820-…`, CC-BY).
- Scores: `papers/cartel-screening/results/scores/F1__*.parquet`, v3.4, as committed.
- Labels: the rebuilt AMCU register, 265 of 265 snapshots at the time of this run
  (`C1_register_rebuild.md`). The two snapshots published since add nothing inside the label
  window, so these numbers are unchanged at 267 of 267; see `C1` §15.
- Statistic: shared-owner pair density per 1,000 firms within each score decile, from an inverted
  party→firms index. Parties linked to more than 50 firms are dropped as institutional.
- Names are used for overlap counting only. No individual or firm is named in any output.

## Result 1: high-scoring firms share owners, and it is not circular

| Model | Uses identity features | Top decile | Bottom-5 mean | Ratio |
|---|---|---|---|---|
| `M1_lr` | no | 421.2 | 133.0 | **3.17x** |
| `M0_activity` | no | 415.4 | 133.6 | **3.11x** |
| `M1_screens` | no | 385.1 | 132.7 | **2.90x** |
| `M2_identity` | **yes** | 378.4 | 138.4 | 2.73x |
| `M3b_no_identity` | no | 341.5 | 135.1 | **2.53x** |
| `M1c_cri` | no | 182.1 | 160.5 | 1.13x |

The enrichment is **stronger in the behaviour-only models than in the identity model**. It is not
an artefact of the contact-detail and document features. `M3b_no_identity`, the explicitly
identity-free variant, still shows 2.53x.

## Result 2, the one that answers R7: it survives among firms AMCU never sanctioned

If the models were merely reproducing AMCU's reach, the enrichment should collapse once
sanctioned firms are removed. It does not.

| Model | All firms | Never sanctioned | Retained |
|---|---|---|---|
| `M0_activity` | 3.11x | **2.99x** | 96% |
| `M1_lr` | 3.17x | **2.96x** | 93% |
| `M1_screens` | 2.90x | **2.70x** | 93% |
| `M2_identity` | 2.73x | **2.60x** | 95% |
| `M3b_no_identity` | 2.53x | **2.42x** | 96% |
| `M1c_cri` | 1.13x | 1.09x | 96% |

n = 36,111 never-sanctioned firms with registry parties.

**Among firms the regulator has never acted against, a model using only bidding behaviour still
ranks owner-interlinked firms about three times more densely at the top than at the bottom.**
That is the paper's title claim, measured against a source outside the enforcement system.

## What this does not establish

- **The split comparison has limited power.** Only 1,274 of 37,385 joinable scored firms (3.4%)
  are sanctioned, so removing them could not move the ratio much regardless. The strong result is
  the within-never-sanctioned enrichment itself (n = 36,111), not the 93–96% retention figure.
- **Shared ownership is not collusion.** Corporate groups legitimately share founders and bid
  separately. This is a screening signal, Q3 at best.
- **Coverage is 61.8% of scored firms.** Sole traders cannot be joined at all: the FOP register
  carries no identifier field. And 29.1% of AMCU positives are sole traders, so the excluded part
  is not random and is concentrated in the positive class.
- ~~**The relationship is not monotonic.** Decile 1 is elevated in every model (192–278 per
  1,000) … Unexplained.~~ **Resolved 2026-10-07, see Result 3 below. The cause was a defect in
  the party cap used here, and correcting it removes the anomaly and roughly doubles the headline
  enrichment.**
- **Ownership is evidence AMCU could use.** It is a different data universe from bids and
  documents, but it is not beyond the regulator's reach. The claim is independence from the
  model's features and from the observed enforcement outcome, not from everything AMCU could
  ever do.

## Result 3, the decile-1 anomaly was my own measurement bug, and fixing it doubles the finding

`reproduced` 2026-10-07. Scripts: `data/edr/decile1_composition.py`,
`data/edr/decile1_collisions.py`, `data/edr/national_cap_test.py`.

### Diagnosis

Four hypotheses, tested in order:

| Hypothesis | Test | Verdict |
|---|---|---|
| Dormant shells | age at first award, won lots | rejected, older, median 10 won lots |
| Holding groups | cluster purity | rejected, their clusters are *smaller* |
| Many owners per firm inflating a combinatorial numerator | mean registry parties per firm by decile | rejected, flat, 2.56–3.13, ρ = +0.115, p = 0.751 |
| **Person-name collision** | **national frequency of the party names generating each decile's pairs** | **confirmed** |

`party_norm` is a normalised person-name string, so two unrelated people with the same name are
one party. The cap used above drops a party linked to more than 50 firms **within the scored
subset**. A common Ukrainian name present at 400 firms nationwide passes that cap as long as
fewer than 51 of them are scored, and then manufactures up to 1,225 pairs on its own.

Pair-weighted national frequency of the generating party names, pooled across models:

| Decile | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| pairs / 1,000 firms | 226.7 | 109.5 | 125.5 | 122.7 | 116.1 | 125.9 | 132.3 | 159.8 | 164.3 | 347.7 |
| **median national firms per generating name** | **376** | 253 | 287 | 203 | 185 | 135 | 105 | 96 | 93 | **57** |
| top-5 parties' share of the decile's pairs | 41.9% | 18.8% | 27.6% | 22.6% | 20.1% | 19.4% | 19.4% | 21.5% | 16.6% | 26.0% |

National frequency falls monotonically from decile 1 to decile 10. Decile 1's pairs come from
names attached to a median of 376 firms across Ukraine and 41.9% of them come from just five
names. The top decile's come from names attached to a median of 57 firms. **The U-shape is two
different phenomena: a real ownership signal at the top and common-name noise at the bottom.**

### The fix, and what it does to the result

Cap on **national** frequency instead of within-subset frequency. Mean across the six models:

| Cap | mean decile-1 / deciles-2–5 | mean top / deciles-2–5 (all firms) | mean top / deciles-2–5 (never sanctioned) |
|---|---|---|---|
| subset ≤ 50 (as published above) | **1.91x** | 3.06x | 2.95x |
| **national ≤ 50** | **1.15x** | **5.49x** | **5.68x** |
| national ≤ 20 | 1.22x | 5.56x | 5.86x |
| national ≤ 10 | 1.11x | 2.47x | 2.50x |

Per model, at a national cap of 50, never-sanctioned firms only:

| Model | Uses identity features | Decile 1 | Deciles 2–5 | Top decile | Top / 2–5 |
|---|---|---|---|---|---|
| `M2_identity` | yes | 31.3 | 29.2 | 192.5 | **6.60x** |
| `M3b_no_identity` | no | 32.4 | 28.0 | 180.6 | **6.46x** |
| `M1_lr` | no | 36.3 | 28.0 | 180.0 | **6.44x** |
| `M0_activity` | no | 35.2 | 31.1 | 186.4 | **6.00x** |
| `M1_screens` | no | 34.1 | 30.5 | 183.3 | **6.00x** |
| `M1c_cri` | no | 42.1 | 31.9 | 83.4 | 2.61x |

Three things follow.

1. **The anomaly is gone.** Decile 1 drops from 1.91x its neighbours to 1.15x. Nothing special
   remains at the bottom of the ranking.
2. **The finding gets substantially stronger, not weaker.** Top-decile enrichment roughly doubles,
   from 3.06x to 5.49x, and among never-sanctioned firms from 2.95x to 5.68x. The common-name
   noise was diluting the real signal, inflating every decile's baseline.
   Those means include `M1c_cri`, a weak CRI baseline at 2.61x that drags them down. **The five
   main models land at 5.88–6.29x on all firms and 6.00–6.60x among never-sanctioned firms**, and
   that is the range to quote for the models the paper actually uses.
3. **The behaviour-only / identity-model ordering narrows.** At the corrected cap the six models
   cluster at 6.0–6.6x with `M2_identity` marginally highest, instead of the behaviour-only models
   leading. The claim that the enrichment is *stronger* without identity features does not survive
   the correction; the claim that it is *present and large* without them does, `M3b_no_identity`
   is at 6.46x. **Result 1 above should be read as showing identity features are not necessary,
   not as showing they hurt.**

### Why the national-10 row falls back to 2.5x

A cap of 10 removes genuine owners of 11 or more firms along with the noise, so it is
over-filtering, not a better fix. The signal is flat across caps of 20 and 50 and collapses only
when the cap starts excluding real multi-firm owners. That non-monotonicity is expected and is the
reason to report three caps rather than one.

### What this does not change

The coverage caveats stand unchanged: 61.8% of scored firms are joinable, sole traders cannot be
joined at all, and 29.1% of AMCU positives are sole traders. Shared ownership is still not
collusion. And the split comparison still has low power, only 3.4% of joinable scored firms are
sanctioned, so the 5.68x among never-sanctioned firms is the result to quote, not the retention
percentage.

## Why this is worth more than the planned response

`docs/04_suggestions_for_next_run.md` proposes answering R7 by scraping AMCU decision texts and
classifying what evidence each case rested on. That is a good test and should still be run. But
it is still evaluated against AMCU's own positives. This test asks a different question: does the
ranking correspond to anything real **outside** the enforcement record at all? It can be computed
today from public data, and it reaches the 94% of the population AMCU never touched.

## Reproducing

```
py -3.12 data/edr/parse_owners.py             # ~90 s, 6.26M party rows
py -3.12 data/amcu/fetch_amcu.py              # resumable
py -3.12 data/amcu/parse_amcu.py              # ~8 min
py -3.12 data/amcu/classify_court.py
py -3.12 data/edr/never_sanctioned_test.py    # Results 1 and 2 (uncorrected cap)
py -3.12 data/edr/decile1_composition.py      # rules out the owner-count artefact
py -3.12 data/edr/decile1_collisions.py       # diagnoses the name collision
py -3.12 data/edr/national_cap_test.py        # Result 3: the corrected numbers
```

Outputs: `never_sanctioned_results.csv`, `decile1_composition.csv`,
`decile1_collisions.csv`, `national_cap_results.csv`, all in `data/edr/`.

**Quote Result 3, not Results 1 and 2.** The earlier tables are kept so the correction is
auditable, but the subset cap they use is the defect Result 3 identifies.

## Next

1. Re-run the paper's headline metrics against the rebuilt label set (+609 rows, +376 decisions).
2. Per-office performance and leave-one-office-out, using the 45 normalised AMCU offices (R7).
3. Decompose the ownership signal: founders versus beneficial owners versus directors.
4. Chase decile 1 by CPV division and buyer concentration.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
