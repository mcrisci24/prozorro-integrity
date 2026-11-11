# Contribution 1, rebuilding the AMCU ground truth

**Date:** 2026-10-01 · **Status:** `reproduced`, from public data only.
**Addresses referee issues R19 (register-coverage fragility) and R2 (duplicate decisions).**

Source: `data.gov.ua` dataset `1b98d102-0b52-44ba-882f-5f6a559ff81c`, "Зведені відомості про
рішення органів Комітету ... спотворення результатів торгів", 265 weekly snapshots,
last updated 2026-09-28. Scripts: `data/amcu/fetch_amcu.py`, `data/amcu/parse_amcu.py`.

The study design cites a different dataset id (`2d328664-…`). **Resolved 2026-10-07: it is the
same dataset.** Both ids return identical `package_show` payloads, same title, same notes, same
`metadata_modified` (2026-10-05T11:29:19), same 266 XLS resources spanning 2021-06-07 to
2026-10-05. The portal resolves both the package id and its alias. So the two runs are pulling the
same register and their coverage figures are directly comparable. Script:
`data/amcu/dataset_id_check.py`.

Note that the register has since published a **266th** snapshot (2026-10-05), so this rebuild's
"265 of 265" is complete as of 2026-09-28 and one snapshot behind today.

---

## 1. Coverage

| | Paper (v3.4) | This rebuild |
|---|---|---|
| Snapshots retrieved | 144 of 264 | **265 of 265**, and 267 of 267 as of 2026-10-13 (§15) |
| Lost to throttling | 84 | **0** |
| No identifier column | 36 | 37 (the same files; genuinely unusable) |
| **Usable snapshots** | **144** | **228** |

The previous attempt was defeated by data.gov.ua throttling. The fix was not parallelism but
1.6 s spacing, exponential backoff on 429/5xx, and a per-file status manifest so a partial run
resumes instead of restarting. First pass took 231; a single resumed retry took the remaining 34.

## 2. What the extra snapshots are worth

| | Paper | This rebuild | Change |
|---|---|---|---|
| Decision × firm rows | 6,320 | **6,929** | +609 (+9.6%) |
| Distinct firms | 4,791 | **4,859** | +68 |
| Decision events | 3,057 (groups) | **3,433** | +376 |
| Court outcomes recorded | not reported | 424 rows (6.1%) | new |

Every metric in the paper is computed against this label set, so the base rate, the positive
counts per origin, PR-AUC and precision@k all move.

**One gap runs the other way and must be stated.** The paper's range starts 2018-01-08; this
rebuild starts **2018-04-24**. The paper has early-2018 decisions this does not. Likely held in
the 37 identifier-less files or recovered from another source. Resolve before claiming strictly
superior coverage.

## 3. R2, **corrected 2026-10-07.** The claim made here was wrong; the real defect is small

> **Correction.** The original version of this section said the pipeline deduplicates on
> `(decision_number, code)`, that this destroys 743 rows, and that it fuses unrelated firms into
> single cartel groups. That was written before the paper's code was available. It is wrong.
> `papers/cartel-screening/src/cartel/labels.py:189` uses
>
> ```python
> key = ["amcu_body", "decision_number", "decision_date", "edrpou"]
> dec["group_id"] = dec.groupby(["amcu_body", "decision_number", "decision_date"]).ngroup()
> ```
>
> The office and the date are already in the key, so the fusion failure mode does not occur. The
> 743-row figure described a key the pipeline never used. **Withdrawn.**

Script: `data/amcu/group_key_test.py`. Output: `data/amcu/group_key_results.csv`.

### What is still true about the underlying column

`decision_number` on its own is not unique, 736 of 1,774 numbers carry more than one decision
date and 274 more than one office, so a loose key *would* be unsafe. Measured on the rebuilt
register, `(number, code)` collapses 6,853 dated rows to 6,186, destroying **667**. The pipeline
does not use that key, so the loss does not occur. This is now only an argument for keeping the
key as it is.

### The real defect, in the direction R7 actually alleged

The key uses the **raw** `structuralUnit` string. 58 raw spellings denote 45 offices. When one
office is spelled two ways across snapshots, one decision becomes two `group_id`s, so a cartel
is counted as two smaller cartels, `n_firms` per group is understated, and because `group_id` is
the bootstrap cluster, members of one cartel land in different clusters and the cartel-clustered
intervals come out too narrow.

