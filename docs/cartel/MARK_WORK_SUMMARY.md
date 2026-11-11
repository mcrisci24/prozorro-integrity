# Mark Crisci, work on *Catching Cartels Before the Regulator Does*

Status as of 2026-10-13. Full write-ups in `C1`-`C4` in this directory; the single document to
read is `FINDINGS_SUMMARY.md`. Everything below is reproducible from scripts in `data/`.

Split deliberately into **replication** (checking what already existed) and **new** (analysis
nobody on the project had run), because the two are worth different things.

---

---

# >>> READ THIS FIRST: exactly what ownership data we have and do not have <<<

This is the question the professor asked and the one people keep getting backwards. The short
version is that **we have the ownership data**, and the gap is somewhere else entirely.

## We have it

Source: the Ministry of Justice Unified State Register, published on data.gov.ua under an open
licence. No permission, no cost, no NDA. I pulled and parsed it.

| File | What is in it | Size |
|---|---|---|
| `edr_entities.csv` | One row per **legal entity**: 8-digit EDRPOU code, registration date, legal status, name | **2,019,044 firms**, registration date populated for 99.3% |
| `edr_owners.csv` | One row per **person attached to a firm** | **6,262,548 records** across **1,831,389 firms** |

The owner records break down as:

| Role | Records |
|---|---|
| Founder | 2,921,252 |
| Signer (director, the person who can sign for the firm) | 2,533,495 |
| Declared beneficial owner | 807,801 |

The legal-status field is what answers "is this a real company": 1,398,045 registered and active,
368,883 terminated, 147,494 in liquidation, 97,507 with an invalidated registration certificate,
4,752 cancelled, 1,871 in bankruptcy proceedings.

**This is the data the professor said we probably could not get.** It is what the 6.0x to 6.6x
external validation is built on, and it is what let me answer his "are these real companies"
question with 98.82% rather than a shrug.

## We do not have sole traders, and that cannot be fixed

Prozorro bidders come with one of two identifier types:

| Identifier | Who | Share of scored firms | In the register? |
|---|---|---|---|
| 8-digit EDRPOU | Legal entity (LLC, JSC, state enterprise) | ~64% | **Yes, 98.82% matched** |
| 10-digit RNOKPP | **Sole trader (ФОП)**, a natural person | ~36% | **No, 0% matched** |

The sole-trader file exists. I downloaded and parsed it. **It carries no identifier column.** It
has names, addresses and activity codes, and no RNOKPP, because an RNOKPP is a person's tax
number and therefore personal data that the open-data release strips out.

There is also a conceptual reason this will never be rich data. **A sole trader has no ownership
structure, because the person is the business.** Even if we had the identifier we would gain an
existence check and a registration date, not founders, directors or beneficial owners. There is
nothing to share with another firm.

## Why this matters more than it sounds

**29.5% of the firms AMCU has sanctioned for bid rigging are sole traders**, 1,434 of 4,859. So
the excluded group is not a random slice, it is concentrated in exactly the population we are
trying to predict.

Concretely, for that 29.5%:

- we cannot confirm the entity exists
- we cannot get a registration date, so the professor's "registered a week before the contract"
  test cannot be run on them
- we cannot check whether it has been dissolved
- we cannot link it to another bidder by shared owner

## What is NOT blocked, and this is the important half

**Sole traders are fully visible in Prozorro itself.** Everything behavioural works on 100% of
the population: how often they bid, what they bid, who they bid against, whether they win, how
their prices relate to the buyer's estimate, submission timing, repeated co-bidding.

So the honest framing is a split, not a hole:

| Kind of test | Coverage |
|---|---|
| Behavioural, from Prozorro alone | **100%** of bidders |
| Registry existence, status and registration date | **~64%** (legal entities only) |
| Shared-owner linking | **61.8%** of scored firms can be joined to owner records |

## What this means for how we write it up

1. Any registry-based screen we propose **systematically misses sole traders**, who are
   over-represented among the firms the regulator actually catches. That belongs in the
   limitations, stated in those words.
2. The ownership validation result is strong but it speaks to roughly two thirds of the market.
   It is not a claim about the whole of Prozorro.
3. If anyone wants the sole-trader third covered, it needs either a non-public data agreement
   with the Ministry of Justice or the tax authority, or a behavioural-only screen designed
   deliberately not to use registry features. The second is free and we should probably build it.

---

## Part 1. Replication and verification: the pipeline mostly holds up

These confirm existing work. They produce no new claim, and that is the point of running them.

- **The screened population reproduces.** Rebuilt the F1 population from the raw OCDS JSON
  upward, independently of the pipeline's own stages: **60,998 firms against the manifest's
  60,993**, a difference of five (0.008%). Nothing in the project had verified the population
  construction against anything before.
