# PROJECT_STATE

Live state for the Prozorro procurement-corruption project. Written for a cold resume: a session
that has read only `CLAUDE.md` and this file should know exactly where things stand and what to
run next. Update at every gate and before stopping for any reason.

**Last updated:** 2026-11-19 (see the dated sections at the end)
**Updated by:** session 9 (professor's shadow-bidding questions; DASU violation relabelling)

---

## 1. What this project is now

Mark is **primary author of one paper**: *Catching Cartels Before the Regulator Does*
(`papers/cartel-screening` in Matt's repo). That was agreed in the 30 September meeting, whoever
takes a paper becomes its primary author. Everything below is work on that paper.

The paper screens firms prospectively for bid rigging: features from a three-year window ending
at an origin date, labels from AMCU sanctions issued after it. Six models, two folds, the
headline being `M6_ensemble` at PR-AUC 0.1012 / lift 3.5x on fold F1.

The job is **correctness and external validation**, not new models. Everything here is either a
referee issue from the paper's own review file or a defect found by checking the pipeline against
independent data.

## 2. Current position

| Field | Value |
|---|---|
| Warehouse access | **live**. `PREFLIGHT OK`, account XDC20991, user `PROZORRO_DEV_USER`, role `PROZORRO_READ_DEV_ROLE`, warehouse `COMPUTE_WH` (**X-Small**) |
| Auth method | RSA key-pair, `~/.snowflake/keys/mark_snowflake_rsa.p8`, profile `prozorro` in `~/.snowflake/connections.toml`. Password auth is blocked by MFA (`394509 08001`) |
| Writes | none. Every query this session was `SELECT`, tagged, timeout-bounded |
| Repo | `prozorro-research-master-main (1)/prozorro-research-master-main/`. Matt's current tree, read-only reference |
| Branch for deliverables | `mark/audit` in `Prozorro-Research-Project/` (2 commits: `4623289`, `346e860`) |
| Contributions complete | **C1** register rebuild, **C2** ownership validation, **C3** enforcement selection, **C4** results-table audit |
| Single deliverable to hand over | `docs/cartel/FINDINGS_SUMMARY.md` |
| Committed | `Prozorro-Research-Project` branch `mark/audit`, commit `c645211`, directory `cartel-screening-audit/`, local only, not pushed |
| In flight | pruned exact-screen query adjudicating the 287 (see §5) |

### Environment gotchas, all `reproduced`

- **Two Pythons, on purpose.** `.venv\Scripts\python.exe` has `snowflake-connector-python` but
  **no pyarrow**. Windows Application Control blocks fresh pandas DLLs inside `.venv`. Use the
  venv for Snowflake, global `py -3.12` for anything touching parquet or pandas.
- Installing the connector globally breaks MLflow's `cryptography<47` pin. Do not.
- `PYTHONIOENCODING=utf-8` is required for anything that prints Ukrainian.
- **48.3% of `BRONZE_RAW_TENDERS` rows store `DATA` as a VARCHAR JSON string, not a VARIANT
  object.** A path expression on a VARCHAR returns NULL silently, so `data:bids` finds **zero**
  bids in 13.9M rows and any query using the direct path sees **56.8% of bid-bearing tenders**.
  Always open with
  `IFF(TYPEOF(data)='VARCHAR', TRY_PARSE_JSON(data::STRING), data)`. Matt's `00_base.sql` already
  does. My own §11 query did not, which is why that section is retracted. Full evidence:
  `docs/cartel/C1_register_rebuild.md` §13.
- The warehouse is **X-Small**, and the guard above forces a parse of 13.9M JSON strings on every
  scan. One month's slice (471,458 rows) takes 23.8 s for a bare aggregate, so the full table is
  ~25 min before any flatten. A faithful two-flatten replication of the screening rule ran 80 min
  without finishing; a pruned single-flatten version hit a 30-min statement timeout. Budget an
  hour per bronze query, or ask for a bigger warehouse.
- `_SOURCE_FILE` is month-partitioned (`data_parquet/YYYY-MM[-chunkN].parquet`, 5,835 files) and
  cheap to filter on, **but the month is not the tender's creation month**, the 2021-03 slice
  holds tenders created as far back as 2015-11, so it cannot prune by tender date.

## 3. Completed contributions

Each is a document in `docs/cartel/` plus scripts in `data/`.

### C1, rebuilding the AMCU ground truth · `docs/cartel/C1_register_rebuild.md`

Answers **R19**. 267 of 267 snapshots against the paper's 144 of 264; the fix was 1.6 s spacing,
exponential back-off and a resume manifest, not parallelism. 6,929 decision-firm rows (+609),
4,859 firms (+68), 3,433 decision events (+376). Court outcomes recovered for 424 rows: 358
upheld, an unsettled number of annulments, and 94% with no court record at all so the annulment
robustness variant can only run on 6% of the data. **The "34 annulled" figure is withdrawn**: my
classifier and the pipeline's regex agree on only 11 of the 41 rows they jointly flag (Jaccard
0.27) and both misread `скасовано`, which attaches to a court's judgment rather than to AMCU's
decision. True range 11 to 41; needs a Ukrainian reader. `C1` §16.

**Honest negative, and the main one:** recomputing the F1 metrics against the rebuilt labels moves
positives 1,745 → **1,764**, +19 not +609. The coverage gap was real and benign for this fold.
R19 is closed and closing it changed nothing.

**Retraction inside C1 (§3).** An earlier version claimed the pipeline deduplicates on
`(decision_number, code)`, destroying 743 rows and fusing cartels. It does not, `labels.py:189`
already keys on `(amcu_body, decision_number, decision_date, edrpou)`. Withdrawn. The residual
real defect is that the key uses the **raw** office string, splitting 16 of 3,433 groups and
losing 30 of 4,164 within-cartel pairs: 0.47% and 0.72%. Real, one-line fix, negligible.

**§12, label-parse audit.** Three alarms in the pipeline's own metrics, all benign on inspection:
`rows_dropped_future_dated: 3198` is ~1.1% of pre-dedup rows, not 33.6% (453,950 pre-dedup pairs
measured here, 42 of them future-dated); `snapshot_date` parses correctly for 266 of 266
resources; and the two data.gov.ua dataset ids are the same dataset. One substantive finding did
come out of it: **AMCU issued 199 decisions in 2022 against 662 in 2021**, enforcement collapsed
during the invasion, which belongs in the threats table.

### C2, external ownership validation · `docs/cartel/C2_ownership_validation.md`

Answers **R7** and **R8**. Joins 6.26M founder / beneficial-owner / director records from the
Ministry of Justice EDR to the scored firms and measures shared-owner pair density by score
decile. The models have never seen ownership data.

**The corrected headline (Result 3): top-decile firms are ~5.5x more owner-interlinked than
deciles 2–5, and 5.68x among firms AMCU has never sanctioned (n = 36,111).**

Result 3 is a correction of my own method. The first version capped a party at 50 firms *within
the scored subset*, which let common Ukrainian person-names through: decile-1 pairs came from
names attached to a median of **376 firms nationally**, top-decile pairs from names attached to
**57**. Capping on national frequency instead (a) removes the unexplained decile-1 bump, 1.91x →
**1.15x**, and (b) roughly doubles the finding, 3.06x → **5.49x**. The noise had been diluting the
signal. One earlier claim does not survive: at the corrected cap all six models cluster at
6.0–6.6x, so identity features are **not necessary** for the result but they do not hurt either.

Caveats unchanged: 61.8% join coverage, sole traders unjoinable, 29.1% of AMCU positives are sole
traders, and shared ownership is not collusion.

### C3, enforcement selection · `docs/cartel/C3_enforcement_selection.md`

Answers the testable half of **R7**. A true leave-one-office-out retrain needs
`firm_features_*.parquet`, which is **not in the repository**, `unavailable`. What is testable:
per-office detection against each office's training-label volume.

Spearman(training positives, test lift) is **negative in five of six models**, median **−0.321**.
R7 predicts a positive correlation. Also: only **8 of 45 offices** clear 10 positives, those 8
carry 99.7% of the label set, and the spread across them is narrow (2.77x–4.91x in `M1_lr`). The
two **central-level** bodies are the best detected at 3.5–4.9x, not the regional ones.

### C4, audit of the paper's own results tables · `docs/cartel/C4_results_table_audit.md`

Offline, from the committed CSVs. Six findings:

1. **The arithmetic is clean.** 756 identities across `T3` (base rate, lift@k, recall@k, CI
   bracketing), zero failures. The failure mode that broke *Displaced, Not Diminished* does not
   recur. Say this to reviewers.
2. **`M7_cs` is `M3_graphfeat` under another name.** Correct & Smooth tuned to `scale = 0` on the
   last train origin and `train.py:141` falls through to the raw M3 prediction, in both folds. So
   the tables show 21 models where 20 are distinct, and four rows of `T4` compare a model with
   itself (delta 0, CI [0,0], p = 1.0). The grid has no `scale` below 0.5.
3. **`T8`'s recall columns are relative to half the known pairs**, 1,050 of 2,072 at F1 (50.7%),
   so `recall@5% = 0.417` is 21.1% of known cartel pairs. And firm scores rank *pairs* at ROC-AUC
   0.573, barely above chance: the firm ranking does not say which firms colluded with which.
4. **R8 settled.** `violations / monitored` falls monotonically 63.7% → 54.7%, **ρ = −1.000,
   p < 0.0001**, negative in **8 of 8** fold-model pairs, while tenders per firm rises 24.8x with
   ρ = +1.000. The published DASU gradient is monitoring selection. Replace it with C2.
5. **The classic bid-rigging screens do not work here.** `share_low_cv_lots` 1.04x / 1.00x,
   `share_within_10min` **below chance in both folds** (ROC 0.485 / 0.500). The signal is activity
   and identity. Sealed-bid screens do not port to an open reverse auction, promote this to the
   main text.
6. **`T9` is stable but rank-deficient.** Cross-fold coefficient correlation **+0.895**, zero
   significant sign flips, good. But ~26% of features sit in groups with byte-identical
   coefficients, all `missing:` flags that are always absent together, and collinear near-duplicates
   take opposite signs (`n_shared_file` +0.311 vs `n_identity_links` −0.437). Collapse the
   missingness groups; do not read individual odds ratios as effects.
   **Partial R9 answer inside it:** `log_mean_lot_value` (1.663 / 1.682) and
   `share_lots_winner_not_cheapest` (1.188 / 1.256) are significant in *both* folds.

### C5 - the professor's shadow-bidding questions · `docs/cartel/C5_professor_questions.md`

Nine questions from the meeting transcript. Four closed as negatives, which is the useful part.
**98.82% of legal-entity bidders are in the state register**, so there is no population of
fictitious phantom bidders. Absent from the register means **sole trader**, not fictitious, and
**29.5% of sanctioned firms are sole traders** for whom every registry test is structurally
unavailable. **Registration timing is not a red flag at any threshold he named**: zero sanctioned
firms registered within a week of their first bid, the one-month effect runs backwards, and on
the uncensored subset the gap is 133 days against 145, p = 0.78. The naive version of that
analysis gives p = 1.8e-10 and is a left-censoring artefact. Persistent losers (10+ bids, zero
wins) are 3.35% sanctioned against a 2.98% base.

### C6 - recovering the violation codes DASU stopped recording · `docs/cartel/C6_violation_relabelling.md`

The professor's **primary directive**. AMCU never recorded a violation type (its register is one
offence); DASU did, as a 21-code multi-label array, until October 2024. Measured here: the share
of findings carrying a specific code goes 81.1% in 2024Q3 to 3.4% in Q4 to zero. The narrative
grew from ~6,100 to ~9,000 characters. **10,736 post-break conclusions found a violation and
carry no code.**

