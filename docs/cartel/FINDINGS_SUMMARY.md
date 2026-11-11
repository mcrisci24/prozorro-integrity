# Catching Cartels, findings, 2026-10-07

What I have established on the cartel-screening paper, what each finding changes in the
manuscript, and the two things I need to finish. Every number here is reproducible from scripts in
`data/` against public data or the warehouse; the long-form write-ups are `C1`–`C4` in this
directory.

Tags follow the project rules: `reproduced` means I ran it and got the number, `inspected` means I read
the code, `unavailable` means I could not run it and say why.

---

## Things that change a number in the paper

### 1. The DASU validation runs backwards. Drop it, and say why. `reproduced`

The referee told us to remove "independent check" from that heading. Here is the number that
justifies it rather than conceding it.

`T7_dasu_by_decile.csv` reports `monitored / tenders` and `violations / tenders`, both rising with
the score (ρ = +0.95 and +0.94). But `tenders per firm` rises **24.8x** from decile 1 to decile 10,
with a *perfect* rank correlation (ρ = +1.000). The quantity that tests whether DASU finds more
wrongdoing is **`violations / monitored`**, of the audits that happened, how many found something
- and it **falls monotonically, 63.7% → 54.7%, ρ = −1.000, p < 0.0001.** Negative in **8 of 8**
fold-model combinations, six at p < 0.05.

So conditional on being audited, a top-decile firm's tenders are *less* likely to be found
irregular than a bottom-decile firm's. The published gradient is monitoring selection plus
activity, exactly as the referee said.

**Changes:** delete the DASU validation claim; replace it with finding 2. One paragraph, with the
conditional column shown. Details: `C4` §6.

### 2. The ownership validation is roughly twice as strong as I first reported. `reproduced`

Joining 6.26M founder / beneficial-owner / director records from the Ministry of Justice EDR to
the scored firms, a source the models have never seen, outside the enforcement system entirely:

**Top-decile firms are 6.0–6.6x more owner-interlinked than deciles 2–5 among firms AMCU has never
sanctioned (n = 36,111)**, across the five main models, `M3b_no_identity`, the identity-free
variant, is at 6.46x. Averaging in the weak `M1c_cri` baseline (2.61x) gives 5.68x, and 5.49x on
all firms rather than never-sanctioned only.

My first pass said 3.06x, and that was my bug. I capped a party at 50 firms *within the scored
subset*, which let common Ukrainian person-names through, decile-1 pairs came from names attached
to a median of **376 firms nationally**, top-decile pairs from names attached to **57**. Capping on
national frequency instead removes the unexplained decile-1 bump (1.91x → 1.15x) and roughly
doubles the top-decile result. The noise had been diluting the signal. Stable across caps of 20
and 50.

One earlier claim does not survive: at the corrected cap all six models cluster at 6.0–6.6x, so
identity features are **not necessary** for the result, but it is no longer true that they hurt.

**Changes:** this becomes the paper's external validation, replacing DASU. Details: `C2` Result 3.

### 3. `M7_cs` is `M3_graphfeat` under another name. `inspected` + `reproduced`

They are identical in all 36 numeric columns, in both folds. `tune_cs` seeds the baseline as a
candidate with `scale = 0`, nothing in the 18-point grid beat it on the last train origin, and
`train.py:141` falls through to the raw M3 prediction. Correct & Smooth was never evaluated on
test.

That is a fine negative result, badly reported: the tables show 21 models where 20 are distinct,
and **four rows of `T4_paired_tests.csv` compare a model with itself**, delta 0.0, CI [0.0, 0.0],
p = 1.0. The grid has no `scale` below 0.5, so "no improvement" is partly a statement about the
grid.

**Changes:** drop `M7_cs` from `T3`, `T4` and the figure legend; one sentence saying label
propagation was tuned out. Or widen the grid to `scale ∈ {0.1, 0.25}` and report what it finds.
Details: `C4` §2.

### 4. Every recall figure in the pair-recovery table is relative to half the known pairs. `reproduced`