- **The results tables are arithmetically clean.** 756 identities checked across `T3` (base rate,
  lift@k, recall@k, bootstrap intervals bracketing their point estimates). **Zero failures.** The
  arithmetic failure mode that affected the earlier paper does not recur here.
- **The logistic-regression coefficients are stable across folds.** Cross-fold correlation
  **+0.895**, and **not one feature** is significantly positive in one fold and significantly
  negative in the other.
- **The label parse is sound.** Three things in the pipeline's own metrics looked alarming and
  all three are benign on inspection: `rows_dropped_future_dated: 3198` is about 1.1% of
  pre-dedup rows rather than 33% (it is printed next to a post-dedup count); `snapshot_date`
  parses correctly for **266 of 266** resources; and the two data.gov.ua dataset IDs are the same
  dataset.
- **The AMCU register is now complete at 267 of 267 snapshots**, against 144 of 264 in the
  shipped run. The fix was 1.6 s request spacing, exponential backoff and a resume manifest, not
  parallelism.
- **Honest negative on that rebuild:** recomputing the F1 metrics against the fuller label set
  moves positives from **1,745 to 1,764**. Plus 19, not plus 609. Referee issue R19 is closed and
  closing it changed nothing.
- **Earlier sessions, since confirmed by Matt's own audit:** the pooled train/test overlap (AUC
  0.870 in-sample against 0.783 clean), the I.b case-folding bug, and II.d being infeasible as
  specified.

---

## Part 2. New to the project: analysis nobody had run

### 2a. The paper's only external validation runs backwards (referee R8)

- `T7_dasu_by_decile.csv` reports monitoring rate and violation rate by score decile, both rising
  with the score (rho +0.95 and +0.94). It reads as validation.
- **But tenders per firm rises 24.8x** from decile 1 to decile 10, with a *perfect* rank
  correlation (rho = +1.000). Both published rates have tenders in the denominator.
- The quantity that actually tests whether DASU finds more wrongdoing is **`violations /
  monitored`**: of the audits that happened, how many found something. **It falls monotonically,
  63.7% to 54.7%, rho = -1.000, p < 0.0001.** Negative in **8 of 8** fold-model combinations.
- Conditional on being audited, a top-decile firm's tenders are *less* likely to be found
  irregular than a bottom-decile firm's. The referee told us to drop "independent check" from
  that heading. This is the number that justifies it instead of conceding it.

### 2b. A replacement external validation, from data outside the enforcement system

- Joined **6.26 million** founder, beneficial-owner and director records from the Ministry of
  Justice company register (EDR) to the scored firms. No model in the paper has ever seen
  ownership data.
- **Top-decile firms are 6.0 to 6.6x more owner-interlinked than deciles 2 to 5, among the
  36,111 firms AMCU has never sanctioned.** `M3b_no_identity`, the explicitly identity-free
  variant, reaches 6.46x.
- This reaches the 94% of the population the regulator has never touched, which the DASU check
  structurally cannot.
- Limits stated: 61.8% join coverage, sole traders cannot be joined at all, and 29.1% of AMCU
  positives are sole traders. Shared ownership is a screening signal, not collusion.

### 2c. The canonical bid-rigging screens do not work on Prozorro

- Ranked the ten single-feature rules in `T6` by PR-AUC lift. **The ordering is identical in both
  folds.**
- The top four are activity and identity: `n_bids` (1.99x / 1.80x), `n_shared_file`,
  `n_identity_links`, `n_shared_file_same_tender`.
- **Every behavioural screen from the collusion-detection literature sits between 1.00x and
  1.23x**, within noise of random ranking.
- `share_low_cv_lots`, within-lot bid dispersion and the most-cited bid-rigging screen there is,
  scores **1.04x and 1.00x**. No signal.
- `share_within_10min`, rivals submitting within ten minutes of each other, is **below chance in
  both folds** (ROC 0.485 and 0.500), and its lift@250 of 0.14x means the firms it puts at the
  very top are *less* likely to be sanctioned than a random draw.
- Likely reason: those screens were built for sealed-bid auctions. Prozorro runs an open
  electronic reverse auction where bidders see the current best price and revise, so dispersion
  and timing are generated by the mechanism rather than by intent. Useful to practitioners, and
  currently buried in a supplementary table.

### 2d. Three defects in the results tables

- **`M7_cs` is `M3_graphfeat` under a different name.** Identical in all 36 numeric columns, in
  both folds. Correct & Smooth tuned to `scale = 0` on the last training origin and falls through
  to the raw prediction. Consequences: the tables present 21 models where 20 are distinct, and
  **four rows of `T4` compare a model with itself** (delta 0, CI [0,0], p = 1.0). The tuning grid
  also has no `scale` below 0.5, so "no improvement" is partly a statement about the grid.