| | Raw spelling (shipped) | Normalised office |
|---|---|---|
| Decision groups | 3,449 | **3,433** |
| Groups with 2+ firms | 3,085 | 3,098 |
| Within-cartel pairs (the pair-recovery denominator) | 4,134 | **4,164** |

- Spurious extra groups: **16** (0.5% inflation)
- Normalised groups split by spelling: **16 of 3,433 (0.47%)**
- Firm-rows sitting in a split group: **46**
- Pairs lost to spelling variants: **30 (0.72% of the target)**

**So R2 is real but negligible, well under one percent on every quantity it touches.** Fixing it
is a one-line change (normalise `amcu_body` before keying) and costs nothing, but it will not move
a published number. Reporting it as a material defect would be an overstatement, and the earlier
version of this section was exactly that.

Recommended key, unchanged: `(decision_number, decision_date, body_norm, code)`, with
`body_norm`, not the raw string.

## 4. Office names

60 raw spellings normalise to **45** distinct offices. The referee counted 46 raw; more snapshots
surface more variants.

R7 requires performance broken out by regional office and leave-one-office-out training, so this
normalisation is a prerequisite for that analysis rather than cosmetic.

## 5. The identifier split, and what it means for ownership validation

| Code length | Rows | Scheme |
|---|---|---|
| 8 | 4,894 | EDRPOU, legal entity |
| 10 | 2,018 | RNOKPP, sole trader |
| 6, 9, 11 | 17 | malformed |

**29.1% of AMCU positives are sole traders.** Sole traders cannot be joined to the state company
register at all: the FOP open-data file carries no identifier field
(`docs/audit/P5R_registry_join_test.md` §3a). So the ownership validation in Contribution 2 can
speak to about 71% of the positive class, and the excluded 29% is not a random subset.

This also matters independently of ownership work. Any firm-level attribute sourced from the
company register is unavailable for nearly a third of the sanctioned firms.

## 6. Court outcomes are recoverable

Each snapshot carries `courtCaseNumber`, `theNameOfTheCourt`, `dateOfCourtDecision`,
`theContentOfTheCourtDecision`, plus fields for AMCU's own review of a decision. 424 rows (6.1%)
have a court outcome.

The threats table states annulments are "handled in a robustness variant". With the full court
fields, annulment handling becomes a measured quantity, and a stricter label becomes available:
decisions that survived judicial challenge versus those annulled. That is a materially different
ground truth from "appeared in the register".

## 7. Reproducing this

```
py -3.12 data/amcu/fetch_amcu.py     # resumable; safe to re-run
py -3.12 data/amcu/parse_amcu.py     # ~8 min, 265 workbooks
```

Output `data/amcu/amcu_decisions.csv`: `decision_number, decision_date, amcu_body, body_norm,
firm_name, code, court_case, court_outcome, src`. Identifier discipline: digits only, leading
zeros preserved, 7-digit codes padded to 8, EDRPOU and RNOKPP never coerced into one namespace.

## 8. Not yet done

- Reconcile the missing January–April 2018 decisions.
- Map the 45 normalised offices to the six inter-regional offices plus central AMCU, as R7 needs.
- Re-run the paper's metrics against the rebuilt label set and report how far they move.
- Parse the court-outcome text into annulled / upheld / pending.

---

## 9. Court outcomes, classified. `reproduced` 2026-10-02.

`data/amcu/classify_court.py` classifies the free-text Ukrainian court result on each row into
upheld / annulled / remanded / closed / unclear. Patterns are ordered so annulment and remand
wording is tested before the generic "left unchanged" phrases, because a single cell often
carries several numbered clauses. Morphology is handled explicitly: `відмов-` covers
відмова/відмову/відмовлено/відмовити, `[ву]` covers both prepositions, and `задоволен-` covers
verb and noun forms, which invert the word order.

| Status | Rows | Share of those with an outcome |
|---|---|---|
| upheld | 358 | 84.4% |
| **annulled** | **34** | **8.0%** |
| unclear | 18 | 4.2% |
| closed without a merits ruling | 12 | 2.8% |
| remanded | 2 | 0.5% |

### What this does and does not license

**It does give a stricter label.** 34 decision-firm rows are sanctions that did **not** survive
judicial challenge. Using them as positives is mislabelling. Using them as negatives is also
wrong: conduct was found and then set aside, frequently on procedure rather than on the merits.
They should be a third category, or excluded with the exclusion reported.