`T8` reports `positive_pairs_in_candidates = 1,050` against `positive_pairs_total = 2,072` at F1
(**50.7%**) and 964 of 1,749 at F2 (55.1%), and its recall columns use the in-candidate count as
the denominator. So `combined`'s `recall@5% = 0.417` is **21.1%** of all known cartel pairs.

More important for R6: the firm-level scores barely transfer to pairs. `firm_M6` ranks pairs at
**ROC-AUC 0.573**. Only the hand-built `combined` scorer works, and it is built from shared lots
and shared identity, which is close to AMCU's own method. **The paper's firm ranking does not tell
you which firms colluded with which**, that bounds the output to a watchlist, not a case.

**Changes:** state the 50.7% ceiling in the text, and state the pair-level limit plainly.
Details: `C4` §3.

### 5. The classic bid-rigging screens do not work on Prozorro. `reproduced`

`T6` ranks ten single features used alone. Sorted by PR-AUC lift, the order is identical in both
folds:

| Top four | PR lift F1 / F2 | | Classic screens | PR lift F1 / F2 | ROC F1 / F2 |
|---|---|---|---|---|---|
| `n_bids` | 1.99x / 1.80x | | `partner_win_asym` | 1.23x / 1.19x | 0.611 / 0.602 |
| `n_shared_file` | 1.82x / 1.66x | | `share_wins_not_cheapest` | 1.19x / 1.16x | 0.591 / 0.575 |
| `n_identity_links` | 1.82x / 1.67x | | `share_close_loser` | 1.06x / 1.05x | 0.558 / 0.556 |
| `n_shared_file_same_tender` | 1.62x / 1.57x | | `share_low_cv_lots` | 1.04x / 1.00x | 0.551 / 0.532 |
| | | | `share_within_10min` | **0.87x / 0.90x** | **0.485 / 0.500** |

The signal is activity and identity. Every behavioural screen from the collusion literature sits
between 1.00x and 1.23x. **`share_low_cv_lots`**, within-lot bid dispersion, the most-cited
bid-rigging screen there is, has no signal at all. **`share_within_10min`** is **below chance in
both folds**, and its lift@250 of 0.14x means the firms it puts at the very top are *less* likely
to be sanctioned than a random draw.

Those screens were built for sealed-bid auctions. Prozorro runs an open electronic reverse auction
where bidders see the current best price and revise, so dispersion and timing are generated by the
mechanism, not by intent. That is a real contribution and it is currently buried in a
supplementary table.

**Changes:** promote this to the main text as a finding, with the reason. Details: `C4` §7.

### 6. The register is complete now, and it barely matters. `reproduced`

267 of 267 snapshots against the paper's 144 of 264 (265 at the time of the rebuild, refreshed
in finding 12), the fix was 1.6 s spacing and a resume
manifest, not parallelism. 6,929 decision-firm rows (+609), 4,859 firms (+68), 3,433 events
(+376). Recomputing F1 against the rebuilt labels moves positives **1,745 → 1,764**. **+19, not
+609.** R19 is closed and closing it changed nothing.