Six-stage pipeline in `data/dasu/`. Redaction first and mandatory (names in 11.5-13.9% of
documents; 28,096 spans removed overall). Codebook derived by log-odds, not asserted.
**Temporal-holdout accuracy micro F1 0.836, macro 0.648, at least one correct code on 92.5%.**
Applied to all 10,736: **87.1% receive a code.**

**New finding:** the mix changed, not just the recording. After adjusted classify-and-count
correction, four codes move 5+ points - `corruptionBiddingDocuments` 42.4% to 21.4%,
`corruptionCancelled` 13.9% to 2.0%, `documentsForm` 14.4% to 4.4%, `corruptionPublicDisclosure`
20.1% to **32.6%**. Rank correlation +0.636. Inductive NMF finds two topics with no official code
covering 40% of them, both post-2018 law: **EU Ukraine Facility (546 docs)** and Resolution 668
construction financing (601).

**Blocked:** the LLM stage is written but `OPENAI_API_KEY` returns `429 insufficient_quota`.
**Blocked:** Anna's typology is cited throughout but defined nowhere; 14 of 25 mechanism codes
are referenced and none is defined. One file from her unblocks the whole programme's labelling.

### Earlier audit findings, still standing

Confirmed independently by Matt's own audit in `docs/SUPERVISOR_QUESTION_MATRIX.md`: pooled
train/test overlap (AUC 0.870 in-sample against **0.783 clean**), the I.b case-folding bug
compounded by UTF-8-decoding of binary `.doc` files (only 39 of the top 100 survive), and II.d
infeasible as specified. Those are documented in `docs/audit/`.

## 4. The one warehouse result so far

`BRONZE_RAW_TENDERS` holds **28,779,842 rows**, the first count reproduced against the reported
~28.78M. Of those, **14,889,284 are VARIANT objects and 13,890,558 are VARCHAR JSON strings**, and
**3,588,586 tenders carry at least one bid** (2,039,217 + 1,549,369 across the two storage forms).

Of 3,079 firms sanctioned after the 2022-12-31 origin, only 1,764 (57%) are in the 60,466-firm
screened population. **The decomposition of the other 1,315 in C1 §11 is retracted**, it used the
direct VARIANT path and so saw 56.8% of the bid records. Its "287 bid 3+ times before the origin
and are still absent" is a **lower bound**. The corrected query is running; §5 item 1.

Also established: **`PROZORRO.SILVER` contains zero tables** visible to this role, though the
architecture notes describe `SILVER_{TENDERS,AWARDS,BIDS,…}` as a core layer. Open since session 1,
now answered as far as this role can see.

## 5. Open, in priority order

1. ~~**Adjudicate the 287.**~~ **Done, 2026-10-07.** `data/amcu/exact_screen_cheap.py`, 34.7 min.
   **Zero** of the 1,315 absent sanctioned firms pass the pipeline's exact screen: 1,059 have no
   in-scope lot-bid in the three-year window and 256 have one or two, below the 3-bid threshold.
   The screened population replicates at **60,998 against the manifest's 60,993**, a difference of
   five firms. The "287" was an artefact of my §11 query. Nothing in the paper changes; the
   limitations text gains a decomposition. Written up as `C1` §14.
2. ~~**R9, the economic outcome.**~~ **Done, 2026-10-13.** `firm_econ_cheap.py` (2,340 s, 97.5 GB,
   58,677 firms) then `r9_analysis.py`. **No economically meaningful price gradient**: Spearman
   +0.333, p = 0.35 across deciles, and inside the top decile sanctioned firms win at 0.9709
   against 0.9741 for never-sanctioned, Mann-Whitney p = 0.49. The same query found buyer HHI,
   distinct buyers and single-bidder share all **perfectly rank-correlated** with the score, which
   settles the decile-1 anomaly from a second direction. `C4` §9. The faithful
   `firm_econ_query.py` is still unrun and would need a bigger warehouse; it adds CPV and
   multi-lot coverage.
3. **Close R7 properly.** Ask Matt for `firm_features_2018-12-31.parquet` … `2023-12-31`, or just
   the F1 pair. The leave-one-office-out retrain is then a few hours using the 8 offices in C3 as
   folds. This is the single highest-value thing Matt can hand over.
4. **Re-run the rebuilt-label recompute for fold F2.** C1 §10 checks F1 only, and F2 draws on the
   snapshot range where throttling bit hardest.
5. **Annotation.** The 75-row I.b sheet still needs Anna. She was unavailable until after
   10 October 2026.
6. **A 266th AMCU snapshot** was published 2026-10-05. The rebuild is complete as of 2026-09-28
   and one snapshot behind.

## 6. Security, unresolved, and it should not stay that way

- The Snowflake password was posted in Discord and pasted into chat more than once. **Rotate it.**
  Key-pair auth is in use now, so rotating costs nothing.
- Mark's personal password was exposed in a terminal paste in an earlier session. **Change it.**
- No credential is committed anywhere in this tree; `.gitignore` excludes the venv and key paths.

## 7. Evidence ledger, what changed this session

| Claim | Status |
|---|---|
| `BRONZE_RAW_TENDERS` = 28,779,842 rows | `reproduced` |
| `PROZORRO.SILVER` has zero tables visible to this role | `reproduced` |
| Register 267/267 snapshots, 6,929 rows, 4,859 firms, 3,433 events | `reproduced` |
| Rebuilt labels move F1 positives 1,745 → 1,764 | `reproduced` |
| Pipeline dedup key is `(amcu_body, decision_number, decision_date, edrpou)` | `inspected` |
| Raw-office keying splits 16 of 3,433 groups, costs 30 of 4,164 pairs | `reproduced` |
| `rows_dropped_future_dated` is ~1.1% of pre-dedup rows, not 33.6% | `reproduced` |
| `snapshot_date` regex matches 266 of 266 resources | `reproduced` |
| The two data.gov.ua dataset ids are one dataset | `reproduced` |
| AMCU issued 199 decisions in 2022 against 662 in 2021 | `reproduced` |
| Ownership enrichment, corrected cap: 5.49x all / 5.68x never-sanctioned | `reproduced` |
| Decile-1 anomaly is person-name collision | `reproduced` |
| Per-office lift is uncorrelated with training volume (median ρ = −0.321, 8 offices) | `reproduced` |
| Leave-one-office-out **retrain** | `unavailable`, needs `firm_features_*.parquet` |
| 48.3% of bronze rows store `DATA` as VARCHAR; direct path sees 56.8% of bid-bearing tenders | `reproduced` |
| 3,588,586 tenders carry at least one bid | `reproduced` |
| C1 §11's decomposition of the 1,315 absent firms | **`contradicted` by the line above, retracted** |
| Screened population replicated: 60,998 against the manifest's 60,993 (0.008%) | `reproduced` |
| **Zero** of the 1,315 absent sanctioned firms pass the pipeline's exact screen | `reproduced` |
| The "287 unexplained firms" was an artefact of my own query, not a pipeline defect | `contradicted`, withdrawn |
| T3 arithmetic: 756 identities, zero failures | `reproduced` |
| `M7_cs` is `M3_graphfeat`; four T4 rows compare a model with itself | `reproduced` + `inspected` |
| T8 recall is relative to 50.7% of known pairs; firm scores rank pairs at ROC 0.573 | `reproduced` |
| DASU `violations/monitored` falls, ρ = −1.000, 8 of 8 models | `reproduced` |
| `share_within_10min` is below chance in both folds (ROC 0.485 / 0.500) | `reproduced` |
| T9 coefficients stable across folds (r = +0.895, zero significant sign flips) | `reproduced` |
| T9 design matrix rank-deficient in the `missing:` flags (~26% of features) | `reproduced` |
| R9 partial: `log_mean_lot_value` and `share_lots_winner_not_cheapest` significant in both folds | `reproduced` |
| Register at 267/267; the 2 new snapshots add 0 rows inside the F1 label window | `reproduced` |
| 78 court records changed in two weeks (49 gained an outcome, 29 revised) | `reproduced` |
| "34 annulled" | **`contradicted`, withdrawn**; true range 11 to 41, needs a Ukrainian reader |
| `dayfirst=True` without `format="mixed"` NaTs every day > 12; register verified unaffected | `reproduced` |
| R9 direct: no price gradient (Spearman +0.333, p = 0.35; top-decile sanctioned vs not p = 0.49) | `reproduced` |
| Buyer HHI, distinct buyers and single-bidder share are perfectly rank-correlated with the score | `reproduced` |

## 8. Next command

```
cd C:\Users\markc\Downloads\ukraine
.\.venv\Scripts\python.exe data\amcu\exact_screen_cheap.py
```

Then prune `data\amcu\firm_econ_query.py` the same way, drop the `d:lots` flatten, take
`currency` and `event_date` from the tender level, narrow `dateCreated` to
[2019-01-01, 2023-07-01), and run it for R9.

## 2026-10-14 update: Q7 closed, LLM stage still blocked

**Done since last update.** The co-bidding rings query finished (qid
`01c7baf7-0103-7f3f-001b-805b01aeedfa`, 1,859.3s, 150,994 pairs at 3+ shared lots out of
775,076 pairs sharing any lot). `scripts/amcu/cobid_ownership_test.py` joined them to the
owner register: recurring co-bidders share an owner 24.3x more often than a random
re-pairing of the same firms (0.546% vs 0.022%, Fisher p = 1.5e-91), and the result
survives the C2 national name-frequency cap. Written up as C5 Q7 with four caveats. That
closes the last outstanding item in the professor's question set.

**Blocked, needs Mark.** The LLM classification stage wants `GEMINI_API_KEY` from
https://aistudio.google.com/apikey. Next command once it is set:

    py -3.12 data/dasu/03_classify.py validate --n 400

That scores Gemini against the same held-out codes the TF-IDF baseline reached 0.836
temporal micro F1 on, for free, before spending anything on the full 10,736.

**Blocked, needs Anna or Matt.** Anna's typology is cited as 25 mechanisms in 6 categories
and is defined nowhere in the repo; 14 of the 25 codes are referenced, none defined. The
424-row court annotation sheet is ready for Anna, 30 rows needing arbitration.

**Still owed by Matt.** `firm_features_*.parquet` (closes the R7 retrain), the F2 score
files, and either a bigger warehouse or a dev-namespace view.