**But court coverage is sparse, and that is the more important finding.** Only 424 of 6,929 rows
(6.1%) carry any court record at all. **93.9% have none**, and the register does not distinguish
"never challenged" from "challenge not recorded". So:

- Known-annulled is **0.49% of all label rows**. On the recorded subset, annulment is rare, which
  is reassuring for the paper's robustness.
- But the robustness variant the threats table promises can only be computed on 6% of the labels.
  It cannot establish an annulment rate for the register as a whole.

Stating it as "annulments are rare" would overreach. The defensible claim is that among decisions
with a recorded court outcome, 8.0% were annulled, and that court status is unobserved for the
other 94%.

### Residual

18 rows (0.26% of all labels) resist classification. Most are procedural returns
("позовну заяву повернуто без розгляду"), one is a typo (`позивних` for `позовних`), and one is
genuinely ambiguous about who was appealing. They need a human read rather than more regex; over-
tuning patterns on a handful of cases produces a brittle classifier, which is the mistake screen
I.b already made in this project.

Of the 34 rows my classifier calls annulled, 27 are 8-digit EDRPOU and 3 are 10-digit RNOKPP.
(That 34 is withdrawn as a count; see §16. The identifier split is unaffected by the
classification question.)

Output: `data/amcu/amcu_decisions_court.csv`, the register plus a `court_status` column.

---

## 10. Do the rebuilt labels move the headline? Mostly no. `reproduced` 2026-10-02.

Recomputed the F1-fold metrics against the rebuilt register (`data/amcu/recompute_metrics.py`),
test origin 2022-12-31, labels to 2026-09-21.

| | Paper (144/264) | Rebuild (265/265) |
|---|---|---|
| Screened population | 60,466 | 60,466 (identical) |
| Test positives in that population | 1,745 | **1,764** |
| Base rate | 0.0289 | 0.0292 |

**+19 positives, not +609.** The extra snapshots add 609 decision-firm rows to the register, but
almost none of them land inside this fold's screened population.

| Model | PR-AUC (rebuild) | PR-AUC (paper) | Lift | ROC | P@100 |
|---|---|---|---|---|---|
| `M2_identity` | 0.0885 | 0.0913 | 3.0x | 0.757 | 0.140 |
| `M1_screens` | 0.0825 | 0.0822 | 2.8x | 0.748 | 0.210 |
| `M3b_no_identity` | 0.0823 | 0.0836 | 2.8x | 0.749 | 0.250 |
| `M1_lr` | 0.0802 | 0.0903 | 2.8x | 0.746 | 0.170 |
| `M0_activity` | 0.0711 |, | 2.4x | 0.738 | 0.140 |
| `M1c_cri` | 0.0488 |, | 1.7x | 0.661 | 0.060 |

**Conclusion: the coverage gap was real but benign for this fold.** R19 is closed, and closing it
did not change the result. Reporting otherwise would overstate what the rebuild bought.

### What the rebuild is still worth

1. **R2 is the live defect, not R19.** The unsafe decision key destroys 743 rows and fuses
   unrelated firms into single cartel groups, which corrupts the cartel-clustered bootstrap and
   the pair-recovery target. That is a correctness problem, not a coverage problem.
2. Annulled sanctions sit in the labels as positives. **The count is between 11 and 41 and is
   not yet established**; see §16, which withdraws the "34" stated earlier.
3. **Coverage is now provably complete**, so "snapshot coverage is reported, including any
   snapshot not downloaded" in the threats table can be stated as 267/267 (see §15) rather than
   144/264.
4. **Other origins are untested.** This checks F1 only. The F2 fold and any future 2024 origin
   may be more sensitive, because later origins draw on the snapshot range where throttling
   previously bit hardest.

### A gap worth noting

Of 3,079 firms sanctioned after the origin and not already seeds, only **1,764 (57%) appear in
the screened population at all.** The other 43% never enter the evaluation. Some will be sole
traders, some non-bidders, some below the 3-bid screening threshold. Whatever the mix, the
paper's precision is measured against a little over half of the firms AMCU actually sanctioned in
the window, which belongs in the limitations rather than being discovered later.

### Caveat on the comparison

`M6_ensemble`, the model the paper headlines at PR-AUC 0.1012, is **not among the committed score
files**, so the closest comparator above is the best single model. The per-model deltas are the
reliable comparison; the ensemble cannot be rechecked from what is in the repository.