- **`T8`'s recall columns are relative to half the known pairs.** 1,050 of 2,072 cartel pairs are
  in the candidate set at F1 (50.7%), and recall uses the smaller number, so `recall@5% = 0.417`
  is really **21.1%** of known pairs. More important for R6: the firm-level scores rank *pairs*
  at **ROC-AUC 0.573**, barely above chance. The firm ranking does not identify which firms
  colluded with which, which bounds the output to a watchlist rather than a case.
- **`T9`'s design matrix is rank-deficient.** About 26% of features sit in groups with
  byte-identical coefficients, all `missing:` indicators that are always absent together. Also,
  collinear near-duplicates take opposite signs within a fold (`n_shared_file` +0.311 against
  `n_identity_links` -0.437, though they perform identically as single screens), so individual
  odds ratios should not be read as effects.

### 2e. Enforcement selection, tested as far as the data allows (referee R7)

- Per-office detection is **uncorrelated with that office's training-label volume**: median
  Spearman **-0.095**, none of six models significant. R7 predicts a positive correlation.
- Only **8 of 45 offices** have enough test positives, and that is structural, not a threshold
  choice: lowering the floor from 10 positives to 5 to 3 returns the same eight every time,
  because the other 37 have zero, one or two.
- The two **central-level** bodies are the best detected (3.5x to 4.9x), not the regional ones,
  which is the opposite of the failure mode R7 describes.
- The leave-one-office-out **retrain** cannot be run here. It needs `firm_features_*.parquet`,
  which the build stage writes to a cloud run directory and is not in the repository.

### 2f. The ranking has no economically meaningful price consequence (referee R9)

`reproduced` 2026-10-13. Query 2,340 s, 97.5 GB scanned, 58,677 firms. Single-lot tenders only,
which is what made it affordable on the X-Small warehouse, so it speaks to the small and medium
end of the market.

| Decile | Median winning bid / estimate | Single-bidder share | Buyers | Buyer HHI |
|---|---|---|---|---|
| 1 | **0.9967** | 48.6% | 3.2 | 0.564 |
| 3 | 0.9608 | 29.8% | 6.5 | 0.419 |
| 5 | 0.9639 | 23.1% | 8.8 | 0.379 |
| 7 | 0.9673 | 20.0% | 14.6 | 0.306 |
| 10 | **0.9741** | 15.0% | 60.7 | 0.231 |

- Across all ten deciles: Spearman **+0.333, p = 0.35**, and not significant in any of the five
  models individually.
- Excluding decile 1: +0.833, p = 0.005, but the whole range is 0.9608 to 0.9741, which is
  **1.3 percentage points** of the buyer's estimate. Statistically ordered, economically trivial.
- Inside the top decile, sanctioned against never-sanctioned: 0.9709 against 0.9741,
  **Mann-Whitney p = 0.49**. No difference, and the sign is the wrong way round.

**So the ranking does not identify firms that win at higher prices.** That is a real limit on the
paper's claim. Descriptively, the median winner pays 96 to 97% of the buyer's estimate at every
score level, so the auction extracts about three percent at the median.

### 2g. What the score does track: market breadth

Three relationships from the same query, all with **perfect rank correlation** across the ten
deciles:

| | Decile 1 | Decile 10 | Spearman | p |
|---|---|---|---|---|
| Buyer concentration (HHI) | 0.564 | 0.231 | **-1.000** | < 0.0001 |
| Distinct buyers | 3.2 | 60.7 | **+1.000** | < 0.0001 |
| Share of lots with one bidder | 48.6% | 15.0% | **-1.000** | < 0.0001 |

High-scoring firms bid widely, to sixty buyers, in contested lots. Low-scoring firms are captive
suppliers: three buyers, half their lots uncontested, winning 52% of the time because nobody else
turns up.

This independently settles the decile-1 anomaly from a second direction: decile 1 is not a
coordination cluster but a structurally different population, and its 0.9967 winning ratio is
what happens when half the lots have one bidder. It also restates the selection concern
precisely, because the score is strongly ordered by how broadly a firm bids and AMCU also
prosecutes firms that bid broadly. The answer to that remains the ownership validation in 2b.

### 2h. A warehouse trap that affects anyone querying BRONZE

- **48.3% of `BRONZE_RAW_TENDERS` rows store `DATA` as a VARCHAR JSON string, not a VARIANT
  object.** A path expression on a VARCHAR returns NULL silently, with no error and no auto-parse.
- Measured: `data:bids` finds **zero** bids in 13,890,558 rows. A direct-path query sees
  **2,039,217 of 3,588,586 bid-bearing tenders, or 56.8%.**