**Open follow-up from Q7.** The 188 pairs that share an owner under the strictest name cap
are a small enough set to read by hand against the AMCU register.

## 2026-10-15 update: the LLM stage runs without an API key

**The blocker is gone.** Google AI Studio refuses to issue a Gemini key to an .edu
Workspace account, and the OpenAI key returns 429 insufficient_quota, so
`data/dasu/08_llm_offline.py` turns the LLM call into a file exchange instead. `export`
writes a self-contained prompt plus a manifest holding the gold labels and the baseline's
predictions; a model reads the prompt and writes an answers file; `ingest` validates and
scores it. Nothing is sent anywhere and nothing is billed. The same two files work
unchanged against a hosted API if one becomes available.

**Done.** The 14 inductive topics are named, defined and tied to their statutes in
`topic_catalog.csv`, written up as C6 section 15. Coverage is reported two ways: 10.7% of
the corpus under the reproducible stage-5 test, 43.0% under the judgement test. A graded
`favouritism_proximity` field replaces the near-vacuous yes/no, giving direct 47.3%,
indirect 44.9%, formal 7.9%.

**Three bugs fixed before the stage was used**, all documented in C6 section 15: the
excerpt window was quoting the boilerplate recital instead of the violation passage; a
missing stop-word list silently renumbered the NMF topics so topic 12 was shown topic
13's text (now verified against stage 5, all 14 sizes match exactly); and the validation
prompt offered `other`, a code the manifest forbids, which would have scored as a model
miss caused by the prompt.