---

## 11. The 43% gap, decomposed, **the numbers below are wrong. See §13 and §14.**

> **Correction, 2026-10-07 (same day).** Every count in this section was produced by a query
> that reached the JSON with `t.DATA:tenderID` and `t.DATA:bids` directly. **48.3% of
> `BRONZE_RAW_TENDERS` rows store their payload as a VARCHAR JSON string rather than as a native
> VARIANT object**, and a path expression on a VARCHAR returns NULL, so those rows contributed
> nothing. The query saw **2,039,217 of 3,588,586 bid-bearing tenders, 56.8%.** Measured, not
> inferred: see §13. The decomposition below is therefore computed against a little over half the
> bid records, "never bid at all" is overstated, and the 287 is a **lower bound**, not an upper
> one. Kept here only so the correction is auditable.


Of 3,079 firms sanctioned after the 2022-12-31 origin (seeds excluded), only 1,764 appear in the
60,466-firm screened population. Query of `PROZORRO.BRONZE.BRONZE_RAW_TENDERS`
(28,779,842 rows, the first reproduced count against the reported ~28.78M) decomposes the 1,315
absent firms:

| Reason | Firms | Share of absent | Verdict |
|---|---|---|---|
| Never bid at all | 642 | 48.8% | benign, outside the universe |
| Bid 1–2 times overall | 213 | 16.2% | below the 3-bid screen |
| All bids postdate the origin | 158 | 12.0% | benign, correctly excluded from a T-dated population |
| Bid 1–2 times before the origin | 15 | 1.1% | below the screen |
| **Bid 3+ times before the origin** | **287** | **21.8%** | **unexplained** |

**287 firms met the stated screening criterion and were sanctioned in the label window, yet are
absent from the evaluated population.** That is 9.3% of all post-origin positives. Adding them
would take the fold's positives from 1,764 to roughly 2,051, a 16% increase, which moves the base
rate and every metric computed against it.

**Not yet a confirmed defect.** Three benign explanations remain open and need the pipeline's own
screening code to adjudicate:

1. The paper may count **lots or bid records** rather than distinct tenders. This query counts
   distinct `tenderID` where the firm appears as `bids[].tenderers[0].identifier.id`.
2. The screen may require bids **inside the 3-year feature window** (2020–2022), not merely
   before the origin.
3. Identifier normalisation may differ. Leading zeros are preserved here; a pipeline that casts
   codes to integers would drop firms whose codes begin with zero.

Any of those would explain some of the 287. None obviously explains all of them, and the question
is worth settling because precision is currently measured on a population that excludes firms the
regulator did sanction.

**Also established in the same session:** `PROZORRO.SILVER` contains **zero tables** visible to
`PROZORRO_READ_DEV_ROLE`. The handoff and the original architecture notes describe
`PROZORRO.SILVER.SILVER_{TENDERS,AWARDS,BIDS,...}` as a core layer. Either the layer was never
built, was dropped, or is not granted. This has been an open question since the first session and
is now answered as far as this role can see.

Scripts: `data/amcu/gap_query.py`. Outputs: `absent_firm_bids.csv`,
`absent_firm_bids_dated.csv`.

---

## 12. Label-parse audit: three alarms checked, all three benign. `reproduced` 2026-10-07.

With the pipeline's code in hand, three things in its own `labels_amcu` metrics block looked
wrong. All three were chased down and none is a defect. Recording them because the next person
to read that metrics block will have the same three reactions.

### 12a. `rows_dropped_future_dated: 3198` is not a third of the labels

The shipped `results/REPORT.md` prints `decision_firm_rows: 6,320` and the metrics file carries
`rows_dropped_future_dated: 3,198` beside it. Read together those suggest a third of the label
set is being thrown away by

```python
future = allrows["decision_date"] > allrows["snapshot_date"] + pd.Timedelta(days=7)
```

They are **not the same grain.** 6,320 is the count after the union over snapshots is
deduplicated; 3,198 counts row-snapshot pairs before dedup. Each weekly snapshot re-lists a
rolling three-year window, so the pre-dedup total is hundreds of thousands of rows.

Measured on the independent parse of the same register (`data/amcu/prededup_future_count.py`):

