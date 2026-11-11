# Catching Cartels Before the Regulator Does, work plan

**Primary author:** Mark Crisci (agreed in the project meeting, 2026-09-30).
**Paper:** `papers/cartel-screening/`, full draft 2026-09-27, one internal referee round.
**Date:** 2026-10-01.

---

## Why this paper

It is the only paper in the program with adjudicated corruption labels. The AMCU bid-rigging
register gives 6,320 decision-by-firm rows across 4,791 firms with decision dates, under
Art. 6(2)(4) of the Law on Protection of Economic Competition. Every other paper in the program
uses a proxy. Improving detection here improves corruption detection rather than improving a
proxy for it.

Current headline: PR-AUC 0.1012 against a 2.89% base rate at the 2022 test origin, 3.5x lift,
ROC-AUC 0.774, precision at the top 100 firms 27.0%.

## The paper's own assessment of where it is weak

From `docs/02_threats_to_validity.md` and `docs/04_suggestions_for_next_run.md`:

1. **Enforcement selection (their stated highest priority).** The outcome is "caught by AMCU",
   and AMCU catches cartels partly through the same identical-document and shared-identity
   evidence the models use. The model may be learning what AMCU looks for rather than collusion.
   Their planned response: ablations that drop identity features, plus a DASU cross-check.
2. **Positive-unlabelled labels.** Many colluding firms are never sanctioned, so the negative
   class is contaminated and precision is a lower bound. The paper's current position is to
   "interpret top-ranked unsanctioned firms as *unverified* leads."
3. **No economic outcome.** Ranking performance only. Nothing about whether flagged firms cost
   the state money.
4. **Incomplete ground truth.** 144 of 264 register snapshots were parsed. 84 were lost to
   data.gov.ua throttling, 36 had no firm codes.

Items 1 and 2 are the same underlying problem: the labels are both selected and incomplete, and
every validation so far runs through those labels.

## Contribution 1: external ownership validation

**The idea.** Validate the scores against a source that has nothing to do with AMCU, with bids,
or with procurement at all: the state company register. If firms the model ranks highly are
genuinely linked, that linkage should show up in who owns and directs them.

**Status: first version complete.** See `docs/audit/P5R_registry_join_test.md`.

- Extracted 6,262,548 founder, beneficial-owner and director records across 1,831,389 firms from
  the Ministry of Justice EDR open data (`data.gov.ua` dataset `a1799820-…`, CC-BY, weekly).
- 37,385 of 60,466 scored firms (61.8%) carry registry parties.
- Top-decile firms show about 3x the shared-ownership density of the bottom half.

| Model | Uses identity features | Ratio |
|---|---|---|
| `M1_lr` | no | 3.17x |
| `M0_activity` | no | 3.11x |
| `M1_screens` | no | 2.90x |
| `M2_identity` | **yes** | 2.73x |
| `M3b_no_identity` | no | 2.53x |
| `M1c_cri` | no | 1.13x |

**Why this answers threat 1 better than the planned ablations.** An ablation shows the model does
not *need* identity features. It cannot show that what the model learns corresponds to anything
real, because the yardstick is still an AMCU sanction. This test uses an external register, and
the enrichment is *stronger* in the behaviour-only models than in the identity model. Firms that
merely bid like coordinated firms really are linked in the ownership record, and those models
never saw ownership data.

**Open: the decile-1 anomaly.** The relationship is not monotonic. Decile 1 is elevated in every
model (194 to 275 per 1,000). Two explanations tested and rejected: the firms are not dormant
shells (older at first award, median 10 won lots), and they are not holding groups (their
shared-owner clusters are *smaller*, 76.7% pure pairs against 68.9% in the top decile). Because
`M1c_cri`'s decile 1 exceeds its own top decile, this looks like a property of the low-score
population rather than of any model. Not yet explained.

**Next, and the sharpest version of the test.** Split scored firms into AMCU-sanctioned and
never-sanctioned, then ask whether ownership enrichment survives *among the never-sanctioned*.
If high-scoring unsanctioned firms are still owner-linked, the model is finding real
coordination the regulator has not caught, which is precisely the paper's title claim and
directly converts threat 2's "unverified leads" into partly verified ones. Needs the AMCU
register, which is downloading.

**Hard limit to state up front.** Sole traders are 49.5% of distinct suppliers and cannot be
joined at all: the FOP open-data file carries no identifier field across 203,758 records checked.
Any registry-derived result covers about 42% of bidders, and the excluded half is not random.

## Contribution 2: complete the ground truth

Item 4 on the paper's own list. The register is public at `data.gov.ua` dataset
`1b98d102-0b52-44ba-882f-5f6a559ff81c`: 265 weekly snapshots, 131.5 MB, XLSX, last updated
2026-09-28.

Note the study design cites a different dataset id (`2d328664-…`). Establish which is canonical
before changing anything in the pipeline.

A slow, resumable, per-file-status downloader is running
(`data/amcu/fetch_amcu.py`, 1.6 s spacing with exponential backoff). Throttling is what defeated
the previous attempt, so the fix is patience plus resumability rather than more parallelism.

Any snapshot recovered beyond the existing 144 adds decisions to the ground truth, which affects
the base rate, the positive counts and every metric in the paper.

## Contribution 3: the economic outcome

Item 2 on their list, described there as the fastest addition because the data is already
extracted. For tenders after the test origin, compare winning price relative to the buyer's
estimate in lots won by top-decile firms against comparable lots won by others, conditioning on
CPV market, region, procedure, lot size and year. Report the implied overcharge in hryvnias at
the top k.

This also serves as a second AMCU-independent validation, which is why it belongs with
contribution 1 rather than after it.

## Sequence

1. Finish the register download; report coverage against the existing 144.
2. Parse the snapshots, take the union, normalise codes (8-digit EDRPOU, 10-digit RNOKPP, no
   coercion between schemes).
3. Run the never-sanctioned ownership test.
4. Resolve or honestly report the decile-1 anomaly.
5. Economic outcome.
6. Write up as a validation section for the paper, or as a standalone methods note on whether
   behavioural cartel screens detect what they claim to.

## Constraints carried from the project rules

- No firm is named in any output. Risk language, never guilt language.
- Registry party names are used for overlap counting only, never published.
- Everything AMCU-derived is a *detected* violation, not a conviction, and court annulments exist.
- Unsanctioned is unlabelled, not innocent.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