Worth keeping anyway: the threats table can now say 267/267 instead of 144/264, and the court
fields recover annulled sanctions sitting in the labels as positives, though 94% of rows have no
court record, so the annulment robustness variant can only run on 6% of the data. **I said 34; I
am withdrawing that number.** Two independent classifiers (mine and the pipeline's regex) agree
on only 11 of the 41 rows they jointly flag, Jaccard 0.27, and reading the Ukrainian shows both
are wrong in opposite directions: `скасовано` attaches to a *court's* judgment, not to AMCU's
decision, so the keyword cannot tell you who won. The honest range is **11 to 41 of 424 court
records**, and settling it needs a Ukrainian reader. It is a well-scoped job for Anna and far
cheaper than the I.b sheet: 424 rows, one of four labels each. Details: `C1` §16.

**Changes:** update the coverage sentence; state the 6% ceiling on the annulment variant.
Details: `C1` §1–2, §10.

### 6b. The LR odds-ratio table: one fix, and a price result already in it. `reproduced`

`T9` reports 113 odds ratios per fold. Three checks:

**It is stable.** Not one feature is significantly positive in one fold and significantly negative
in the other, and the two coefficient vectors correlate at **+0.895** across independent origins.
This was the test I expected to fail. State it to reviewers.

**But the design matrix is rank-deficient.** Nine to eleven groups of features carry *byte-identical*
coefficients, covering ~26% of them, all `missing:` indicators that are always absent together
(seven lot-screen flags share one coefficient; four identity flags share another). Collapse each
group into one indicator; it also takes the feature count from 113 to about 90.

**And individual odds ratios are not effects.** Collinear near-duplicates take opposite signs in
the same fold: `n_shared_file` +0.311 against `n_identity_links` −0.437, though they perform
identically as single screens (PR-AUC 0.052431 vs 0.052419); `cobid_degree` +0.578 against
`cobid_wdegree` −0.427; `n_bids` +0.542 against `n_wins` −0.344. Report grouped or permutation
importance, or say in the caption that these are conditional and collinear.

**The useful part, a partial R9 answer sitting in the table.** Two price-side features are
significant in **both** folds:

| Feature | F1 OR | F2 OR |
|---|---|---|
| `log_mean_lot_value` | **1.663** [1.457, 1.914] | **1.682** [1.409, 1.890] |
| `share_lots_winner_not_cheapest` | **1.188** [1.013, 1.362] | **1.256** [1.072, 1.460] |

Sanctioned firms bid on larger lots, and they win lots where they were not the cheapest bidder -
replicated across origins. `med_rel_to_estimate` is significant at F1 (1.264) and not at F2
(1.163, CI touches 1.0), so directionally right but not robust. This is a price-consequence story
the paper can tell today. It is not the full R9: it says such firms are more likely to be *caught*,
not that the ranking identifies overpayment. Details: `C4` §8.

---

## Things that are checks passing, not problems

### 7. The results tables are arithmetically clean. `reproduced`

All 42 fold × model rows of `T3` satisfy `base_rate = positives/n`, `lift@k = p@k/base_rate` and
`r@k = p@k·k/positives` exactly, and every point estimate sits inside its own bootstrap interval
- 756 identities, zero failures. The failure mode that broke *Displaced, Not Diminished* does not
occur here. **This belongs in the response to reviewers.** Details: `C4` §1.

### 8. R7 is not supported by what is testable. `reproduced`

Per-office detection does **not** track where the training labels came from: Spearman is negative
in five of six models, median **ρ = −0.321**, where R7 predicts positive. No office is poorly
served (2.77x–4.91x in `M1_lr`), and the two **central-level** bodies are the best detected, not
the regional ones.

With the more stable outcome measure, median percentile rank rather than top-decile lift, it is
a clean null: median ρ = **−0.095**, **none of the six significant**, smallest p = 0.21.

Two limits stated honestly. Only **8 of 45 offices** have enough test positives, and that is
structural, not a threshold choice: lowering the floor from 10 to 5 to 3 returns the same eight
offices every time, because the other 37 have zero, one or two. And the leave-one-office-out
**retrain** is `unavailable`, see what I need, below. Details: `C3`.

### 9. Three alarms in the label parse, all benign. `reproduced`

`rows_dropped_future_dated: 3198` looks like a third of the labels because it is printed beside a
post-dedup count. On the same pre-dedup grain it is ~1.1% of rows against 0.01% here (453,950
pairs measured, 42 future-dated), and applying the guard to my register removes **1 of 6,853**
distinct rows. `snapshot_date` parses correctly for **266 of 266** resources. And the two
data.gov.ua dataset ids are **the same dataset**.

**R2 is also smaller than I said, and I withdraw my earlier figure.** The pipeline already keys on
`(amcu_body, decision_number, decision_date, edrpou)`, so the 743-row collapse I described cannot
happen. The real residual is that the key uses the *raw* office string, splitting 16 of 3,433
groups and costing 30 of 4,164 within-cartel pairs, 0.47% and 0.72%. One-line fix, no published
number moves. Details: `C1` §3, §12.

### 10. One thing the audit surfaced: enforcement collapsed in 2022. `reproduced`

AMCU issued **199 decisions in 2022** against 662 in 2021 and 623 in 2023, under a third of
normal. The same shape appears in the paper's own `T0`, so it is a property of the register, not
of either parse. The 2020-12-31 and 2021-12-31 origins carry the panel's lowest positive counts
(394 and 477) and their label windows run through the collapse. Belongs in the threats table as a
label-availability shock.

### 11. The "287 unexplained firms" is not a defect, and the population replicates. `reproduced`

I raised this as a possible pipeline defect: 287 AMCU-sanctioned firms appeared to meet the
3-bid screening criterion yet never entered the evaluated population. Running the pipeline's
**exact** rule against the warehouse (34.7 minutes, query id `01c79582-…`) closes it.

| | Firms |
|---|---|
| Independent replication of the screened population | **60,998** |
| Pipeline manifest, same origin | **60,993** |
| Difference | **5 (0.008%)** |

Of the 1,315 sanctioned firms absent from the population: **1,059 have no in-scope lot-bid inside
the three-year window at all, 256 have one or two, and zero pass the screen.** The 256 are not
near the boundary either: 142 have exactly one lot-bid and 114 have two.

The 287 was an artefact of my own query, which counted distinct tenders at any date before the
origin, with no procurement-method filter, against the 56.8% of bid records the direct VARIANT
path can see. **Withdrawn.** The screen is correct.

The 0.008% match is worth more than the retraction. It is an independent verification of the
population construction, built from the JSON upward rather than through the pipeline's own
stages, and nothing in the project had checked that against anything before.

**Changes:** the limitations text, not a result. The honest sentence is that the three-year
activity window and the 3-bid threshold together exclude 43% of the firms AMCU sanctioned in the
label period, so precision is measured on the active, repeat-bidding part of the market by
construction rather than by accident. Details: `C1` §14.

### 12. Register refreshed to 267 of 267. Nothing published moves. `reproduced`

Two snapshots were published after the rebuild (2026-10-05, 2026-10-12). Rather than re-run the
parse and silently restate every figure, I fetched and parsed them in isolation and diffed:

| | |
|---|---|
| Unique rows across the two new snapshots | 3,605 |
| Already in the register | 3,520 (**97.6%**) |
| Genuinely new | 85, all dated 2026-09-29 to 2026-10-09 |
| **Dated on or before the F1 label end (2026-09-21)** | **0** |

Every figure in these documents stands, and the coverage claim becomes **267 of 267**.

One thing did move: **78 court records changed in two weeks**, 49 rows gaining an outcome they
did not have and 29 having their text revised. Court outcomes are the register's mutable field,
so anything built on them is a moving target. That belongs in the threats table, and it means the
court work in finding 6 has to be re-run rather than done once. Details: `C1` §15.

### 13. A date-parsing bug I found in my own parser, and the register it did not break. `reproduced`

`pd.to_datetime(s, errors="coerce", dayfirst=True)` without `format=` infers one format from the
first element and applies it strictly. On Excel-derived ISO strings, `dayfirst=True` makes it
infer `%Y-%d-%m`, after which **every date whose day exceeds 12 becomes NaT**. On the two new
snapshots that silently dropped **5,601 of 7,409 rows (75.6%)**, and the first version of finding
12 reported "745 new in-window rows" on that basis. False, and caught before it went anywhere.

`dayfirst=True, format="mixed"` is the only correct call. `labels.py` already uses it; my
`parse_amcu.py` did not and is fixed.

**The committed register is not affected**, and I verified that rather than assuming it: its
dates run 72.7% day > 12 across all twelve months, where the misparse would have left only days
1 to 12 and 1,869 rows instead of 6,853. It escaped because its concat spans 228 heterogeneous
files whose first element defeated format inference. Luck, not design. Details: `C1` §17.

### 14. The ranking has no economically meaningful price consequence (R9). `reproduced`

2,340 s and 97.5 GB against the warehouse. Median winning bid as a fraction of the buyer's own
estimate, by score decile, single-lot tenders only.

| Decile | 1 | 3 | 5 | 7 | 10 |
|---|---|---|---|---|---|
| Median winning bid / estimate | **0.9967** | 0.9608 | 0.9639 | 0.9673 | **0.9741** |
| Single-bidder share | 48.6% | 29.8% | 23.1% | 20.0% | 15.0% |
| Distinct buyers | 3.2 | 6.5 | 8.8 | 14.6 | 60.7 |

- All ten deciles: Spearman **+0.333, p = 0.35**, and not significant in any of the five models.
- Excluding decile 1: +0.833, p = 0.005, but the range is **1.3 percentage points** of the
  estimate. Ordered, and economically trivial.
- Top decile only, sanctioned against never-sanctioned: 0.9709 against 0.9741, **Mann-Whitney
  p = 0.49**. No difference, wrong sign.

**The ranking does not find firms that win at higher prices.** State it. A screen that locates
coordination without a demonstrable price consequence is still worth an agency's time, but it
cannot be sold as money recovered. Descriptively, the median winner pays 96 to 97% of the
estimate at every score level.

### 15. What the score does track, with perfect rank correlation. `reproduced`

| | Decile 1 | Decile 10 | Spearman | p |
|---|---|---|---|---|
| Buyer concentration (HHI) | 0.564 | 0.231 | **-1.000** | < 0.0001 |
| Distinct buyers | 3.2 | 60.7 | **+1.000** | < 0.0001 |
| Share of lots with one bidder | 48.6% | 15.0% | **-1.000** | < 0.0001 |

High-scoring firms bid widely, to sixty buyers, in contested lots. Low-scoring firms are captive
suppliers on three buyers, half their lots uncontested, winning 52% of the time because nobody
else turns up.

This settles the decile-1 anomaly from a second, independent direction: it is a structurally
different population, not a coordination cluster. It also restates the selection concern
precisely, since the score is ordered by how broadly a firm bids and AMCU prosecutes firms that
bid broadly. The answer to that is still finding 2. Details: `C4` §9.

---

## A warehouse trap everyone querying BRONZE needs to know. `reproduced`

**48.3% of `BRONZE_RAW_TENDERS` rows store `DATA` as a VARCHAR JSON string, not a VARIANT object.**
A path expression on a VARCHAR returns NULL, no error, no auto-parse, so `data:bids` finds
**zero** bids in 13,890,558 rows:

| Stored as | Rows | `data:bids` has a bid | with `TRY_PARSE_JSON` |
|---|---|---|---|
| `OBJECT` | 14,889,284 | 2,039,217 | 2,039,217 |
| `VARCHAR` | 13,890,558 | **0** | **1,549,369** |
| total | 28,779,842 | 2,039,217 | **3,588,586** |

**The direct path silently returns 56.8% of the bid-bearing tenders.** `00_base.sql` already
guards against this, so nothing in the paper is affected, but it caught me, and it invalidated my
own first warehouse result (`C1` §11, now retracted). **This should go in `DATA_ACCESS.md`**, since
it produces a plausible, internally consistent, wrong answer, which is worse than an error.
Details: `C1` §13.

---

## What I need from you

1. **`firm_features_2018-12-31.parquet` … `firm_features_2023-12-31.parquet`**, or just the F1
   pair. The `build` stage writes them to the cloud run directory and they are not in the repo.
   With them I can run the leave-one-office-out retrain that actually closes R7, using the eight
   offices in `C3` as folds, and verify `T3` against the features rather than against itself.
   This is the single highest-value thing you can send.
2. **The F2 score files.** Only F1 scores are committed, so the rebuilt-label recompute and the
   ownership validation both run on F1 only. F2 draws on the snapshot range where the old
   throttling bit hardest, so it is the fold most likely to move.
3. **A bigger warehouse for two queries, or permission for one view.** The parse guard above means
   every bronze scan re-parses 13.9M JSON strings. On X-Small, one month's slice takes 23.8 s for a
   bare aggregate, so the full table is ~25 minutes before any flatten, a faithful replication of
   the screening rule ran 80 minutes without finishing. A read-only view in a dev namespace
   (`PROZORRO.DEV_MARK.V_TENDERS`) would fix it permanently and costs nothing to store, but it is a
   write, so I am not creating one without you saying yes.

## Ready for Anna now, and it is small

`data/amcu/court_annotation_sheet.csv` plus `docs/annotation/COURT_ANNOTATION_RUBRIC.md`.

424 rows of court text, one of five labels each, sorted so the rows that matter come first:

| | Rows | What is needed |
|---|---|---|
| Classifiers disagree | **30** | arbitration; these decide the count |
| Both say annulled | 11 | confirm |
| Neither flags it | 383 | sample 50, report the error rate |

So the real job is **30 rows**, not 424. The rubric carries the trap written out with two real
examples from the sheet: `скасовано` attaches to a court's judgment, not to AMCU's decision, so
the same verb means `upheld` in one row and `annulled` in another, and the deciding phrase is the
final disposition. The sheet is UTF-8 with BOM so it opens straight in Excel, and it carries no
firm information beyond the public identifier.

This is a much better first ask than the 75-row I.b specification sheet. It needs legal-outcome
reading rather than judgement about procurement language, and it unblocks a number the paper
currently states wrongly. Anna's window opened on 11 October.

## Still open on my side

- ~~Adjudicating the 287.~~ **Settled. See finding 11.**
- ~~The register is one snapshot behind.~~ **Settled at 267 of 267. See finding 12.**
- ~~R9, the economic outcome.~~ **Answered 2026-10-13, and the answer is no. See finding 14.**
- **Annotation.** The 75-row I.b sheet still needs Anna.

## Addendum, 6 November 2026: what changed after 27 October

`reproduced` unless marked. Details in C15 and C16; the current full statement of results is
`deliverables/Mark_Crisci_Results_To_Date.docx` (seventeen sections, seven recommendations).

- **Criminal route (C15).** 43,477 verdicts for fraud, embezzlement, abuse of office and
  bribery: 1,157 procurement convictions, mostly naming buyers. 4 of the 367 pair firms
  appear, the same rate as any bidder. Still no criminal conviction for bid rigging.
- **Which buyers award to the 188 pairs (C16 A).** Pairs bid together on 1,697 lots in
  2020-2022 (one of the two won 1,074) and on 30 since. Spread across buyers (top 10 hold
  10%), concentrated by region: Zhytomyr 4.3x its share.
- **How spread out each buyer's business is (C16 F).** Median top-supplier share 11.5%
  across 10,096 buyers; 81 give one firm half or more; mostly small markets.
- **Favouritism beyond expectation (C16 B).** 371 favoured relationships at 291 buyers. Not
  linked to AMCU (p = 0.71); linked to DASU findings that a bid should have been rejected
  (54.6% vs 37.6%, 1.45x).
- **Cheapest or familiar (C16 C).** Price alone AUC 0.795, track record 0.565, combined
  0.841; the cheapest newcomer loses about one time in three.
- **Subcontracting (C16 D).** 1.4% of contested winning bids declare a subcontractor; 62
  lots name a rival from the same lot; none among the pairs. Post-award subcontracting is
  `unavailable` in public data.
- **Exclusion windows (C16 E).** 221 AMCU-sanctioned firms won 1,700 lots within three years
  of their own decision; a list to check, not a list of breaches.
- **Data trap.** Martial-law masking zeroes 4.6% of pre-invasion tenders in this window;
  every new result excludes them.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