| | |
|---|---|
| Row-snapshot pairs with a usable code and date, 228 usable snapshots | **453,950** |
| Pairs per snapshot | 1,991 |
| Pairs failing the same guard | **42 (0.01%)** |
| Snapshots with any future-dated row | 21 of 228 |
| Implied pre-dedup total for the pipeline's 144 snapshots | ~286,700 |
| So its 3,198 is about | **1.1% of its rows** |

So the guard removes ~1.1% in the shipped run against 0.01% here. That is a real ~100x rate
difference and the residual ~3,100 rows are likely where `decision_date_min: 2018-01-08` comes
from, against 2018-04-24 here. But **1.1% is not 33.6%**, and the effect on the register is
smaller still: applying the guard to this register removes **1 of 6,853 distinct decision-firm
rows (0.01%)**, because a row dropped from one snapshot is re-listed by another and the union
absorbs it (`data/amcu/apply_future_guard.py`).

**Verdict: benign.** The only change worth making is to print the denominator next to the
numerator in the report, so the figure stops looking like a catastrophe.

### 12b. `snapshot_date` derivation is correct

The guard depends entirely on `snapshot_date`, which is parsed out of the resource name with
`(\d{2})[._](\d{2})[._](\d{4})` and falls back to the portal's `last_modified` / `created`
timestamp, which the code's own comment calls unreliable, and which is badly wrong in places
(one 2021-06-07 snapshot carries `created: 2019-10-07`).

Checked against the live catalogue, all 266 XLS resources (`data/amcu/future_date_test.py`):

- regex matches: **266 of 266**
- falls back to the portal timestamp: **0**
- disagreements with a permissive pattern that also accepts `-` and `/`: **0**

**Verdict: not a defect.** The fallback path is never taken.

### 12c. The two dataset ids are the same dataset

`config/study.yaml` names `2d328664-…`; this rebuild pulled `1b98d102-…`. Both resolve to
identical `package_show` payloads, same title, same notes, same `metadata_modified`, same 266
resources spanning 2021-06-07 to 2026-10-05 (`data/amcu/dataset_id_check.py`).

**Verdict: same register.** The coverage figures are directly comparable, and §1 above stands.

### 12d. One thing the audit did surface: enforcement collapsed in 2022

Decisions per year in the rebuilt register:

| 2018 | 2019 | 2020 | 2021 | **2022** | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| 196 | 738 | 708 | 662 | **199** | 623 | 1,167 | 1,517 | 1,043 |

AMCU issued **less than a third** of its normal volume in 2022. The F1 label window opens on
2022-12-31 so it is not directly affected, but the 2021-12-31 origin's two-year train window runs
straight through the collapse, and any origin inside 2022 is drawing on a year when the regulator
was barely operating. Positive counts at the 2020-12-31 and 2021-12-31 origins (394 and 477) are
the lowest in the panel, which is consistent. This belongs in the threats table as a label-
availability shock, not a model property.

---

## 13. The warehouse fact that invalidated §11: half of BRONZE is a JSON *string*

`reproduced` 2026-10-07, against Snowflake. This is the most important thing established this
session, because it silently breaks any ad-hoc query written against the bronze layer.

`PROZORRO.BRONZE.BRONZE_RAW_TENDERS.DATA` is declared `VARIANT`, but a VARIANT can hold a parsed
object *or* an unparsed string, and this table holds both:

| `TYPEOF(data)` | Rows | Share |
|---|---|---|
| `OBJECT` | 14,889,284 | 51.7% |
| `VARCHAR` | 13,890,558 | **48.3%** |
| **Total** | **28,779,842** | |

A path expression on a VARIANT that holds a string returns NULL. It does not error and it does not
auto-parse. So `data:bids` is NULL for every one of those 13.9M rows, `ARRAY_SIZE(data:bids)` is
NULL, and `LATERAL FLATTEN(input => data:bids)` emits no rows at all.

Measured directly, one query, both paths side by side:

| Stored as | Rows | `data:bids` has ≥ 1 bid | `IFF(TYPEOF=VARCHAR, TRY_PARSE_JSON(data), data):bids` has ≥ 1 bid |
|---|---|---|---|
| `OBJECT` | 14,889,284 | 2,039,217 | 2,039,217 |
| `VARCHAR` | 13,890,558 | **0** | **1,549,369** |
| **Total** | **28,779,842** | **2,039,217** | **3,588,586** |

**The direct path sees 56.8% of bid-bearing tenders and silently drops 43.2%.** Query id
`01c79576-0303-5dc8-001b-805b01a0c56a`, 678.5 s.