**The validation half is done and the answer is no.** On 60 blind holdout documents the
LLM reaches 0.857 micro F1 against the TF-IDF baseline's 0.878 on the same documents. A
gap of 0.021 at n=60 is noise, so there is no case for paying for 10,736 API calls. The
LLM is more precise (0.904 vs 0.867) and more conservative (1.22 labels per document
against gold's 1.35); the baseline is more complete (recall 0.889 vs 0.815). The LLM is
never wrong where the baseline is right, and right three times where the baseline is
wrong. Written up as C6 section 15.5.

The first 60-document sample was **discarded for contamination**: a sanity check printed
its gold label distribution before labelling. Seed 7714 replaced it, and the prompt no
longer quotes the sample's own mean label count, which was a second, smaller leak.

**Do not re-run the validation on seed 7714.** The LLM's one systematic error is missing
`corruptionCancelled`, four times, because those findings describe an authority that did
cancel and DASU codes them anyway. Fixing the prompt and re-scoring the same sample would
be tuning on the test set. Use a new seed if that is worth testing.

**Still blocked on others.** Anna's typology, defined nowhere in the repo. The 424-row
court annotation sheet. Matt owes `firm_features_*.parquet`, the F2 score files, and
either a bigger warehouse or a dev-namespace view.

## 2026-10-15 later: enforcement labels, two interactive views, cover-bidding query running

**The professor's labelling request is done.** `enforcement_status.csv` labels all 4,859
sanctioned firms: outcome (93.1% not appealed, 5.8% upheld, 0.7% annulled, 0.5% unclear),
repeat status (878 firms with 2+ decisions, max 11), dissolution, an Article 17 exclusion
window end date, and whether they kept co-bidding after their own decision (76 of 1,758
observable firms, a badly censored floor).

**Reincorporation is a negative result.** 556 sanctioned firms have owners who registered
802 new companies after the decision, which looks damning until controlled. Within the
same person, before against after, owners register FEWER companies afterwards: 0.88x over
two years (p = 0.044), 0.72x over three, 0.59x over five. The longer windows straddle
February 2022 so the two-year figure is the honest one. Do not present the 556 as evasion.

**Two interactive views, deliberately split.** `ownership_network.html` is companies
against owners, 1,618 by 740 with 2,376 links, size tiers, decision counts, shortlist and
CSV export. `cobidding_pairs.html` is one row per pair with the win split as a bar.
Putting co-bidding lines inside the bipartite plot was a mistake, they land behind the
labels; the two questions now have separate layouts.

**Reading the pair view surfaced a size-mismatch pattern** invisible in the aggregate: 49
of 188 pairs span two or more size tiers, several with the smaller firm at a 0% win rate
over a dozen or more encounters with the partner it shares an owner with.

**Running: `cover_bidding.py`.** The decisive proxy-competition test. Returns, per pair
sharing 3+ lots, the win split over THOSE lots, how many had exactly two bidders, and the
median ratio between the two firms' bid amounts. Launched 2026-10-15; the comparable rings
query took 1,860s. When it lands:

    py -3.12 data/amcu/build_pairs_data.py     # merges per-lot outcomes into the pair view

Then rebuild `cobidding_pairs.html` from `pairs_template.html` and compare the one-sided
rate among the 188 shared-owner pairs against all 150,994 recurring pairs. Until then the
win bars are firm-level overall rates, which answer a weaker question, and the view says
so on its face.

## 2026-10-29: criminal-conviction join done (C15)

`docs/cartel/C15_criminal_convictions_join.md`. 43,477 criminal verdicts downloaded and
parsed (bronze texts in data/bronze/court/texts/). 1,765 concern procurement, and 1,157
of those are convictions. They name 2,004 firms, 536 on the supplier side. Counted by
firm: 4 of the 367 firms in the 188 strict pairs (1.09%), against 0.95% of all pair
firms. **No concentration.** For AMCU-both pairs it is 1.68%, a weak overlap. Persons
stay redacted. Speaking script rewritten in plain English (deliverables/Presentation_Script.*).

Next: py -3.12 analysis/pipeline/gold/criminal_firm_flags.py  (rerun; reads silver)

## 2026-10-29 later: Roman's pivot, patterns and five recommendations

Roman (29 Oct meeting, transcript in Downloads/Developing Anti-Corruption Recommendations_otter_ai)
asked us to stop trying to prove individual corruption and instead extract positive and
negative patterns, then turn them into 1 to 3 working mechanisms for AMCU, law enforcement
or NGOs. Done in both results documents (build_results_docx.py sections 15-16,
build_brief_docx.py): five negative and three positive patterns, five recommendations
(related-bidder alert; Article 17 AMCU lookup; proactive quiet-market screen for AMCU;
DASU assistive coder plus dictionary update; connect registers). Results doc now covers
C1-C15. Corrected an error: "either firm sanctioned" is 1.2x (20.21% vs 16.63%), not
1.5x; fixed in the script and deck. Brief was open in Word, so it was built to
deliverables/Mark_Crisci_Results_Brief_2026-10-29.docx.

Next: close Word, then py -3.12 analysis/reports/build_brief_docx.py

## 2026-11-03: one-page summary for Roman, and a bullet bug in every built document

`deliverables/Roman_One_Page_Summary.docx`, built by
`analysis/reports/build_roman_one_pager_docx.py` (in run.py BUILD_ALL and the
analysis README). Plain English for a non-data reader: what we did, eight findings, the
five recommendations, limits, two legal questions. Checked in Word: one page at 10.5pt.

Bug found while checking it: `lib/plain_docx.py` forced Times New Roman onto
numbering.xml, so every bullet in the python-docx documents rendered as an empty box.
That included the results document and brief sent on 29 October. Fixed, and the five
affected documents were rebuilt (results, brief, professor questions v4, cartel audit,
one-pager). The pandoc-rendered documents were never affected. The temporary copy
Mark_Crisci_Results_Brief_2026-10-29.docx was removed; the original is now current.

Next: send Roman_One_Page_Summary.docx; re-send the results document and brief if the
29 October copies went out.

## 2026-11-05: the 5 November meeting, done (C16)

`docs/cartel/C16_buyers_favouritism_subcontracting.md`. New DEV table
MC_LOT_BIDS_V20261105 (5,467,933 bids, 2,430,896 tenders, 31,832 buyers, 2020 to Apr 2026,
query 01c8379d, 2,817s) and view MC_V_LOT_BIDS_UNMASKED (drops martial-law masked tenders:
43,497 pre-invasion, 451 since; zeros matching zeros had inflated subcontract links 789 -> 62).
Results: pairs bid together on 1,697 lots 2020-22 and 30 since; Zhytomyr region 4.3x its share;
371 favoured buyer-supplier relationships line up with DASU (wrong-winner finding 54.6% vs
37.6%, 1.45x, p=2e-7) and not with AMCU (0.9x); price decides most awards (AUC 0.795) but the
cheapest newcomer loses 31%; 1.4% of winning bids declare a subcontractor, 62 lots name a
rival, 0 among the pairs; 221 sanctioned firms won 1,700 lots inside their exclusion window.
Recommendations now seven (6: DASU favouritism indicator; 7: subcontract transparency and a
confidential report route via NAZK portal / AMCU leniency). Results doc (section 17), brief and
one-pager rebuilt; one-pager checked at one page (10pt). Notes file "Ukraine Notes 110526.docx"
was not on disk; worked from the transcript.

Next: send Roman the one-pager; then test why pairs stopped co-bidding after 2022 (find pairs
afresh in 2023-26 data).

## 2026-11-06: document currency pass + professor's spread distribution

- **New result** `reproduced`: `analysis/studies/7_buyers_officers_contacts/buyer_spread.py` (queries `01c838da-0203-dfad`
  7.2s, `01c838da-0203-dfe6` 3.1s) -> `data/gold/buyer_spread.{csv,txt}`; written up as C16 section F.
  Median top-supplier share 11.5% (10,096 buyers, 20+ contested lots); 81 at 50%+; tracks market size
  (rho -0.67); 279/290 favoured buyers not concentrated; DASU corruptionAwarded higher on top-supplier
  tenders, MH OR 1.32, p = 3e-9.
- **Rebuilt**: Results_To_Date (section 17 spread subsection), Professor_Questions v4 (Q10, Q11), index.html
  (one-pager, deck, script, C15, C16 added; "Eleven sections" fixed), Rmd files. C5 and FINDINGS_SUMMARY
  appended. README: 102 scripts, seventeen sections, C15/C16, buyer_spread. run.py: pipeline/warehouse
  now catalogued.
- **Blocked**: brief and one-pager sources edited but NOT rebuilt (open in Word). One-pager verified 1 page
  from a scratch build.
- **Not updated (open)**: deck + speaking script (27 Oct content; Mark's 1 Nov PowerPoint copy in
  prozorro-research-master still says EITHER 13.35% / 1.5x, correct is 16.63% / 1.2x); methods_tree
  (no 29 Oct / 5 Nov steps); ML_NLP_Methods (winner classifier not added); Cartel_Screening_Audit docx
  (hardcoded; FINDINGS_SUMMARY addendum not in it); build_deck.py lives only in a temp scratchpad;
  questions-and-answers HTML not re-knit (needs R). Nothing pushed.
- **Next command**: close Word, then `py -3.12 analysis/run.py build_brief_docx` and
  `py -3.12 analysis/run.py build_roman_one_pager_docx`.

## 2026-11-06 (later): sole traders, shared contacts, subcontract chains (C17)

- New DEV objects: `MC_BID_CONTACTS_V20261106` (query 01c83c12, 1,470s, 5,273,299 rows), `MC_FOP_REGISTER_V20261106`
  (56,307 sole traders; 29,254 matched to one register record). Scripts: build_bid_contacts, parse_fop_register,
  sole_traders (all in run.py). Write-up: docs/cartel/C17_sole_traders_contacts.md.
- Headline `reproduced`: bidders on one lot sharing phone/email (agents' contacts >5 bidders excluded), firm pairs on 3+
  lots: both AMCU-sanctioned 20.4% vs 1.1% (company pairs, p = 3e-28); 13.3% vs 0.6% company-sole trader; 9.5% vs 0.8%
  sole trader pairs. Only 11 of the 188 ownership pairs overlap.
- Subcontracting: 4 lots name a sole-trader rival; 492 declared chains, 11 reciprocal pairs. Post-award still unavailable.
- Lead to verify: 650 lots won after register termination (62 sole traders; median gap 1,545 days, likely name mismatch).
- Rebuilt: Results_To_Date (recs 1 and 7, section 17 subsection), index (C17). Brief and one-pager sources updated, NOT
  rebuilt (open in Word); scratch builds: one-pager 1 page.
- CLAUDE.md rule 8 (no personal data beyond EDRPOU) was waived by Mark in chat for this work; consider updating it.
- Next: close Word, then build_brief_docx and build_roman_one_pager_docx; then hand-check 20 contact-linked pairs.

## 2026-11-07: officers, named convictions, live refresh (C18)

- Rule 8 changed by Mark: personal data allowed, name officers. Rule 7: recommend infra.
- `reproduced`: officer favouritism 161 pairs/137 officers, 70 new vs buyer level; DASU 54.5% vs 41.7% p=0.01.
  Followers (same name+phone, 176 officers) 17.7% vs 12.5% p=3e-4. NAZK case-number join names 288/1,157
  procurement convictions. New: MC_TENDER_OFFICERS_V20261107, MC_FEED_TENDERS, *_LIVE tables.
- refresh_live tested (439 tenders, ok). NOT scheduled: Windows task registration denied to Claude; Mark must run it.
- BRONZE frozen since 2026-04-23: Matt's loader; prompt for Matt's session drafted in chat.
- Next: Mark registers the scheduled task; close Word and rebuild brief + one-pager.

- 2026-11-07: dashboard analysis/dashboard/app.py (7 tabs = 7 recommendations, UA/EN, live DEV tables). Verified all tabs
  render; code suggester returns corruptionAwarded 0.997 on a test sentence. Prototype on Mark's credentials; a
  government deployment needs its own Snowflake account/role and hosting.

- 2026-11-07 correction (`contradicted` first pass): C17 E2 counted 8-digit CPV codes (e.g. 45230000) as companies.
  Filtered to codes in the company register or Prozorro bidders: 1,700 links (was 2,409), 136 sole traders (410),
  436 chains (492), 11 reciprocal (11). Results doc + C17 corrected. Dashboard rebuilt (visual console).

- 2026-11-10: dashboard English data view. Sidebar switch "Show data in English" (English UI only). People: official
  KMU 2010 transliteration (analysis/dashboard/en_names.py, Latin look-alike letters fixed); organisations and DASU text:
  SNOWFLAKE.CORTEX.TRANSLATE('uk','en') in-warehouse, cached in data/gold/translation_cache.csv; one-word brands
  transliterated; regions fixed table. Verified in browser: no errors; officers, firms, regions, conclusion text in English.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.

## 2026-11-11: Mark's meeting notes (11/10/26), queued, not started

1. Model: chance of winning bids after an AMCU sanction vs before / vs similar unsanctioned firms.
2. Find more critical, war-time industries (defence, fuel, food, medical, construction/fortification, energy)
   and run the screens by industry. Rule 3: defence cohorts are a selected sample (masking).
3. "How to use this to find corruption": calibrated thresholds, e.g. any dot bigger than X -> look into.
4. Index: how unusual is a company. Rule 1: a review-priority index, never "probability a company is corrupt".
Dashboard stays unchanged until Mark says otherwise; new work is analysis-only first.

## 2026-11-11: meeting-notes ideas done (C19), analysis only, dashboard unchanged

`reproduced`: sanction effect (odds 0.76 in window; 797 firms, wins -94% year after); war-critical industries
(clothing/kit 3.4x, food 2.2x linked; defence 2.6x exclusion-window wins; single-bidder 36.7% -> 51.0%);
triage tiers (tie 8.6x; 10+ lots + tie 10.3x; shape alone <= 1.7x); review score v1 failed (AUC 0.558 < size 0.634),
v2 ties-only flag 2.6x / 3.9x, chosen after v1 failed (optimistic; recheck on 2027 decisions).
Scripts: sanction_effect, critical_industries, triage_thresholds, review_score. Write-up docs/cartel/C19_*.md.
Next: re-registration test for sanctioned firms; add C19 to the Word documents when Mark wants.
- 2026-11-11: C19 woven in: results section 18, brief row 12, one-pager line (still 1 page), index C19; dashboard: overview war-industries chart, AMCU 'do sanctions work', quiet-markets tiers + tier column, registers review badge, new tab 8 Review priority. Verified in browser, no errors.
- 2026-11-11: successor test (C19 E, successor_firms.py, qid 01c857c3): 14.2% of 797 sanctioned firms have a linked new firm; wins recover 5.6% -> 23.5%; sanctioned exiters 19.3% vs 8.2% never-sanctioned (2.4x, p=2e-12; 19.3% vs 9.0% within size). Results doc updated.
- 2026-11-11: successor result in brief (row 12, rec 2), one-pager (1 page), dashboard (AMCU tab: comparison chart + successor list; people-behind-bidder check; registers successor badges); tab 1 industry filter. People check limit raised to 25 companies per person + 188 pairs (a 12-company owner was missed at 10).
- 2026-11-12: model diagnostics (C20, model_diagnostics.py, dashboard tab 9). Fixed C12 score file: straddling pairs were labelled test (leaky AUC 0.792 on 31,140 firms); true test 3,956 firms AUC 0.752. pair_risk_model now saves score_logistic and a 'dropped' split; review_score saves its forward test.
- 2026-11-12: methods document deliverables/Methods_and_Model_Performance.{md,docx} (build_methods_docx.py): principles, metric definitions, model families, every method with test design and full diagnostics; 10 Nov meeting-note items in most detail.
- 2026-11-12: results doc section 19 (model families, diagnostics, "from models to tools"). Surprise-award test (C21, surprise_awards.py, DEV table MC_SURPRISE_AWARDS_V20261112, qid 01c8591c-0203-f7d4-001b-805b01e59d76): NEGATIVE. Winner model as detector AUC 0.467 on either DASU award finding; for unlawful rejection the rule "cheapest bid lost" carries all signal (99.0% recall, 2.0x, AUC 0.756) and nothing ranks further within those lots (model 0.525, premium 0.511, amount 0.468). The two DASU award codes are mirror images (cheapest wins -> should-have-rejected 31.0% vs 20.7%).
- 2026-11-12: dashboard tab 10 Tender X-ray (8 checks on one tender, each with its validation number; cheapest-bid-lost queue with "any dot bigger than this" line) and batch DASU coding in tab 4 (backlog of 10,736 uncoded: 9,726 get a code at 0.5; CSV upload + download). Verified in browser, no console or server errors. Product strategy doc deliverables/Product_Strategy.{md,docx}; video script scene 10c; methods doc 4.6 (+ nested bullets now render in Word).
Next: commit; Mark to give the private GitHub URL; DASU pilot proposal if Mark wants to pursue the strategy.
- 2026-11-12: Tender X-ray added to the brief (row 13, callout, negative result) and one-pager (1 page, Word-checked).
- 2026-11-12: CLEANUP AND REORGANISATION. Code now by study: analysis/studies/{1_paper_audit, 2_shared_owners, 3_dasu_findings, 4_warehouse_checks, 5_courts_and_nazk, 6_models, 7_buyers_officers_contacts, 8_sanctions_and_triage}, analysis/reports/ (builders), pipeline/ and dashboard/ unchanged. Removed one-off helpers (PyCharm sample main.py, build_court_sheet, make_plain_template, build_rmd, Matt-code NLP test, four uncited early EDR tests); empty tools/ and scratch/; 18 __pycache__. Matt's repo copies (3.3 GB), his paper PDF and message files moved OUT to C:/Users/markc/Downloads/ukraine_archive_2026-11-12/matt/ (paths.MATT; read only by studies/1_paper_audit and lib/repro_check). October deliverables -> deliverables/archive/; 15 Oct docx copies and professor v1-v4 -> docs/archive/; recordings/notes -> meetings/ (not in git). Verified 146/147 (only miss: old paths inside archived docs, by design): compile, 7/7 tests, run.py lists 112 in 13 folders, --check ok, imports and parents[] resolve, pipeline.py paths exist, index 35 linked 0 missing, table_consistency runs from the archive, dashboard loads with no errors.
- 2026-11-17: JOINT DECK WITH PETER. deliverables/Buyer_Steering_Joint_Nov2026.pptx (11 slides, October style) and word-for-word script Buyer_Steering_Script_Nov2026.{md,docx} (1,942 words, ~14 min), both from analysis/reports/build_buyer_steering_deck.py (in build_all and the index). Peter's Study A checked in the warehouse: docs/audit/P6_peter_buyer_steering_review.md, scripts and query IDs in docs/audit/P6_checks/. Case A is Marhanets (02142359), not Mykolaiv, driven by one 233.2M direct contract; Case B ~24x not ~100x (one pair sharing a signatory, 7/90 lots); A5 gap 1.49x reproduced but 1.08x within buyer x division x period and 0.86x with utilities (first pass, unverified); DASU should-have-rejected 54.6% vs 37.7% supports evaluation bent toward the favourite. C16's 37.6% corrected to 37.7%.
Next: send Peter the six corrections in P6; re-run A5/A3/A2 on Peter's own favoured list once he shares it.
- 2026-11-17 (later): deck now covers Mark's models and clustering (slides 6-7: DASU coder 0.987, winner 0.841, AMCU-next 0.752, review flag 0.590, surprise detector 0.467 failed; DASU text k-means k=10 ARI 0.794, pairs-not-rings 172/179, timing 38 pairs dropped, favouritism 1.4x, tiers 10.3x). Concentration slide merged into slide 2; A5 slide folded into the channel table. Script 2,538 words (~18 min).
- 2026-11-17 (later 2): model section rebuilt as six slides (9-14): DASU coder, winner model, AMCU-next (learner chart), two failures and their replacement rules, clustering (ARI grid, pairs-not-rings, timing), tests and rules tables; each with why/how, precision, recall (TPR), FPR, F1 and confusion counts from data/gold/model_diagnostics.txt. Deck 15 slides; script 3,083 words (~22 min).
- 2026-11-17 (later 3): Peter's Study A woven into the dashboard. Tab 6: 'The buyer's side' (his headline numbers, excess HHI by buyer group, channel table with our checks, buyer profile from GOLD for any EDRPOU, corrected Case A/B). Tender X-ray: buyer strip (HHI, largest share, direct share, winner's rank) as context, not a 9th check. buyer_spend() reproduces Case A exactly (419.58M, 84.7%, 55.6%, 66.0%; qid 01c879d7-0104-12ff-001b-805b01f230ea). Verified in browser: no exceptions. Deck: 3 slides inserted (model map, text findings, entities+LLM), 18 slides; originals byte-identical.
- 2026-11-17 (later 4): deck cut to 12 slides (Mark asked: 18 too long); six detail model slides moved to deliverables/Buyer_Steering_Appendix_Nov2026.pptx; slide 9 notes summarise them. Kept slides byte-identical, animations on 5 and 6. Script ~10 min.
- 2026-11-17 (later 5): deck cut to 7 slides (one point and one visual each): title, Peter's channels (verdict cards with bar charts), where (animated, text trimmed in place), evaluation (one chart, Mark's own takeaway), staged competition (animated, text trimmed in place), models (AUC chart, F1 and top-10% cards, method chips), close (trimmed). 14 cut slides in the appendix. Scripts and audio rebuilt from the notes.

## 2026-11-17: commercial platform build (platform/, branch platform-v0)

**What changed.** A full-stack rebuild of the console now lives in `platform/` on local branch
`platform-v0` (no remote; nothing pushed). Next.js 16 / React 19 / TypeScript front end, FastAPI back
end, same Snowflake views and `data/gold` files. The Streamlit console `analysis/dashboard/app.py` is
unchanged and is the reference. Docs: `platform/README.md` (run commands), `platform/docs/`.

**Evidence (all `reproduced` this session against the live warehouse, anchor 2026-04-17):**
- Regression baseline captured from the *original* console with Streamlit AppTest
  (`platform/baseline/streamlit_baseline.json`, 71 s). The API matches it exactly on every captured
  number: hero 11,860 linked lots; linked bidders 1,080 / 157 / 1,164 / 125 and 1,282 rows; quiet-market
  zone 91 pairs, 10% vs 3%; favouritism 161; priority 623; models 14 + 16 DASU codes; X-ray queue
  2,864 / 12,825 lots and 1,009M UAH; one tender's eight tiles word for word; registers 450 / 196 /
  395.7M / 64.
- pytest: 73 passed (unit, live contract, regression). One port bug found by the regression and fixed:
  the officer tile must say "none" whenever no bidder is favoured.
- Writes: none to the warehouse, none to `data/`. The console's referral log (which appended to
  `data/gold/referral_log.csv`) is a per-organisation table in the platform's own database.

**Mark's instruction (17 Nov):** no "Peter"/"Пітер" anywhere and no A2/A3/A5/"Study A" codes in the
platform; done in code, copy, API (`/favouritism/buyer-side`) and baseline. The original console and
the decks still contain them (not touched).

- Playwright: 55 passed, 0 failed against the production build (desktop + mobile, both themes,
  reduced motion, auth/plan limits, workflows). Details and fixed defects: `platform/docs/TEST_REPORT.md`.
- Found while testing: the root `.gitignore` line `data/` also hides any source folder named `data`
  (it had kept `platform/apps/api/app/data/` and the table component out of git and out of Tailwind).
  Re-included in `platform/.gitignore`. Worth remembering for any new code folder named `data`.

**Open:** Docker images not built: Docker Desktop needs WSL 2, which is not installed (admin
`wsl --install` + reboot). Commercial blockers (data licence, personal-data basis, map tiles,
migrations, e-mail verification): `platform/docs/COMMERCIAL_READINESS.md`.

**Next command:** `cd platform\apps\api; .venv\Scripts\python -m uvicorn app.main:app --port 8000`
then `cd platform\apps\web; npm run dev` and open http://localhost:3000.

## 2026-11-17 (later): pitch material, spelling, one claim corrected

- **Rules from Mark (in memory):** never commit or push this work to anyone's GitHub but his own
  (this repo has no remote); American spelling everywhere; no co-author name or study codes.
- **Pitch material:** the video walkthrough script is a Claude Doc ("Integrity Console: Video
  Walkthrough Script"); the elevator and idea pitch is
  `deliverables/Integrity_Console_Elevator_and_Idea_Pitch.docx`, built by
  `analysis/reports/build_pitch_docx.py` (plain style, American spelling). Bracketed items are
  Mark's to fill: the ask, pricing, founder background, contact.
- **Spelling:** platform and console English text switched to American spelling (route
  `/favoritism`). The research files keep `favoured` and `defence and security`; code maps them.
  Console re-run headless: 0 differences in rendered values. Platform: pytest 73/73, Playwright
  55/55 on the production build after the change.
- **Claim corrected (`contradicted`):** "the seven learners land within 0.01 AUC" was wrong; the
  spread is 0.100 (boosting 0.662 and 0.730). Fixed in console and platform; see
  `docs/audit/P7_learner_comparison_claim.md`. C12 write-up not yet checked for the same sentence.
- **Mark's running API (PowerShell, port 8000, started 10:08 PM) predates these changes** and has
  no auto-reload: restart it before using the app.

## 2026-11-19: what the console could save (C22, study 9)

- **Question (Mark):** how much would the Integrity Console save an audit agency or other user,
  by agency and for Ukraine as a whole?
- **Answer (`reproduced`):** only the "cheapest bid lost" check has a price. In flagged tenders DASU
  never monitored, the tool surfaces an estimated 0.14 to 0.67 bn ₴ a year of overpayment from
  unlawful rejection. At DASU's recorded correction rate (26% of the money), that is 0.04 to 0.18 bn ₴
  a year actually corrected.
  - Nationally, the 2023-2025 gap to the cheapest bid is 7.72 bn ₴ a year on 297 bn ₴ won. The gap
    is not a loss.
  - DASU confirms unlawful rejection in tenders holding 21.9% of the gap it audited.
  - Three road-maintenance tenders hold 67% of the confirmed money. They were verified on the
    public API.
  - The flag does not raise DASU's overall hit rate (57.9% vs 65.8%).
  - Defense is weakest: 6 of 116 audited flagged tenders were confirmed.
  - AMCU money, time saved and the other seven checks are `unavailable` or unpriced.
- **Files:**
  - write-up `docs/cartel/C22_value_estimate.md`;
  - script `analysis/studies/9_value_estimate/value_at_stake.py`, registered in `run.py` WAREHOUSE;
  - output `data/gold/value_at_stake.json`.
- **What would narrow the range:** a random audit of about 300 flagged tenders DASU never
  monitored, and DASU outcome data (contracts terminated, money returned).
- **Later the same day: estimate added to the pitch in plain money.** The pitch docx has a new
  section, "What it is worth, in money": hryvnias and dollars, a typical and a largest case, and
  one in nine vs one in a thousand.
  - The 60-second elevator pitch and the auditor line now carry the estimate.
  - The proof row now uses C22's denominators (11.1% vs 0.1%).
  - Mark's own edit to the docx (the "placeholders" sentence deleted) is now in the builder.
  - The video script Claude Doc (rev 26) got the same numbers: scene 5, the investor close, a
    say/never-say row, a plain-numbers table and a source.
  - Dollars use the NBU rate for 19 Nov 2026, ₴45.20 (from bank.gov.ua). C22's first draft used 41
    from memory; corrected.
  - The X-ray tile still says "7.1% vs 3.6%" (C21 denominators, which include 2025-26 conclusions that
    cannot carry the code); not changed.
- **Same day: X-ray tile updated to C22's figures** in the platform (shared copy file, queue KPI)
  and the console (tile and KPI). The new text is "unlawful rejection 11.1% with this sign vs 0.1%
  without; 99% had it". The "2.0x" is dropped. A correction note was added to C21.
  - Checked headless in Ukrainian and English, and in the Markdown evidence export.
  - pytest 72/73. The one failure is unrelated: `test_quiet_markets_default`. Quiet markets'
    `LIMIT 6000` cuts inside a 275-pair tie, so one figure varies from run to run; see
    `docs/audit/P8_quiet_markets_tie.md` (not fixed).

## 2026-11-19: data refresh made automatic. Plan drafted, waiting for Mark's approval

- **Plan:** `docs/audit/P9_data_refresh_plan.md`. It holds the fetch → silver → DEV chain for
  each source, the catch-up estimate and the exact `Register-ScheduledTask` commands.
- **Nothing is scheduled yet.** The catch-up has not run (the feed is still at 2026-04-17).
- **Catch-up estimate:**
  - 210k-300k tenders, 7-10 bounded runs, 10-14 h of fetching;
  - about 2-3 credits if refresh_live commits once per run, 10-14 credits as the code is now.
- **Gaps found:**
  - fetch_amcu needs `scratch/amcu_resources.json`, which is missing;
  - load_to_dev reloads every table under the old dated names, so it can't be the weekly AMCU load;
  - the console and platform read `MC_AMCU_DECISIONS_V20261029` directly;
  - `MC_EDR_ENTITIES` and the owner-pair views never move after an EDR refresh.
- **Done:** the console sidebar now shows the real data state instead of "LIVE / refreshes nightly".
- **Next, after approval:**
  1. the refresh_live changes (commit per run, gzip, log every query, `--owners-only`);
  2. `refresh_amcu.py`;
  3. the catch-up runs;
  4. register the three `\Integrity\` tasks and start each once.

## 2026-11-24: refresh tasks registered; Prozorro catch-up running

**Scheduled (Windows Task Scheduler, folder `\Integrity\`, as Mark, run as soon as possible after a missed start):**

| Task | When | Runs | Log |
|---|---|---|---|
| Prozorro refresh | daily 03:00 | `refresh_live --skip-owners` | `data/logs/refresh_live.log`, `data/bronze/prozorro_feed/refresh_log.jsonl` |
| AMCU refresh | Tuesday 04:00 | `refresh_amcu` | `data/logs/refresh_amcu.log`, `data/bronze/amcu/refresh_log.jsonl` |
| EDR refresh | Sunday 05:00 | `refresh_live --owners-only` (downloads only when UO.zip is 30+ days old) | `data/logs/refresh_edr.log`, `data/bronze/edr/refresh_log.jsonl` |

Check:

    Get-ScheduledTask -TaskPath "\Integrity\" | Get-ScheduledTaskInfo | Format-Table TaskName, LastRunTime, LastTaskResult, NextRunTime

Turn off:

    Disable-ScheduledTask -TaskPath "\Integrity\" -TaskName "<name>"

Remove:

    Unregister-ScheduledTask -TaskPath "\Integrity\" -TaskName "<name>" -Confirm:$false

**First manual starts (24 Nov):**

- **Prozorro:** exited cleanly. It found the catch-up's lock and did nothing; it gets a real
  start after the catch-up.
- **AMCU and EDR:** failed. **data.gov.ua returns HTTP 403 ("Портал тимчасово недоступний") to
  this machine for every URL, including the home page.** Both jobs log the error and retry on
  schedule. UO.zip (28 Sep) was not touched.

**Code changes:**

- **`refresh_live`:**
  - one commit per run (gzip buffer files, PUT and COPY at the end; offset saved only after it);
  - gzip from the API;
  - every statement logged with query ID and seconds;
  - a lock per mode;
  - `--owners-only`, which also loads `MC_EDR_ENTITIES_V<date>` and `MC_V_EDR_ENTITIES_LATEST`.
- **`refresh_amcu.py` (new):** lists, fetches, parses and classifies the register, loads
  `MC_AMCU_DECISIONS_V<snapshot date>`, and repoints `MC_V_AMCU_DECISIONS_LATEST`.
- **`dev_views.sql`:** `MC_V_AMCU_FIRMS` now reads the LATEST view.
- **`fetch_edr`:** downloads to a .part file and swaps it in only when complete.
- **Console and platform:** `ENT`/`AMCU` now read the LATEST views (same rows today). The console
  sidebar shows the AMCU and EDR job failures.

**Catch-up:**

- Script: `scratchpad/catchup.sh` (bounded runs of 30,000 tenders or 90 minutes, at most 12).
- Progress: `data/logs/catchup.log`.
- Smoke run: 300 tenders in 96 s, 26 statements logged.

**Still not live:**

- AMCU and EDR, until data.gov.ua answers again;
- DASU (Matt's BRONZE, 23 Apr);
- the owner-pair views (`MC_V_OWNER_NAME_FREQ`, `MC_V_FIRM_OWNERS_CAPPED`, `MC_V_STRICT_PAIRS`) and
  the gold pair tables, which stay on the dated builds by design.

**Also today:** `docs/audit/P10_cartelnet_review.md`, a review of cartelnet.org (built on Matt's
cartel-screening pipeline; no author credited; its "locked test" claim conflicts with Matt's own
DEVIATIONS.md).
- **Platform tests after the switch: 71/73.**
  - `test_quiet_markets_default` is the known tie (P8).
  - `test_xray_queue_totals` now counts 2,865 of 12,827 lots against the baseline's 2,864 of
    12,825. The 300 tenders loaded by the smoke run add 48 priced lots to that window, most
    replacing rows already there (query `01c8a089-0104-36ab-001b-805b02036942`). That is a data
    change, not a code one.
  - The 17 Nov Streamlit baseline is now stale for every live-data check. **Recapture it once the
    catch-up finishes** (`platform/baseline/capture_streamlit_baseline.py`), then rerun the tests.

## 2026-11-24: free alternatives compared (from public descriptions; none could be tested from here)

**Compared:**

- Prozorro's own risk-indicator system (about 40 rule-based indicators, chosen by expert
  consultation, flagged tenders sent to DASU);
- ProACT (World Bank / GTI, 19 indicators, 46 countries);
- ARACHNE (EU funds only, 100+ indicators);
- the TI Ukraine / YouControl link tool;
- BI Prozorro.

**Finding:** they win on coverage, freshness, adoption and price. Ours is the only one I found that
shows on each flag how well it held up against later enforcement. It also puts register links
(owners, contacts, AMCU history, successors, officers) on one tender page with an evidence export.

**Idea (not started):** score the state's own ~40 risk indicators against DASU and AMCU outcomes,
the way C21/C22 did for "cheapest bid lost": which official indicators actually find violations.
It would turn the main free competitor into an input.

## 2026-11-24: C23, the state's own risk indicators scored (study 10)

**Result:** of 48 official indicators with 30+ DASU audits, 3 find violations more often than
same-year audits with no indicator, 19 less often, and 26 no clear difference.

- The one current winner is `sas24-3-10`: 87.5% vs 64.8%, 1.35x, n=1,201.
- The most-used current indicator is `sas24-3-2` (n=2,799). It finds a violation in 44.4% vs 64.4%,
  but unlawful rejection in 10.8% vs 1.1%.
- Our "cheapest bid lost" rule gives unlawful rejection 11.1% vs 1.1%. That is equal to, not better
  than, the official rejection indicators (`sas-3-2` 28.2%, `sas-3-5` 18.3%).

**Limits:** this is precision when audited. The baseline is non-random audits. Violation codes
stop in 2024.

**Files:** write-up `docs/cartel/C23_official_risk_indicators.md`; script
`analysis/studies/10_official_indicators/official_indicators.py`; output
`data/gold/official_indicators.*`.

**Indicator names:** from github.com/ProzorroUKR/prozorro-risks. mof.gov.ua returns 403 here, like
data.gov.ua; Ukrainian government hosts look blocked from this machine.

## 2026-11-24: catch-up survives connection drops

- **What happened:** Mark's internet dropped at 11:55, and run 2 failed (DNS). The saved position
  stayed at 5 May, so nothing was half-loaded. But the old code would have thrown away the 28,318
  tenders run 2 had already downloaded (5-20 May).
- **refresh_live now:**
  - records the feed position after every page (`pending/manifest.json`);
  - on a network error stops cleanly and commits what it has;
  - at the next start, `recover()` loads leftovers first (`salvage()` trims any broken tail) and
    resumes from the manifest.
  Run 2's files were recovered this way, with a manifest made from the last saved tender minus one
  hour.
- **The catch-up loop** (scratchpad `catchup.sh`) now retries a failed or early-stopped run after
  5 minutes, at most 8 times in a row and 16 good runs in all. Progress: `data/logs/catchup.log`.

## 2026-11-24: validation audit finished; sanction forecast built and validated; deck redesigned

**Gate artifacts:** `docs/audit/P11_validation_audit_findings.md` (part 2), `data/gold/validation_audit.json`,
`docs/forecast/F1-F3`, `data/gold/forecast/` (model_report.json, forecast_status.json, scores, model),
`docs/CORRECTIONS.md`, `docs/strategy/assessment_2026-11-24.md`, `deliverables/Integrity_Console_Overview_Nov2026.pptx`.

**Validation audit (`reproduced`, dated tables):** cheapest bid lost 295/4,604 (6.4%) vs 3/4,518; ratio 96.5
[31-301] (114 was the live-table, violation-denominator figure). Audit status: 0 row-level disagreements. Linked
bidders forward 9.8% vs 3.3%. Buyer favoritism not robust out of time; officer favoritism on 28 audits. Among
audited tenders only cheapest-bid-lost adds value. Money: ₴4.71bn/yr price gap, 10.8% confirmed share (3.1-20.8%),
scenario ₴97-510M/yr; recovery not measured (26% is remediation).

**Sanction forecast:** LightGBM discrete-time hazard on a point-in-time company panel (22 quarterly dates,
12-month windows). Final 2025: 12-month AUC 0.724 [0.706-0.742], +0.04-0.07 over size, calibration 1.00, slope
0.95: gate passed (run 3; runs 1-2 had defects, kept). Fresh Oct 2025 / Jan 2026: 6-month AUC 0.783. Calibration
varies 0.27-2.33 across periods, so the product leads with rank. Scored 41,721 companies as of 1 Apr 2026. API
`/api/v1/forecast/*`, page Investigate → Sanction forecast. Tests: 21 forecast + 43 API unit tests pass; web
typecheck passes.

**Corrections applied:** pitch (builder corrected, docx rebuilt in place),
scorecard brief rebuilt, X-ray tiles and DASU states (dashboard, API, contract, web), market segments, C21-C23
notes. Old docx in `deliverables/archive/2026-11-24_before_correction/`.

**Still open:**
1. Video script (Claude Doc) corrected in place (rev 45); its scene 5 figures still to fill.
2. Done: pitch rebuilt in place; the temporary `_corrected.docx` removed.
3. Catch-up loop: feed reached 2026-07-10 (run 7 started 15:01). When it finishes: newest tender date, run the
   Prozorro scheduled task once, recapture the Streamlit regression baseline.
4. Forecast refresh to a later prediction date needs a new dated bid table (F3, "Refresh").
5. Validation roadmap studies 1-2 (random audit sample, timed trial) need a partner.

**Next step:** when `data/logs/catchup.log` ends with "catch-up finished", report the newest tender date and run the
Prozorro scheduled task once.

## 2026-11-24 (late): forecast phase II in progress (point-in-time correction and controlled revalidation)

**Authorized by Mark:** rebuild the AMCU register point-in-time, fix population and publication leakage, run E0-E5.
**Done (commit 5298bbd):** F4 independence review; F5 target and outcome audit; product restricted to experimental
(gates per ranking, calibration, horizon, eligibility, freshness; ended windows hidden); leakage tests.
**Key facts:** target = named as liable in an AMCU bid-rigging decision (appealable). Our snapshot reader had skipped
37 of 265 files (Form 2 layout, 2021-06; English files without codes, Sep 2022-May 2023), which made 2022 look like a
200-day publication delay. Reader generalized; v1 output archived as `*_v1_216files.*`.
**Running / next, in order:**
1. `py -3.12 analysis/studies/12_sanction_forecast/amcu_point_in_time.py --reparse --load` (all 265 files; loads
   PROZORRO.DEV.MC_AMCU_PIT_V20261124). Check `data/gold/forecast/amcu_point_in_time.json`.
2. `py -3.12 analysis/studies/12_sanction_forecast/panel_pit.py` (v3 panel: w_pit point-in-time sample, w_old
   original sample, *_dd and *_pub history features, next_seen).
3. `py -3.12 analysis/studies/12_sanction_forecast/experiments.py` → `data/gold/forecast/experiments.json`,
   `intensity_eval.csv`. Then write F6 (protocol) and F7 (results), update deck slide 8 and A5, commit per stage.

## 2026-11-24 (night): forecast phase II complete through revalidation and the first prospective snapshot

**Result (F7, `docs/forecast/F7_revalidation_results.md`):**
- **Ranking holds out of time:** 12-month AUC 0.70 on folds A and B; 0.72-0.73 on the re-evaluated 2025 cohort;
  size alone 0.66-0.67.
- **Probabilities fail calibration** at every horizon and in every period (predicted/observed 0.23-2.44). The cause
  is AMCU's own output swinging 2-6x (a first-quarter trough every year, a threefold rise 2023-25), and the best
  forecast of it misses by about 2x.
- **Leakage corrections:** at most 0.015 AUC.
- **The point-in-time training sample** under-counts low-risk events, so its levels are 10-20% low. The fix is
  full-population training.
**Frozen:** E5a (F6 rule on folds A and B; `docs/forecast/frozen_2026-11-24/`).
**Gates:**
- ranking: retrospective pass;
- calibration: fail;
- 24 months: not validated;
- prospective: pending.
The product withholds probabilities and shows the experimental rank.
**First prospective snapshot:** `data/gold/forecast/prospective/2026-10-01/`.
- Population: 41,104 companies (live tables to 19 Oct 2026).
- Freshness: stale (54 days); drift is small (erratum file).
- First 3-month readout: March 2027.
**Tests:** 30 forecast, 46 API, web typecheck clean. Deck: 24 slides (v1 archived), slide 8 and appendix A4, A5, A10,
A11, A12 updated.
**Next, in order:**
1. Done (commit 2309492, F7 section 7): full-population training removes the sampling-noise bias and calibrates fold B
   (E5a: 0.90-1.09), but not across years. Adopt full-population training in the next frozen version.
2. **Scenario-conditional probabilities:** probability given an assumed AMCU enforcement rate, shown with the
   observed range.
3. **Monthly:**
   - `py -3.12 analysis/studies/12_sanction_forecast/prospective.py score` (after the live refresh);
   - `prospective.py monitor`. Scheduling it as a Windows task needs Mark's approval.
4. Recapture the Streamlit regression baseline after the catch-up.

## 2026-11-24 (late night): phase III started; monthly forecast task registered

**Task:** `\Integrity\Sanction forecast monthly`, day 5 at 07:00.
- Registration script: `analysis/studies/12_sanction_forecast/ops/register_monthly_task.ps1`. Explicit python.exe
  and working directory; StartWhenAvailable; IgnoreNew; 3-hour limit; restart hourly up to 12 times.
- Job: `monthly.py` (lock, prerequisites, freshness, idempotent score, classification, monitor), logging to
  `data/logs/forecast_monthly.jsonl`.
- Tested:
  - dry run;
  - manual run (snapshot exists → skipped; monitor ran);
  - normal run (deferred while the catch-up runs, exit 3);
  - registered-task start (deferred, LastTaskResult 3).
**Blocker (needs Mark):** the AMCU register and company registry cannot be refreshed from this machine
(data.gov.ua returns 403; `\Integrity\AMCU refresh` and `EDR refresh` fail). Prospective outcomes cannot be scored
until a newer register snapshot arrives (another network, a VPN or a manual download into
data/bronze/amcu/snapshots + manifest).
**Snapshots:**
- 2026-10-01: "reconstructed as-of" (generated 54 days after its origin).
- The first genuinely prospective origin is 2026-12-01, once the live data reach it.
- 2026-11-29: FINAL PRESENTATION after the professor's dry-run feedback (transcript: Practical DS Dry Run_transcript.txt). deliverables/Prozorro_Final_Presentation.pptx built from Matt's 12-slide version (Downloads/..._vmacfarlane.pptx, left untouched): new story slide (question + system + two findings), kickers tying each slide to the story, plain-language data slide (bid contacts come from Prozorro bids), worked HHI example, Zhytomyr explained (west of Kyiv, Belarus border; 15.4% of linked lots vs 3.6%), stale 'see slide 4' line fixed, backlog figure corrected (9,726 of 10,736), names/codes removed from slide text, American spelling; Matt's detail slide, the hypothesis slide and the cases hidden as backup. 10 slides shown. Scripts: Prozorro_Final_Presentation_Script(.md/.docx, 1,331 words) and _Script_Mark (611 words), via build_buyer_steering_deck.py --deck. Audio not regenerated (Mark's instruction).
- 2026-11-29 (later): PRIVATE-SECTOR PIVOT (C24, study 13_money_outcome). Money outcome = next-year public-revenue collapse (80%+ fall) for companies with 1M+ UAH (150,859 firm-years 2017-2024; qid 01c8bebf-0204-42a9-001b-805b02096026). Back-test 2023-24: business baseline AUC 0.731, + integrity signals 0.736 (+0.0055 [0.0039, 0.0070]); top 10% precision 57% vs 25% (2.3x), recall 23%, F1 0.324, FPR 5.7%. AMCU decision: collapse 55% vs 29% (MH OR 3.22); owner/contact links 0.76 (linked firms more stable: legal risk, not revenue risk). 2025 scored (20,708 companies; bands high 57% / elevated 42% / normal 18%). Newcomer penalty live: cheapest bid lost 33.5% (new to buyer) vs 15.2% (familiar). Dashboard tab 11 'For business' (counterparty check, bid or no bid, due-diligence report), AppTest clean. Guarantees checked (bank guarantee; performance security up to 5%, one source). Write-up docs/cartel/C24_money_outcome.md. Pending: pivot slide in the final deck (deck was open).
- 2026-11-29 (later): BID INTELLIGENCE started (study 14_bid_intelligence). Audit so far: the C16 winner model (AUC 0.841) is NOT pre-bid: its price position (was the bid the lowest) and crowding (final number of bidders) are only known after submission. Dataset v1: PROZORRO.DEV.MC_BIDWIN_PIT_V20261129 (build qid 01c8bf0f-0204-42a9-001b-805b02096106): priced bids on single-lot tenders with a GOLD budget (TENDER_HASH_ID = TID), 2022 to Apr 2026 (60,945 / 374,660 / 379,056 / 398,869 / 112,269 bids by year), firm/buyer/market history via ASOF joins with a fixed 30-day lag; 40% lot-clustered sample in data/gold/bid/bidwin_sample.csv.gz (596,926 rows). v1 is provisional: a data audit workflow is checking price semantics (initial vs final auction prices), real award timestamps, budget revisions/VAT and outcome stages before any model is trained.
- 2026-11-30: CLOSING-SLIDE CLAIMS VERIFIED (docs/audit/P11_closing_slide_claims.md; closing_claims.py). 57.2% (2,257/3,945, CI 55.6-58.9) vs 25.3% (39,441), 2023-24 holdout; 33.5% (220,511 lots, CI 33.0-34.0) vs 15.2% (165,615), 2019-2026, every year and procedure; 55.1% (1,111 company-years, 683 firms, CI 51.4-59.2) vs 29.2%, 2017-2024 (48.7% vs 25.0% in 2023-24); 19/188 = 10.1% vs 1.21% = 8.4x (5.4-12.6x), all 19 decisions after first co-bid. None measures savings: slide retitled "Who would pay for this, and why", savings disclaimer added, notes rewritten.

## FUTURE WORKSTREAM (planned, not started): business-intelligence expansion
Plan: docs/business/BI_expansion_workstream.md. Seven areas (company dossiers, relationships, markets, financial health,
monitoring, enterprise API, predictive), each with reuse, missing data, sources and licences, differentiation and order.
Starts only after the bid engine. First steps then: dossier page/API from existing tables, procurement market
intelligence, award watchlists; then Prozorro plans and contracts (reachable from here); data.gov.ua sources (financial
statements, tax debt, bankruptcy) are blocked from this machine and need an approved access route or licensed provider.
- 2026-11-30: BID ENGINE DATA AUDIT DONE (docs/bid/B0_data_audit.md) and PROTOCOL FROZEN (docs/bid/B1_validation_protocol.md, before any model). Key facts: LB AMOUNT is the FINAL post-auction price (award = final in every case; 52% of auction bids end below their initialValue); initialValue exists only from 2025 (0% 2015-2024, 75% 2025, 100% 2026), so initial-submission models are 2025-2026 only; LB drops every price quotation (bid-level value not read when there is no lots array) - a defect also narrowing the cheapest-bid-lost and newcomer figures; VAT flag never differs from the tender's (0 of 647,445); awards carry real decision dates (median 0-4 days after the deadline; 1.2% > 30 days), so v2 uses actual award dates (30/60/90-day lags only as sensitivity); 12-17% of lots have a disqualification, 3-10% no award. Next: dataset v2 from raw JSON (initial and final prices, outcome stages, actual availability dates, price quotations restored), independent skeptic review, then models per B1.
- 2026-11-30 (later): BID ENGINE BUILT, WAITING ON THE WAREHOUSE. Commits 31bd4e3 (dataset v2 builder) and 60b9b56 (engine + validation). Shared library analysis/lib/bidintel (features, JSON model bundles with a numpy LightGBM scorer, optimizer with the B1 product states, live-context SQL); analysis/studies/14_bid_intelligence/fit_validate.py runs B1 as frozen (folds, cross-fitted calibration, selection.json before the holdout, lot-bootstrap CIs, slices, gates, ablations, simulated policies, immutable experiments, engine bundles in data/gold/bid/models/<run>/ + current.json). 25 offline tests pass (synthetic only, incl. an end-to-end run of both stages); API unit suite 54 pass. PIT SQL corrected before first build: availability never before own deadline + 1 s; market stats keyed by availability year from 2020 (v1-style keying left 2022 without market rows and leaked late-December awards into January); undecided lots flagged (outcome_pending). Uncommitted (pending an AppTest): analysis/dashboard/bid_tool.py + tab 11 'Bid pricing', platform/apps/api app/services/bid.py, routers/bid.py, tests/unit/test_bid.py.
  - Warehouse: MC_BIDV2_BIDS_V20261130 CTAS (qid 01c8c02d-0304-4249-001b-805b02093722, X-Small) started 2026-11-29 21:33 PST under a 3600 s session timeout (the script now sets 7200 s; warehouse limit is 48 h). Clustering on dateCreated prunes 3 of 3,043 partitions, so no cheaper filter exists. A waiter (scratchpad wait_then_build.py) runs the PIT build + sample when it succeeds.
  - Next commands, in order: `py -3.12 analysis/run.py build_bid_dataset_v2` (if the waiter did not), then `--variant lag30|lag60|lag90`; skeptic review of B0 claims and the v2 tables; `py -3.12 analysis/run.py fit_validate`; then `fit_validate --lag-check <run>`; write docs/bid/B2.
- 2026-11-30 (evening): FOR BUSINESS TOOLS ARE IN THE WEB CONSOLE (commit 543fb9b). Standing rule added to CLAUDE.md: user-facing work goes in platform/apps/web, complete only when reachable from the sidebar at localhost:3000 (the Streamlit bid tool was built first by mistake; it stays but is not the product). Sidebar group "For business": /business/bid-pricing, /business/bid-or-no-bid, /business/counterparty, /business/due-diligence, on API /api/v1/bid/* and /api/v1/business/*. Checked signed in (local test account, credentials in git-ignored platform/apps/api/.env.local-test-account) with live data. API on :8000 now runs from .claude/launch.json with --reload.
  - Independent code review: docs/bid/B2a_code_review.md (26 of 34 confirmed); fixes in 543fb9b and 19b19ac; protocol revised to docs/bid/B1_validation_protocol_v2.md BEFORE any holdout; docs/bid/CORRECTIONS.md. Dataset rebuilt V20261130B (+ lag30/60/90); coverage alerts confirm the feed has no cancelled tenders after 17 Apr 2026, so 2026 windows end 2026-03-31.
  - NEEDS MARK: approve adding 'cancelled' to the live feed's status filter (refresh_live.py KEEP_STATUS) and a re-sync from 17 Apr 2026; this changes the scheduled ingestion, so it was not done.
  - Running: `py -3.12 analysis/studies/14_bid_intelligence/fit_validate.py` (both stages). Then: `report_b2.py`, `fit_validate.py --lag-check <run>`, write docs/bid/B2_model_validation.md, check /business/bid-pricing end to end.
- 2026-12-01: CANCELLED-TENDER BACKFILL DONE (refresh_live --backfill-cancelled, 2026-11-30 11:08-13:13, 2,321 listing pages from 17 Apr 2026 to the nightly position 2026-11-30 10:04:22). Source census 21,655 unique in-scope cancelled tenders; 21,655 missing before (0 stored), 21,655 restored, 0 gaps by deadline month x procedure (docs/bid/B4_cancelled_backfill_coverage.json); 1,364 of them had been stored earlier in another status and were cancelled later. Nightly feed state untouched by the backfill; the 2026-12-01 03:00 nightly run (KEEP_STATUS now includes cancelled) continued from the same position (8,848 tenders) and refreshed the live tables. Dataset V20261130C rebuilding; then eval_restored.py (frozen bundles, Apr-Oct 2026). Validation run bid_20261130_105559: M3 selected both stages; ranking pass, calibration FAIL (pred/obs CI excludes 1 at n=470k/318k), so the console shows relative positions only. Deck reassessed against the dry-run transcript: docs/audit/P12_dry_run_deck_reassessment.md (awaiting Mark's go-ahead for a v2 file).
- 2026-12-01: deliverables/Prozorro_Final_Presentation_v2.pptx (+ v2 scripts) for team review: 9 shown slides (title, findings, data, outsider penalty, buyer side/Zhytomyr, staged competition, models, who would pay, new close), HHI and steering tests moved to backup; animations kept (3/27/6/19 effects); originals unchanged.
- 2026-12-01: dataset V20261130C (after backfill): 3,974,331 target bids, no 2026 no-award cliffs (remaining alerts: Feb-Apr 2022 undecided lots; Oct 2026 undecided 0.45%). Frozen evaluation Apr-Oct 2026 (docs/bid/B5_restored_period_evaluation.md): ranking holds (AUC 0.786 final / 0.784 initial), calibration fails (pred/obs 0.902 / 0.937); console state unchanged (relative only). Live history (lib/bidintel/history.py) now reads MC_BIDV2_BIDS_V20261130C.
- 2026-12-01: B1 v3 executed to the final freeze (docs/bid/B7_v3_development_november_freeze.md): refit + Platt chosen for both stages; November check passed calibration, failed ranking against a post-bid comparator -> B1 v3.1 (pre-bid M1 baseline), re-frozen as bid_v3_20261201_112946_v31 at 2026-12-01 16:44:22 UTC. Prospective scoring: prospective_bid.py snapshot daily after the 03:00 feed refresh (scheduling awaits Mark's approval), outcomes/report later; decision 2027-04-01. Console unchanged (relative only).
- 2026-12-01 (late): PROSPECTIVE TEST SCHEDULED (docs/bid/B8_prospective_schedule.md). \Integrity\Bid prospective snapshot (daily 04:00, hourly retries to 16:00; scores once per successful nightly feed refresh; log data\logs\bid_prospective_daily.log) and \Integrity\Bid prospective outcomes (Mondays 05:00; log data\logs\bid_prospective_weekly.log), via prospective_job.py. Retry-safe (refresh consumed once, second-stamped files, no overwrite, .part then rename, bids saved once). Ledger counts by procedure group incl. missed (feed too late / price unavailable); zero-eligible alert after 2 consecutive judged snapshots (alerts.jsonl); first_batch.json written on the first nonempty batch. current.json unchanged (240c4d796bbaf4d1), console relative only. First production snapshot 20261201193358: 0 bids (feed predates the freeze). Next: read first_batch.json and the 2026-12-02 daily log.
- 2026-12-01 (night): B1 v3.2 TIMING GROUPS (protocol section 11, logged before any prospective bid was saved). Each prediction carries predicted_at_utc (actual scoring time), price_first_available_utc, history_cutoff_utc; ledger/daily log/first_batch/alerts show pre_deadline / post_deadline_pre_decision / after_decision_or_uncertain per procedure; weekly join adds each lot's first decision time (all fetched versions); release counts groups 1-2 only. From the feed, pre_deadline is 0 by construction (open tenders not fetched; public API: 0 of 40 open tenders expose bids). Dry run Nov 29-Dec 1 (scratch): PQ 0/2,095/3,223, auctions 0/895/194. Console capture of a supplier's own price assessed (docs/bid/B9_console_capture_assessment.md): feasible, not built; needs its own protocol (v4), legal advice on holding sealed prices, credential rotation, real supplier users. API on :8000 had been stopped by the desktop app (all console pages 500); restarted, pages verified signed in. Next: read data\logs\bid_prospective_daily.log after the 2026-12-02 04:00 run.
- 2026-12-01 (night): COMBINED PAPER v1 WRITTEN (deliverables/paper/v1_2026-12-01/). Mark's decision: one paper combining Catching Cartels (linked rivals) and Winning by Favour (outsider penalty); no Matt prose used. New analysis (analysis/studies/15_linked_records_paper/, outputs data/gold/paper/, DEV tables MC_PAPER_CONTESTS_V20261201, MC_PAPER_PAIR_LINKS_V20261201): independent close-contest rebuild, Res.1178 period, cheapest bid disqualified 36.4% (outsider) vs 14.8% (incumbent), +21.5 pts [20.5, 22.6], 122,321 contests (original +20.4 [18.9, 21.6]); within firm +16.0, within buyer +21.8, 2026 +19.2, sealed +14.8, experience placebo +2.4, placebo cutoffs null. Linked rivals (150,994 pairs): same AMCU decision 9.0% (45/501) vs 0.33% unlinked, MH RR 26.8 [20.0, 35.9]; owners and bid contacts carry it, signatory-only 0/51; all 539 joint decisions after first co-bid. Art. 17(1)(4) three-year rule and art. 29(9)-(11) verified on zakon.rada.gov.ua. Files: manuscript_v1.docx + manuscript_v1.md (source, build with analysis/reports/build_paper_docx.py), figures/, verification_note_v1.docx/.md (claims C1-C31, open author items U1-U11). Next: authors decide U1-U11; then v2 in a new folder.
- 2026-12-01 (late night): RECONCILIATION of paper v1 vs final deck (deliverables/paper/v1_2026-12-01/reconciliation_v1.{md,docx}; manuscript, note, deck untouched). Findings: 125,817 -> 122,321 is mainly the award-decision filter (rebuild without it 126,418; filter removes 4,081). 21.5 is a fitted local-linear jump (intercepts 14.843 / 36.389; raw rates within h 15.2% / 39.1%); the original's CI 18.9-21.6 is robust bias-corrected (center 20.2), conventional 19.1-21.8. CORRECTION: AMCU decision key must be normalized number + date (body spellings vary): register 2,957 decisions not 3,499; linked same-decision 46/501 = 9.2% vs 506/150,493 = 0.34%, MH 26.7 [20.0, 35.7]; 54 decisions (not 62) name both firms of 46 linked pairs; none checked for the tender (texts not read; checklist data/gold/paper/decisions_to_check.csv). Register links are retrospective (all 16 register-linked joint decisions predate the 29 Sep 2026 EDR snapshot); contact links preceded all 33 contact-linked joint decisions. Signatory-only: 0/51 any and same decision (7/51 one firm named). Scripts: reconcile.py, same_decision_key.py, link_timing.py. Next: authors agree wording, then v2 in a new folder.
- 2026-12-08: CLASS FINAL REPORT WRITTEN (Canvas "Final_Report", due Thu 10 Dec 2026 23:59; Mark uploads it himself). Source and build: deliverables/paper/v2_2026-12-08/Final_Report_v2.md -> Final_Report_v2.docx (analysis/reports/build_paper_docx.py), figures/ figure1-4 (PNG+PDF; figure4 buyer concentration added to make_figures.py). Upload copy: Final_Report_Crisci_MacFarlane_Yeh.docx at the repo root (same file, 508,829 bytes; 44 pages in Word, 12 tables, 4 figures, all black, no shading). Authors: Mark Crisci, Matthew R. MacFarlane and Yu-Hsin Yeh. Covers the content of all 19 slides of deliverables/Prozorro_Final_Presentation_v2.pptx, backup slides included, using the slide figures first with refinements beside them (outsider penalty 35.1/14.6, +20.4, 125,817 contests; rebuild +21.5 on 122,321; linked rivals 188 pairs / 8.4x as presented, by link type on the normalized decision key 46/501). Yeh's concentration and favored-vendor figures and MacFarlane's mechanisms are marked reported, not rechecked. v1 files unchanged. Next: Mark reads the Word file and submits.
- 2026-12-08 (later): FINAL REPORT REWRITTEN AS PROSE after Mark's feedback (mostly bullet points, odd citations). Bullets 237 -> 0, bold run-in labels removed; internal sources (script and JSON names, query IDs, project codes) moved out of the body and table notes into Appendix A; teammates' studies and the five data sources added to the references in APA style (MacFarlane 2026a/b, Yeh 2026); every table's notes now set as notes (builder change); Section 5 corrected: 817,284 is the wartime test set, not all bids. Number check against the committed version: no figure lost (only query-ID fragments and the run label removed). 37 pages, 13 tables, 4 figures. Upload copy refreshed at the repo root.
- 2026-12-08 (later): Final report switched to first-person plural throughout (Mark: "we're a team"). Teammate names now only in the author line and Author contributions; "the original study" -> "our first estimate / first analysis", Yeh's study -> "the buyer-side analysis"; reported-vs-reproduced status kept by analysis ("not re-run", "not rechecked") and in Appendix C (now "Status of each result", no names); MacFarlane 2026a/b and Yeh 2026 removed from the references (no longer cited). Rebuilt Final_Report_v2.docx (226 paragraphs, 13 tables, 4 figures). Root upload copy NOT refreshed: Mark had it open in Word; copy v2 over it once Word is closed.
- 2026-12-08 (later): Final report paragraphs set to APA style (0.5 in first-line indent, no space between paragraphs; abstract flush left; references hanging). Builder option `paragraphs: "indented"` in the front matter, so other documents built with it are unchanged. 36 pages. Upload copy refreshed at the repo root (identical to Final_Report_v2.docx).
- 2026-12-08 (later): SHORT AND LONG VERSIONS IN MARK'S VOICE (deliverables/paper/v3_2026-12-08). Voice model: Michael B. McCoy (Mark's favorite author; five PDFs in Downloads) for sentence structure, punctuation and flow, with Mark's own thesis (Downloads/Old Thesis.docx) for vocabulary and concede-then-rebut moves; measured targets: median sentence 25-28 words, semicolons 5-8 and em dashes about 2 per 1,000 words, dated-scene opening (Marhanets, Dec 2023), "If X, Y" contrasts, fronted concessives. Mark's own two opening sentences (added by him in Word to v2/Final_Report.docx at 17:13) are kept in both, after the scene, with grammar fixed (later->latter, undermines->undermine). Final_Report_Short.md -> 14 pages in Word (class submission; upload copy Final_Report_Short_Crisci_MacFarlane_Yeh.docx at the repo root); Final_Report_Long.md -> 39 pages (publication version; numbered sections kept for the cross-references; tables, references and Appendices A-C copied verbatim from v2 by scratch assemble_long.py). Checks: every number in Short appears in v2; Long and v2 have identical number sets both ways; no British spellings, no names or study codes in the body, no 8-word run copied from McCoy or the thesis. Builder changes: table rows never split across pages and headers repeat; optional `figure_width`; text may begin after the Keywords with no heading. v3/Final_Report_Short.docx was open in Word at the end and is stale (lacks Mark's two sentences); the root upload copy is current. Next: Mark reads the short version and uploads it.