- `00_base.sql` already guards against this, so **nothing in the paper is affected**. But it
  caught me, and it produces a plausible, internally consistent, wrong answer, which is worse
  than an error. It belongs in `DATA_ACCESS.md`.

### 2i. Other findings worth one line each

- **AMCU enforcement collapsed in 2022:** 199 decisions against 662 in 2021 and 623 in 2023,
  under a third of normal. Visible in the project's own `T0` as well, so it is a property of the
  register. Belongs in the threats table as a label-availability shock.
- **Court outcomes are a moving target:** 78 records changed in the two weeks to 2026-10-12, 49
  gaining an outcome and 29 having their text revised.
- **`PROZORRO.SILVER` contains zero tables** visible to our role, though the architecture notes
  describe it as a core layer.
- **Bronze row count reproduced at 28,779,842** against the reported ~28.78M, the first count
  verified against the warehouse.

---

## Part 3. Four of my own claims I withdrew, with the test that withdrew each

Listing these because a result that survives a retest is worth more than one that was never
retested, and because two of them were my own measurement bugs rather than the pipeline's.

| Claim I made | What the retest showed |
|---|---|
| The dedup key destroys 743 rows and fuses cartels | **Wrong.** The pipeline already keys on office + number + date + firm. The real residual (raw office spelling splitting groups) is **16 of 3,433 groups, 0.47%.** |
| Ownership enrichment is 3.06x | **My bug.** I capped party names within the scored subset, which let common Ukrainian person-names through. Decile-1 pairs came from names attached to a median of **376 firms nationally**, top-decile pairs from names attached to **57**. Capping on national frequency doubles the result to 6.0-6.6x and removes an anomaly I could not previously explain. |
| 287 sanctioned firms wrongly excluded from the population | **Zero.** Running the pipeline's exact screen: 1,059 of the 1,315 absent firms have no in-scope bid in the three-year window, 256 have one or two, none pass. My query had counted distinct tenders at any date, with no method filter, against 56.8% of the bid records. |
| 34 annulled sanctions sit in the labels | **Withdrawn.** My classifier and the pipeline's regex agree on only 11 of the 41 rows they jointly flag (Jaccard 0.27), and both misread `скасовано`, which attaches to a *court's* judgment rather than to AMCU's decision. True range 11 to 41. |

---

## Part 4. Where to go from here

### Ready now

- **Court-outcome annotation, for Anna or a hired native speaker.**
  `data/amcu/court_annotation_sheet.csv` with `docs/annotation/COURT_ANNOTATION_RUBRIC.md`. 424
  rows sorted so the **30 rows where the two automatic classifiers disagree come first**; 11 to
  confirm, 383 to sample. **The real job is 30 rows.** UTF-8 with BOM so it opens in Excel, no
  firm information beyond the public identifier. Cheaper and better scoped than the 75-row I.b
  specification sheet, and it unblocks a number the paper currently states wrongly.

### Needs Matt, in priority order

1. **`firm_features_2018-12-31.parquet` through `firm_features_2023-12-31.parquet`**, or just the
   F1 pair. With them the leave-one-office-out retrain that actually closes R7 is a few hours,
   using the eight offices above as folds, and `T3` can be verified against the features rather
   than against itself. **Highest-value single handover.**
2. **The F2 score files.** Only F1 scores are committed, so the rebuilt-label recompute and the
   ownership validation both run on one fold. F2 draws on the snapshot range where the old
   throttling bit hardest.
3. **A larger warehouse for two queries, or permission for one read-only view in a dev
   namespace.** The VARCHAR guard forces a re-parse of 13.9M JSON strings on every scan, so one
   bronze query costs 35 to 60 minutes on the X-Small warehouse we have. A view would remove it
   permanently and costs nothing to store, but it is a write, so I have not created one.

### Changes to make in the manuscript

- Drop the DASU validation claim; replace it with the ownership result (2a, 2b).
- Promote the single-screen finding to the main text with the auction-mechanism explanation (2c).
- Remove `M7_cs` from the tables and the figure legend, or widen its grid and report the result.
- State the 50.7% pair-recovery ceiling and the pair-level ROC of 0.573 in the text.
- Collapse the co-missing `missing:` indicator groups; stop reporting per-feature odds ratios
  marginally.
- Update coverage to 267 of 267; add the 2022 enforcement collapse and the mutable court field to
  the threats table.
- Rewrite the limitations note on the 43% of sanctioned firms outside the population: they are
  excluded by the three-year activity window and the 3-bid threshold, so precision is measured on
  the active, repeat-bidding part of the market by construction rather than by accident.

### Still running on my side

Nothing. R9 landed on 2026-10-13 and is written up above. Everything still outstanding needs
either Matt's files or Anna's reading.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