### Consequences

1. **§11 of this document is wrong** and has been marked as such. Its "never bid at all: 642" is
   overstated and its headline "287 bid 3+ times before the origin and are still absent" is a
   **lower bound**, because the missing 43% can only add bids, never remove them.
2. **Matt's pipeline is not affected.** `papers/cartel-screening/sql/snowflake/00_base.sql` opens
   with exactly the right guard:

   ```sql
   SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
   FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL
   ```

   He hit this and handled it. Nothing in the paper is in question from this.
3. **Anyone else querying BRONZE needs to be told.** This is the kind of defect that produces a
   plausible, internally consistent, wrong answer, which is worse than an error. It should go in
   `DATA_ACCESS.md`.
4. **It is also the cost driver.** The guard forces a per-row `TYPEOF` plus a parse of 13.9M JSON
   strings, which defeats columnar access. On the X-Small warehouse this role has, a bare
   min/max aggregate over one month's slice (471,458 rows) takes 23.8 s, so the full table is
   roughly 25 minutes before any flatten. The faithful replication of the screening rule ran 80
   minutes without finishing; a pruned version hit a 30-minute statement timeout. Both were
   correct, just unaffordable at this warehouse size.

### What would unblock the remaining warehouse work

- A larger warehouse for the duration of one or two queries, or
- permission to materialize a parsed view once in a dev namespace, `CREATE VIEW
  PROZORRO.DEV_MARK.V_TENDERS AS SELECT IFF(TYPEOF(data)='VARCHAR', TRY_PARSE_JSON(data::STRING),
  data) AS d, … `, which is a write and therefore needs explicit approval under the project rules
  rule 5. A view costs nothing to store and would remove the repeated parse from every future
  query.

### Incidental: `_SOURCE_FILE` is month-partitioned but not date-clean

`_SOURCE_FILE` runs `data_parquet/2015-02.parquet` … `data_parquet/2026-04-chunk9.parquet`, 5,835
files, and aggregates over it are fast (4.8 s for a distinct count). But the month is **not** the
tender's creation month: the `2021-03` slice contains tenders with `dateCreated` from 2015-11-25
to 2021-03-31 and `tenderPeriod.endDate` out to 2022-01-22. So it looks like a modification-month
snapshot and **cannot be used to prune by tender date**. One `_INGESTED_AT` value for the whole
table (2026-04-23 19:03:09), so that is no help either.

Also visible in `PROZORRO.BRONZE`: `RAW_DOZORRO_TENDERS` and
`INCOMPLETE_RAW_DOZORRO_MONITORINGS`, neither referenced by the cartel pipeline.

---

## 14. The 287 are not a defect. The screen is correct, and the population reproduces. `reproduced` 2026-10-07.

Script: `data/amcu/exact_screen_cheap.py`. Query id `01c79582-0303-5fcc-001b-805b019e8cb6`,
2,079 s (34.7 min) on the X-Small warehouse, 257 rows returned. Output:
`data/amcu/exact_screen_absent.csv`.

§11 asked whether 287 AMCU-sanctioned firms that bid 3 or more times before the test origin were
being wrongly dropped from the evaluated population, and listed three benign explanations that
could only be settled with the pipeline's own screening rule. That rule is now known exactly, from
`config/study.yaml` plus `build.py:FIRM_SQL`:

> `n_bids >= 3`, where `n_bids` counts distinct **(tender, lot)** pairs with `event_date` inside
> **(2019-12-31, 2022-12-31]**, in one of 16 competitive procurement methods, UAH or null
> currency, with bid and lotValue status not `deleted` or `draft`, one row per (tender, lot, firm)
> keeping the last bid.

Applying that rule, with the VARCHAR parse guard §13 requires:

### Result 1: the screened population reproduces almost exactly

| | Firms |
|---|---|
| Independent replication, >= 3 **lot-bids** in the window | **60,998** |
| Pipeline manifest, same origin | **60,993** |
| Difference | **5 (0.008%)** |
| Same rule counting distinct **tenders** rather than lot-bids | 60,266 |

Five firms out of sixty-one thousand. The replication was built from the JSON upward, independently
of the pipeline's DuckDB stages, and it pruned the tender-creation range to [2019-01-01,
2023-07-01) and skipped the `d:lots` flatten (both deviations documented in the script header), so
an exact match was never expected. **0.008% is an independent verification of the population
construction**, which nothing in the project had previously checked against anything.

It also disposes of the lot-versus-tender question §11 raised: counting distinct tenders instead of
lot-bids gives 60,266, which is 727 short. The pipeline counts lot-bids, and that is what the
manifest number matches.

### Result 2: none of the absent firms should be in the population

| Reason | Firms | Share |
|---|---|---|
| No in-scope lot-bid inside the window at all | **1,059** | 80.5% |
| 1 or 2 lot-bids, below the 3-bid screen | **256** | 19.5% |
| **3 or more lot-bids: passes the screen, still absent** | **0** | **0%** |

Zero. And the 256 that do bid in the window are not near the boundary: 142 have exactly one
lot-bid and 114 have two. Not one firm sits at the edge in a way that would suggest a threshold
artefact.

### What this settles

**The 287 was an artefact of my own query, not a property of the pipeline.** §11 counted distinct
tenders at *any* date before the origin, with no procurement-method filter, against the 56.8% of
bid records the direct VARIANT path can see (§13). The pipeline's screen requires bids inside the
three-year feature window, which is the second of the three benign explanations §11 listed. It was
the right answer.

So, of the three hypotheses §11 could not choose between:

1. lots versus tenders, **ruled out**: the pipeline counts lot-bids, and counting tenders instead
   moves the population by 727, not by 1,315;
2. the three-year window rather than "any time before the origin", **confirmed**: it accounts for
   1,059 of the 1,315 on its own;
3. identifier normalisation, **not needed**: the remaining 256 are all explained by the 3-bid
   threshold.

**Nothing in the paper changes.** What changes is the limitations text: the 43% of sanctioned
firms that never enter the evaluation are absent for defensible reasons, and that can now be
stated with a decomposition instead of being left as an open worry. The honest sentence is that
the screen's three-year activity window and 3-bid threshold together exclude 43% of the firms AMCU
sanctioned in the label period, so precision is measured on the active, repeat-bidding part of the
market by construction, not by accident.

### The residual caveat

The replication is a *lower* bound in one direction: the pruned tender-creation floor of
2019-01-01 would miss a tender created in 2018 whose tender period closed inside the window. The
60,998 against 60,993 shows that cannot be large, and the direction of the remaining deviations
(no `d:lots` inner join, so fewer bids dropped) is permissive, meaning a firm found below the
screen here would also be below it under the faithful rule. For the question actually asked, that
is the direction that matters: no firm was wrongly excluded.

---

## 15. Register refreshed to 267 of 267, and nothing published moves. `reproduced` 2026-10-13.

Script: `data/amcu/snapshot_delta.py`. Output: `data/amcu/snapshot_delta.csv`.

Two snapshots have been published since the rebuild, dated 2026-10-05 and 2026-10-12, taking the
catalogue to **267**. Re-running `parse_amcu.py` would overwrite the register every figure in
`docs/cartel/` rests on, so the two new files were fetched and parsed in isolation and compared
against the committed register instead.

| | |
|---|---|
| Unique decision-firm rows across the two new snapshots | 3,605 |
| Already in the committed register | **3,520 (97.6%)** |
| Genuinely new | **85** |
| Their decision dates | 2026-09-29 to 2026-10-09 |
| **Dated on or before 2026-09-21, the F1 label end** | **0** |
| Distinct new firms | 74 |

**Every figure in `docs/cartel/` stands.** All 85 new decisions fall after the test label window
closes, so no origin, positive count, base rate or metric is affected. The coverage claim can now
be stated as **267 of 267** snapshots.

The 97.6% overlap is itself a check: a weekly snapshot re-lists a rolling three-year window, so
near-total overlap with the union is what a correct parse should produce.

### Court outcomes did move, on rows already in the register

| | |
|---|---|
| Rows present in both the register and the new snapshots | 3,520 |
| Gained a court outcome they did not previously have | **49** |
| Court-outcome text changed | **29** |

So 78 court records updated in two weeks. Court outcomes are the register's mutable field, and
anything built on them is a moving target rather than a fixed label. That is worth one line in
the threats table.

## 16. Correction to §6: the court-outcome classification is not reliable, mine included

`reproduced` 2026-10-13. This revises the "**34 annulled** sanctions sit in the labels as
positives" claim made in §6 and repeated in `C1` §10 and the findings summary.

Two independent classifiers run over the same 424 rows that carry court text:

* mine, `data/amcu/classify_court.py`, a rule set over Ukrainian outcome phrases;
* Matt's, `labels.py:ANNUL_PAT`, the regex `скасува|визнано недійсн|недійсним`.

| | Rows |
|---|---|
| Rows with any court-outcome text | 424 |
| Annulled, my classifier | 34 |
| Annulled, Matt's regex | 18 |
| **Both agree** | **11** |
| Only mine | 23 |
| Only the regex | 7 |
| Jaccard agreement | **0.27** |

**They agree on barely a quarter of the annulments they jointly identify, and reading the text
shows both are wrong in opposite directions.** The verb `скасовано` attaches to *a court's
judgment*, not to AMCU's decision, so the keyword cannot tell you who won:

* `Скасовано рішення місцевого господарського суду ... і прийнято нове рішення: Про відмову у
  задоволенні позову` is "the local court's judgment is annulled and a new one adopted: the claim
  is refused". The firm's challenge **fails**, so AMCU's decision stands. My classifier calls
  this annulled. **Wrong.**
* `Про скасування рішення господарського суду міста Києва, яким [firm] відмовлено у задоволенні
  позовних вимог` is "annulling the Kyiv court's judgment by which the firm's claims were
  refused". The firm's challenge **succeeds** on appeal. The regex catches it; my classifier calls
  it upheld. **Also wrong.**

Deciding the outcome requires reading the final disposition, which turns on phrases like
`відмова у задоволенні позову` (claim refused, AMCU wins) rather than on the presence of
`скасовано`. Neither classifier does this.

### What follows

1. **Withdraw the "34 annulled" figure.** The defensible statement is that **somewhere between 11
   and 41 of the 424 court records are annulments**, and the exact count needs a Ukrainian reader.
2. **Matt's `y_excl_annulled` robustness variant rests on the 18-row regex**, which this shows is
   not a reliable annulment detector either. The variant should be reported as indicative, not as
   a robustness check, until the labels are verified.
3. **This is a well-scoped job for Anna, and much smaller than the annotation backlog.** 424 rows
   of court text, each needing one of four labels: AMCU's decision upheld, annulled, remanded, or
   the case closed without a merits ruling. Her window opened on 11 October. It is a far cheaper
   ask than the 75-row I.b specification sheet, which needs judgement about procurement language;
   this needs only legal-outcome reading.
4. The 78 court records that changed in two weeks (§15) mean this has to be re-run, not done once.

## 17. A latent date-parsing bug, found and fixed in `parse_amcu.py`

`reproduced` 2026-10-13. The committed register is **not** affected; this was found while building
§15 and is recorded because it is the kind of defect that produces a confident wrong answer.

`pd.to_datetime(series, errors="coerce", dayfirst=True)` without `format=` makes pandas infer one
format from the first element and apply it **strictly** to the rest. On a column of Excel-derived
ISO strings, `dayfirst=True` makes it infer `%Y-%d-%m`, after which every date whose day exceeds
12 becomes `NaT`. Measured on the two new snapshots: **5,601 of 7,409 rows (75.6%) silently
dropped**, and the survivors are the unrepresentative day-under-13 remnant. The first version of
§15 reported "745 new in-window rows" on that basis, which was false.

Verified behaviour, same four inputs:

| Call | `2026-06-30` | `05.08.2021` |
|---|---|---|
| `dayfirst=True` | ok | **NaT** |
| `dayfirst=True, format="mixed"` | ok | 2021-08-05, correct |
| `format="mixed"` alone | ok | 2021-05-08, **month/day swapped** |

`dayfirst=True, format="mixed"` is the only correct call. `labels.py` already uses it; my
`parse_amcu.py` used `dayfirst=True` alone and has been fixed.

**Why the committed register escaped:** its concat spans 228 heterogeneous snapshots whose first
element defeated format inference, so pandas fell back to per-element parsing. That is luck, not
design. Confirmed empirically rather than assumed: the register's dates run **72.7% day > 12**
across all twelve months, where the strict misparse would have left only days 1 to 12 and 1,869
rows instead of 6,853.

This also rules out a hypothesis §12a left open. It is *not* the explanation for Matt's
`decision_date_min: 2018-01-08`, because `format="mixed"` parses ISO strings correctly regardless
of `dayfirst`, and his parser already passes it. That discrepancy remains unexplained.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
