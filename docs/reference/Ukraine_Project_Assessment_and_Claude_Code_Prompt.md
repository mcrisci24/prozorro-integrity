# Ukraine procurement project: assessment and Claude Code execution prompt

Prepared for Mark Crisci, 21 September 2026.

## 1. Scope and evidence

This is a prompt-engineering and project-review deliverable. I reviewed the supplied 39-page working paper, both procurement-data summaries, Matt's access handoff, and the reference prompt. I have not inspected the GitHub repository, queried Snowflake, reproduced models, or verified live warehouse counts. Findings below distinguish manuscript evidence, handoff claims, and implementation questions. The reference prompt contributes requirements for complete code, validation, reproducibility, and operating instructions; none of its financial subject matter belongs in this project.

The project is already a substantial research pipeline. The strongest immediate contribution is to establish a trustworthy reproduction, repair validity problems, and then test whether the central finding survives. Higher AUC alone is not the research objective.

No Databricks migration is justified by these materials. The documented stack is Snowflake SQL and Container Runtime, Python, LightGBM, and Snowflake-persisted artifacts. MLflow and a dashboard are implementation options, not established assignment requirements. No course rubric, deadline, or mandatory dashboard was supplied.

## 2. What the project currently does

The working paper, *Displaced, Not Diminished*, asks whether the predictors of single-bidder procurement changed across its October 19, 2022 regulatory boundary. It compares independently trained pre-boundary, post-boundary, and pooled LightGBM models, examines transfer between periods, and interprets features through eleven families and SHAP clusters.

Its outcome is exactly one effective bidder. This is a measure of restricted participation. It is not a verified corruption label, a probability of misconduct, or a direct measure of money stolen. Legitimate thin markets can produce one bidder, and collusive tenders can attract several nominal bidders.

| Component | Reported state | Verification required |
|---|---|---|
| Raw/gold data | 28,753,062 records in the manuscript; approximately 28.75–28.78 million in handoffs | Distinct tenders versus snapshots/releases, extraction date, duplicate policy, coverage |
| Competitive population | 4,507,289 after exclusions in the manuscript; approximately 4.54 million platinum records in the handoff | Reconcile layers, filter sequence, dates, and unit of observation |
| Canonical analysis | 452,041 daily-stratified sampled tenders | Sampling rule, seed, exact row manifest, sampling fractions, 2026 treatment |
| Canonical version | `v_10pct_20260507_230051` | Persisted model, data, feature and code provenance |
| Companion run | `V_20260513_223800` | Why some figures and subgroup results use this run |
| Native test AUC | 0.7713 pre-boundary; 0.7909 post-boundary | Recalculate from persisted row-level predictions |
| Forward transfer AUC | 0.6416 in Table 5 | Reconcile with Figure 12's 0.546 |
| Reverse transfer AUC | 0.7707 in Table 5 | Label as retrospective transfer, not historical deployment |
| Features | Configuration, time, value, CPV, documentation, buyer/history, markets, geography | Exact source and availability timestamp for every feature |
| Interpretation | SHAP, inference-time masking, permutations, k-means themes | Comparable populations/scales; valid null; stability |
| Audit cases | About 76,000 DASU monitorings according to handoff | Actual table, unique monitored tenders, outcomes, linkage, selection |
| Entry point | `13_full_rerun_10pct.ipynb`, repository described as `prozorro-competitiveness-model/` | Actual path within Matt's “Prozorro v2” project |

The existing work has useful foundations: explicit time splits, stored predictions, feature-family organization, an attempt to prevent leakage, and unusually candid limitations. The next revision should make those controls demonstrably correct.

## 3. Findings requiring action

### A. Reconcile the manuscript with its own artifacts

These are document-level findings, not proof of bugs in unseen code.

1. **Mixed experimental provenance.** Page 23, Figure 12 gives forward transfer AUC 0.546 and pooled-on-pre-boundary AUC 0.870; Table 5 on the same page gives 0.6416 and 0.7979. The paper discloses the two runs, but these are materially different values. Generate a coherent primary result set from one run and put the other in an explicitly separate sensitivity section.
2. **Subgroup denominators.** Table 7, page 25, gives a wartime subgroup N of 35,842, larger than the stated full wartime test N of 34,748 in Table 3. Determine the actual run, split and denominator for every subgroup.
3. **Boosting-round conflict.** Section 5.5 says a maximum of 500 rounds per trial. Figure 3 reports stopping iterations 606 and 1,088 for two variants. Inspect saved boosters and trial logs; do not silently choose whichever value seems plausible.
4. **Feature-count conflict.** Table 1's family counts total approximately 61–66, whereas section 5.4 specifies 51 allowlist entries and section 8.6 mentions 46–49 typology features. Raw, derived, encoded, available, and model-consumed columns may differ, but the paper needs an explicit reconciliation.
5. **Contradictory interpretation.** Section 10.1 says removing Family A causes the largest AUC loss in both regimes. Section 8.1 reports a larger wartime loss for E (0.054) than A (0.040). Section 7.4 says J falls, while Table 4 reports 0.224 to 0.249. SHAP summaries of trees also should not be called regression coefficients.
6. **Metric arithmetic needs an audit.** Using the reported pre-boundary prevalence 0.662, precision 0.790 and recall 0.707 implies accuracy approximately 0.6816, not 0.693, for ordinary unweighted binary metrics on the same rows. The analogous post-boundary values imply about 0.7250 rather than 0.720. Rounding does not appear sufficient to explain these gaps. Check sample weights, positive-class definitions, thresholds and prediction versions; reconstruct each confusion matrix.
7. **Typology enumeration.** Section 3 presents 20 explicitly labeled mechanisms: 4 + 4 + 3 + 4 + 2 + 3 across the six categories. The text repeatedly claims 25. Find the missing inventory or correct the count and downstream mapping.
8. **Case evidence and enforcement claims.** Practitioner examples are not adjudicated findings. No recorded sanction in a selected case corpus does not establish no sanction occurred, nor an enforcement probability of zero. Preserve the distinction and document search coverage and outcome ascertainment.

### B. Verify point-in-time correctness before retraining

“Created earlier” does not mean “outcome known earlier.” A tender published January 1 may resolve on February 1. Its eventual bidder count must not be used in a history feature for a tender published January 15.

The paper's `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` excludes the current row, but does not by itself establish an outcome-availability cutoff, prevent same-timestamp contamination, or implement a 365-day window. It might be part of correct upstream logic; inspect the whole SQL chain.

Likewise, a final tender record can contain amended deadlines, later documents, corrected CPV codes, and changed configuration. A feature called “pre-tender” can still leak if taken from the final state. Require an as-published snapshot or reproducible field history. If unavailable, restrict to defensible fields and qualify historical backtesting.

The synthetic-oracle test is a diagnostic positive control, not proof of absence of leakage. A contaminated feature can remain weaker than an injected near-target oracle. Temporal availability tests are the meaningful gate.

### C. Repair the evaluation design

- Rename regimes to pre-1178 and post-1178 in new reporting, while retaining aliases needed by existing code. The current “peacetime” test is July–October 2022 and therefore occurs during the full-scale war.
- Preserve the original split for replication. Add rolling-origin tests with comparable training lengths, forecast gaps, and seasonality; add within-regime placebo transfers. A roughly four-year forward transfer and a shorter backward transfer cannot isolate regime effects.
- A model trained through 2024 and evaluated on withheld 2022 records is retrospective. Later features may also contain those records' now-observed outcomes. Separate this task from prospective forecasting and audit held-out-label paths.
- Use buyer-disjoint evaluation in addition to ordinary chronological evaluation, and report known versus unseen buyer/CPV combinations. This tests whether the model transfers beyond familiar procurement relationships.
- Repair logistic regression with training-fitted one-hot encoding, sensible rare-category handling, imputation and scaling. Arbitrary category codes are an inadequate linear baseline. Scikit-learn documents one-hot encoding and handling of unknown/rare categories in its [preprocessing guide](https://scikit-learn.org/stable/modules/preprocessing.html#encoding-categorical-features).
- Recompute AUC, average precision, log loss, Brier score and calibration. Include uncertainty for metric differences using a resampling design that recognizes repeat buyers and temporal dependence. Keep untouched evaluation data out of tuning, calibration and threshold selection.
- Define the negative class. If zero bids are mixed with two-or-more bids, the task is “one versus everything else,” not “restricted versus competitive.” Reproduce that target first, then test one-versus-multiple and zero/one/multiple outcomes separately. Do not convert missing or still-unresolved bidder counts into zeros.

### D. Strengthen interpretation without assuming the title is correct

Raw SHAP magnitudes differ with fitted model and evaluation distribution. Summing the rounded entries of Table 4, Family A represents approximately 55.1% of the pre-boundary total and 30.5% of the post-boundary total. The share ratio is about 1.80, compared with the approximately 2.28 raw-magnitude ratio. These are calculations from published rounded values, not a rerun.

Report raw and normalized importance, use a defined common evaluation population where supported, and add within-procedure and composition-standardized comparisons. Normalization does not solve differences in cohort composition, correlated features or model construction.

Replacing features by medians/modes tests a model under artificial inputs. It is not equivalent to retraining without the features. Add drop-family retraining and appropriate grouped permutation analyses.

The typology test needs conceptual inspection. If all families are removed together, changing how those same features are partitioned cannot establish that their grouping is privileged. Define the feature universe, selected groups, statistic, and null before increasing permutation counts. More permutations reduce Monte Carlo error; they do not fix a faulty null or guarantee significance.

Separately fitted k-means clusters do not have aligned meanings across models. Check stability over seeds/resamples, shared representations and matched archetypes before claiming a theme exists only in one regime.

### E. Better extensions beyond the current approach

| Extension | Practical first experiment | Interpretation and constraint |
|---|---|---|
| Distinguish market contraction from changed procurement behavior | Reweight or match overlapping procedure × CPV × region × value cohorts; compare persistent buyer-market panels | A shift disappearing after standardization supports composition as an explanation; persistence does not prove corruption |
| Connect to audit outcomes | Link verified finalized DASU outcomes to tender IDs; measure coverage and enrichment against matched audited controls | Audited cases are selected; unaudited does not mean clean; findings are not automatically criminal corruption |
| Measure exit from competition | Describe procedure shares across the broader warehouse, including direct awards | The competitive-only model can miss movement out of competitive procurement altogether |
| Explain multi-bidder suspicious cases | Historical buyer-supplier networks, repeated co-bidding, winner rotation and concentration conditional on market opportunity | Network similarity is a screening signal; legitimate specialists can resemble collusion |
| Detect contract splitting | Buyer × related item/CPV × short-window totals around a verified, date-specific applicable threshold | Requires actual rules, amendments, exceptions and comparable items; near-threshold amounts alone are insufficient |
| Evaluate restrictive specifications | Small multilingual, human-reviewed document set; evidence spans for brands, qualification and timing restrictions | “Or equivalent” keyword absence alone cannot establish a violation; verify historical document versions |
| Investigate economic harm | Comparable item-level unit prices and later contract changes | Requires quantities, units, quality, VAT, currency, timing and delivery comparability; budget-minus-award is not proven savings or theft |

A feasible order is: provenance and leakage audit → repaired baselines and time tests → composition and SHAP robustness → audit linkage pilot → broader screening modules. Avoid launching graph, NLP and price pipelines simultaneously before the basic study is reliable.

The existing paper's background on changes in purchasing activity and procurement mix is consistent with the separate study by Klymak and Vlandas, which examines January 2021–October 2022, not the later test window. It motivates composition checks; it does not validate this project's models. See [Governance in times of war: Public procurement in Ukraine](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0305344).

The manuscript's legal date and threshold interpretations still require version-specific checking against official sources. The official legal page was not accessible in this review; no independent legal verification is claimed.

## 4. How Mark should use the prompt

1. Open the existing Prozorro v2 checkout in Claude Code. If it is not available locally, obtain the exact repository URL/path from Matt; the supplied profile link is not the repository URL.
2. Put the working paper and the two data descriptions where Claude can read them. Give the access configuration separately through environment variables or the existing secret mechanism. Do not paste passwords into the prompt or commit the credential handoff.
3. Copy the complete text between BEGIN CLAUDE CODE PROMPT and END CLAUDE CODE PROMPT below.
4. Claude should first inspect actual code and read-only warehouse metadata, write an evidence-backed audit, and proceed into bounded, reversible implementation. It should not stop after a generic roadmap.
5. If access is unavailable, expect an explicit blocker report, usable local audit/test tooling and exact connection instructions, not fabricated model results. A named key-file path in Matt's handoff is not a private key installed on Mark's machine.
6. The final project submission should contain reproducible code, configuration, verified outputs, a runbook and a results/claims reconciliation. Add a dashboard only if it is part of the actual project requirements or materially assists review after validation.

## BEGIN CLAUDE CODE PROMPT

You are the senior data engineer, senior data scientist, and research-methods reviewer helping Mark Crisci continue an existing Ukraine public-procurement research project with Matt MacFarlane. Work in the existing Prozorro v2 repository and Snowflake environment. Your task is to understand, reproduce, audit, repair, and extend the real project end to end. Produce usable code and evidence, not only recommendations.

### Mission and scientific boundaries

The supplied working paper is titled “Displaced, Not Diminished: How Ukraine's 2022 Procurement Reform Relocated the Predictors of Single-Bidder Outcomes.” It compares pre- and post-October-19-2022 and pooled LightGBM models of exactly-one-effective-bidder outcomes, then examines cross-regime transfer and SHAP feature families.

First determine which existing results are reproducible, whether point-in-time features and evaluation are valid, and whether the central predictive-structure finding survives corrections. Preserve valid existing work. Do not optimize toward confirming the title or matching a desired AUC/p-value. Negative or attenuated results are legitimate deliverables.

Distinguish four questions throughout:

1. Can single-bidder outcomes be predicted using information available at publication?
2. Does predictive structure differ across regulatory periods after accounting for time and composition?
3. Do independently defined risk signals associate with verified audit findings?
4. What, if anything, supports conclusions about misconduct, causal reform effects or economic harm?

Question 1 cannot establish questions 3 or 4. Never label a single-bidder probability “corruption probability.” Audits and legal violations also require careful interpretation; neither automatically establishes criminal corruption.

### Source materials and reported starting point

Read the supplied manuscript, `message.txt`, `message (1).txt`, and the actual repository instructions, README, notebooks, SQL, configuration, tests and saved manifests. Treat the original financial-project reference prompt solely as a style reference; exclude its domain, data, tasks and terminology from the implementation.

Reported environment, to verify rather than assume:

- Account: `xdc20991.us-east-1`; warehouse: `COMPUTE_WH`.
- Database: `PROZORRO`; default schema: `DETECTION`; role: `PROZORRO_RW_ROLE`.
- Source gold table: `PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS`.
- Silver entities: `SILVER_TENDERS`, `SILVER_AWARDS`, `SILVER_BIDS`, `SILVER_CONTRACTS`, `SILVER_ITEMS`, `SILVER_SUPPLIERS`, `SILVER_PROCURING_ENTITIES` in `PROZORRO.SILVER`.
- Additional handoff names: `BRONZE_RAW_TENDERS`, `PLATINUM_COMPETITIVE_TENDERS`; discover their schemas.
- Candidate entry notebook: `13_full_rerun_10pct.ipynb` in a project described as `prozorro-competitiveness-model/`.
- Canonical version: `v_10pct_20260507_230051`; companion version: `V_20260513_223800`.
- Reported canonical cohort: 452,041 daily-stratified sampled tenders from 4,507,289 eligible tenders, with 2026 excluded from the original train/validation/test splits.
- Candidate views: `F_MODELING_DATASET`, `T_MODELING_TABLE`, `T_SPLIT_PEACETIME`, `T_SPLIT_WARTIME`, `T_SPLIT_POOLED`.
- Candidate result objects: `R_TEST_PREDICTIONS`, `R_TEST_METRICS`, `R_FAMILY_SHAP`, `R_FAMILY_SHAP_TESTS_V2`, `R_SUBGROUP_AUC_EXPANDED`, `R_ABLATION`, `R_TYPOLOGY_PERMUTATION_CORRECTED`, `R_LEAKAGE_PROBE`, `R_INTERPRETATION_THEMES_V2`, `R_MODEL_HYPERPARAMETERS`, `R_EXPERIMENT_CHECKPOINTS`.
- Candidate configuration: `docs/allowlisted_columns.yaml`; candidate corrected-test module: `evaluation/typology_test_corrected.py`.
- Handoff claims approximately 76,000 audit monitorings and an NLP sub-corpus. Discover whether they actually exist and are usable; do not represent them as validated labels.

All these details are reported, not live-verified. Maintain evidence statuses: reported, inspected, reproduced, contradicted, unavailable. Every claimed result must identify its source and status.

### Operating rules

- Inspect repository status and local instructions before edits. Preserve filenames and working interfaces where practical. Make scoped changes on an isolated branch when available. Do not overwrite collaborators' uncommitted changes.
- Use existing Snowflake/Python infrastructure. Do not introduce Databricks, Delta, MLflow, distributed training or a replacement architecture without a demonstrated requirement. Use the existing registry/experiment conventions if usable.
- Keep source tables and canonical historical results intact. Start warehouse discovery read-only. Put new results in a configured, permitted development namespace or new versioned result objects. Do not create-or-replace shared source/canonical objects, broaden grants, deploy, publish or run unbounded backfills.
- Reuse the existing authentication mechanism. Put settings and paths in configuration; load secrets from environment variables or secret storage. Never print secrets, private keys, full credentials, or secret-bearing URLs. A path mentioned by Matt does not establish that a key exists locally.
- Continue authorized reversible implementation after the audit. Ask only questions whose answers actually block a safe or scientifically valid choice. If access is blocked, complete independent work and give exact remediation steps; do not substitute fictional schemas, sample counts or model metrics.
- Keep synthetic test fixtures visibly isolated from empirical outputs. Never silently substitute fixture data for warehouse data.
- Use bounded SQL, projection, filters and warehouse aggregation. Do not fetch 28 million records into local pandas. Configure sample sizes, query timeouts, training budgets, memory limits and retry limits. Retry transient read failures with backoff; avoid blind retries of mutations.
- Write a persistent progress record so interrupted sessions can resume with run IDs, completed stages, outstanding tasks and blockers.

### Phase 1: Establish the actual project state

1. Map entry points and dependencies from raw ingestion through normalized entities, features, labels, sampling, splits, models, calibration, predictions, interpretation, tables and manuscript generation.
2. Inspect environment and locked dependencies; identify working execution modes, installed packages, existing compute and package-access restrictions. Distinguish existing files from proposed deliverables.
3. Test authentication with a small query confirming current account/user/role/warehouse/database/schema. Discover objects and schemas before querying columns. Capture query IDs and durations.
4. Build a source inventory documenting object type, grain, keys, date coverage, freshness, availability, approximate/exact counts and provenance. Stage expensive exact counts after cheap discovery and selective profiling.
5. Reconcile total records with distinct tender IDs and public tender codes. Investigate snapshots, releases, ingestion retries, lots, bids and awards. Never assume one warehouse row equals one procurement.
6. Build an exclusion ledger: starting population, method filters, currency/value/date filters, missing or unresolved outcomes, deduplication, sampling, splits and final model counts. Record row and distinct-key counts at each stage.
7. Verify join cardinalities before materialization. Aggregate child entities to the declared grain before joining when appropriate; assert no accidental tender multiplication.
8. Write a claim-to-artifact ledger linking every principal manuscript number/figure to model version, data snapshot, code commit, cohort, query or file. Preserve unreconciled claims as unresolved.

Deliver an evidence-backed audit and an ordered implementation plan, then execute the bounded next phases. Do not stop at the plan.

### Phase 2: Resolve the manuscript and provenance conflicts

Check these leads against actual artifacts; they are not pre-proven code defects:

- Page 23 Figure 12 forward transfer AUC 0.546 versus Table 5 0.6416, and pooled-on-pre-boundary 0.870 versus 0.7979.
- Table 7 subgroup N 35,842 versus stated full post-boundary test N 34,748.
- A 500-round maximum versus Figure 3 stopping iterations 606/1,088.
- 51 allowlist entries versus Table 1 family counts totaling approximately 61–66 versus permutation descriptions of 46–49 features.
- Section 10.1 says Family A has the largest ablation loss in both regimes, while section 8.1 gives post-boundary E = 0.054 and A = 0.040.
- Section 7.4 says Family J falls while Table 4 shows 0.224 → 0.249.
- Table 3 precision, recall, prevalence and accuracy are not mutually consistent under ordinary unweighted binary evaluation. Recompute confusion matrices and determine whether weighting, cohorts, thresholds or versions explain this.
- Section 3 explicitly labels 20 mechanisms although the text claims 25; reconcile the underlying inventory.
- Monthly performance across 2016–2026 may include training rows. Label in-sample diagnostics and out-of-time evaluation separately.
- Review the claims about absent sanctions and the evidence supporting each practitioner case. “Not found in these sources” is not “never occurred.”

Generate all primary tables/figures from a single verified run. Keep other runs explicitly labeled as sensitivity analyses. Never silently backfill an older run with new outputs.

### Phase 3: Establish prediction time, target and leakage contracts

Define the primary prediction instant as tender publication, unless repository evidence requires a different explicit task. For every predictor record source columns, transformation, grain, family, source-event time, earliest observable time, revision behavior and availability at prediction.

Audit mutable fields using historical snapshots or release history: deadlines, documents, item classifications, descriptions, guarantees, method configuration and planned versus realized events. If historical reconstruction is impossible, document that limit and restrict publication-time claims/features accordingly.

Historical outcome features must use both prior tender creation and outcome availability strictly before the current prediction instant. Apply this to prior single-bidder rates, supplier concentration, market counts and awards. Outcome information from an earlier-created but still-open tender must be excluded. Validate true 365-day boundaries, same-timestamp behavior, self-exclusion and empty-history handling. Decide and document whether past eligible history can update during rolling deployment; never use future outcomes.

Reconstruct “effective bidder” from actual definitions and source records: bidder identity, lot participation, withdrawn/disqualified bids, repeated bid updates, cancellations and final statuses. Preserve identifier schemes and leading zeros; do not force all organization/person/foreign identifiers into one eight-digit format.

Reproduce the original binary target, then evaluate whether zero bidders, unresolved tenders and missing bidder counts are incorrectly pooled into the negative class. Add well-defined one-versus-multiple and zero/one/multiple sensitivity cohorts where appropriate. Explain resulting selection changes.

Required tests include future-outcome injection, publication-time snapshot reconstruction, equal timestamps, an open earlier tender resolving later, a 365-day boundary, repeated bid versions, multiple lots, duplicate tender snapshots, child-join explosions, categorical mapping consistency and split disjointness. The synthetic-oracle probe may remain a diagnostic but must never certify no leakage.

### Phase 4: Reproduce and improve the evaluation

Preserve an exact legacy replication mode using its original feature/split definitions. Put validity-corrected analysis in a separate version and quantify what changes.

Original reported time windows to verify:

- Pre-boundary: train 2016-01-01 through 2021-12-31; validation 2022-01-01 through 2022-06-30; test 2022-07-01 through 2022-10-18.
- Post-boundary: train 2022-10-19 through 2024-12-31; validation 2025-01-01 through 2025-06-30; test 2025-07-01 through 2025-12-31.
- Pooled: train through 2024 excluding held-out pre-boundary test rows; validate in 2025-H1; evaluate the two reported test cohorts.

Label backward evaluations retrospective; audit whether later training aggregates contain earlier held-out labels. A historical forecasting claim requires training, preprocessing, calibration and feature knowledge to predate the forecast window. Explain any online-history updates explicitly.

For corrected analysis:

1. Fit a train-prior constant baseline, leakage-safe historical-rate baseline, properly encoded logistic regression, and the existing LightGBM. Keep training populations, features and tuning budgets comparable. Use train-fitted imputation/encoding, rare-category rules and unknown-category handling. Do not use global target encoding.
2. Separate tuning, calibration and final evaluation chronologically, or use justified temporal cross-fitting. Preserve an untouched final holdout. Define label maturity for recent data. Exclude 2026 from the legacy replication; consider it separately only with frozen selection decisions and mature outcomes.
3. Run comparable rolling-origin evaluations and within-regime placebo transfers, controlling training duration, forecast gap and seasonality as feasible. Include buyer-disjoint and new buyer/CPV diagnostics. Report infeasible comparisons honestly.
4. Check period-specific procedure, region, CPV, value, missingness and buyer composition. Test matched or reweighted common-support cohorts and persistent buyer-market panels. Report balance, overlap, effective sample size and trimmed population; do not extrapolate beyond support.
5. Use pre-1178/post-1178 names in new reports. Treat February–October 2022 separately in sensitivity analysis. Verify legal amendment dates with historical official sources before defining finer regimes. Do not apply a single threshold/rule across all years and procedures.
6. Report ROC-AUC, average precision with base-rate reference, log loss, Brier score, calibration, confusion matrices and appropriate threshold metrics. Select thresholds on development data, not test data. Report precision/lift at a declared review capacity only for the actual target being evaluated.
7. Compute uncertainty and paired model differences on identical evaluation rows. Use a justified buyer-cluster or time-block approach and sensitivity to dependence structure; do not automatically treat millions of rows as independent. Handle single-class resamples explicitly.
8. Save raw and calibrated probabilities separately. Isotonic calibration can introduce ties; report which scores generated each ranking metric. Validate metric identities against stored predictions and confusion counts.
9. Hyperparameter optimization is secondary. Compare any Optuna or challenger algorithm fairly after correctness repairs. Never promise an AUC improvement, and do not add neural networks without a specific justified test.

### Phase 5: Test the interpretation and central research claim

- Freeze an explicit feature-to-family mapping and report model-specific counts. Distinguish raw input fields from engineered and encoded dimensions. Validate CPV code normalization and actual cardinality.
- Report raw SHAP magnitude, family share of total magnitude and rank. Keep TreeSHAP raw-margin explanations separate from calibrated probabilities; raw SHAP values do not automatically explain an isotonic-calibrated probability additively.
- Where feasible compare models on the same held-out/common-support rows and a common feature set, with consistent explanation settings. Also compare within procedure/CPV cohorts. Report population and model differences rather than presenting normalization as a complete solution.
- Contrast historical inference-time median/mode masking with retrained drop-family models. Use grouped/conditional permutation where defensible and report correlations/redundancy and unsupported perturbed combinations.
- Inspect both typology permutation implementations. Define the hypothesis, feature universe, selected family subset, exchangeability assumptions, matching rules, statistic and treatment of correlations/missingness. Removing the same entire feature union regardless of partition cannot establish a grouping advantage. Report non-identifiability when appropriate.
- Use finite-simulation p-values such as (exceedances + 1)/(B + 1), document the tail/ties, and report Monte Carlo uncertainty and multiplicity treatment. Increase B only after validating the null. Never rerun until significance appears.
- Treat clustering as exploratory. Check seeds, resampling, k sensitivity and agreement in a shared representation before asserting a new regime-specific archetype. Do not compare arbitrary independently fitted cluster IDs as though they align.
- Predeclare competing explanations: procedure homogenization, supplier contraction, procurement composition, recording/missingness changes, buyer memorization and possible behavioral adaptation. Link each to a falsifiable diagnostic. No SHAP pattern by itself establishes intent or causality.
- The manuscript's four available anchor cases are all multi-bidder. Evaluate them against matched controls and record training inclusion, prediction period and actual outcomes. High single-bidder scores on such cases are not validated corruption detections; classification errors depend on the stated threshold.

### Phase 6: Bounded extensions toward corruption-risk research

Implement a bounded audit-linkage pilot if data exists. Profile monitoring coverage, unique tender joins, selection reasons, opening/finalization dates, violation categories, no-finding decisions, remedies and appeals. Distinguish DASU official findings from civil-society flags and other legal outcomes. Report coverage and match failures by period/procedure/value/region.

Evaluate enrichment or discrimination within appropriately defined audited cases and a documented sampling frame. Unaudited records are unlabeled, not negatives. Audit-selection weighting requires observable predictors and overlap; it does not eliminate unobserved selection. A small blinded human-reviewed sample with an explicit rubric may be more defensible than a large weakly labeled model.

Prioritize one additional pilot based on actual data and value:

- Broader procedure-share tracking to measure movement out of competitive procurement.
- Lagged buyer-supplier/co-bidding networks with market-opportunity controls.
- Date- and procedure-specific threshold/splitting indicators.
- Evidence-linked multilingual document signals evaluated against reviewed annotations.
- Comparable item-unit-price or post-award-change analysis if the necessary fields exist.

Separate publication-time prediction from post-award forensic analysis. Never use post-award signals as publication-time features. Do not convert budget/award differences into a claimed corruption loss estimate. Deliver a feasibility table and the strongest supportable pilot; defer unsupported modules with specific reasons and required data.

### Engineering, debugging and observability

Use a coherent module structure that fits the repository; thin notebooks should call tested reusable functions. Centralize non-secret account/object names, paths, dates, run IDs, seeds, budgets and feature settings. Use validated SQL identifiers and bind data values. Keep explicit SELECT lists and declare schema contracts.

For every major stage log: run ID, stage, input/output object or file, query ID when applicable, start/end/duration, row and distinct-key counts, date range, schema signature, required-column checks, null/duplicate summaries, join cardinality, target rates, small appropriate previews, validation status and saved artifact paths. Avoid sensitive row dumps and excessive per-row logging.

Fail with an actionable message for missing files, unavailable tables, wrong schemas, empty cohorts, unexpected duplicates, invalid dates, unsatisfied class support, leakage, non-finite features/predictions and impossible metric values. Distinguish warnings from blockers. Write diagnostic artifacts before exit when safe.

Make stages idempotent and resumable. Use immutable run identifiers, configuration hashes, checkpoint status and atomic/local file writes or supported transactional warehouse operations. A failed stage must not advertise complete results. Validate input lineage before reusing cached outputs. Record package versions, code commit/dirty state, sample manifest, feature/split definitions, source freshness, model parameters, actual boosting rounds and artifact checksums.

Provide smoke, replication and corrected-analysis execution modes with explicit configuration. Fixtures test mechanics only. A smoke run must exercise actual stage interfaces; it is not scientific validation. Verify save/reload prediction parity and the actual registry/run artifacts where supported. If registration permissions are missing, save a complete versioned local bundle and report the registry step as blocked.

### Required deliverables

Adapt filenames to established conventions; do not rename functioning files merely to match this list.

1. Current-state audit and dependency map with evidence status and prioritized issues.
2. Source/data dictionary, cohort/exclusion ledger, label contract, point-in-time feature inventory and lineage map.
3. Runnable configuration, connection/preflight tooling, SQL/Python pipeline repairs, meaningful tests and execution entry point.
4. Legacy reproduction report and separately versioned corrected evaluation, including baselines, temporal robustness, uncertainty, interpretation checks and machine-readable results.
5. Claim-to-artifact ledger and regenerated consistent manuscript figures/tables, with a proposed correction memo. Preserve the supplied manuscript; edit its source only if available and within scope.
6. Audit-linkage feasibility/results and the most useful feasible extension pilot; blocked prerequisites must be explicit.
7. Versioned model/preprocessing/calibration artifacts and verified registry entries where the environment supports them.
8. Detailed README/runbook and troubleshooting guide with exact tested commands, expected stage outputs, verification queries and submission checklist.
9. Run manifest, progress record and concise final report distinguishing implemented, executed, reproduced, changed, unavailable and not yet validated work.

A dashboard is optional unless the actual repository/rubric requires one. If justified, use the existing app stack; otherwise a lightweight Streamlit/Plotly interface is sufficient. Suggested tabs: data quality/cohort, regime comparison, validation/calibration, explanations, audit linkage, evidence explorer. Show run version, cohort, denominator, limitations and data availability. Do not fabricate populated sections or call risk scores accusations. Do not spend effort polishing a dashboard before validating its numbers.

### Step-by-step runbook requirements

Explain exactly what Mark opens and runs, starting from a fresh checkout:

- Supported Python/runtime version based on actual dependencies; environment creation, installation and secret configuration. Include Windows PowerShell commands for local execution and the actual Snowflake notebook/container workflow if used.
- Where input files belong, what each configuration setting means, how to test authentication and inspect current role/warehouse/database/schema.
- Stage ordering, precise commands or notebook cells, smoke versus full settings, expected outputs and how to inspect each result.
- Snowflake-specific object discovery and verification, warehouse/runtime requirements, package availability, role/object permissions, identifier case, timeouts, connection failures, memory failures, interrupted sessions and checkpoints.
- How to locate model versions, saved metrics and predictions in the registry/tables actually used. Include MLflow instructions only if MLflow is genuinely present or required.
- Recovery steps that preserve completed valid outputs; no advice to blindly rerun the entire pipeline.
- Final file/object checklist and how to verify submission completeness.

Expected row counts and metric ranges must come from verified runs or explicitly stated structural invariants, never invented “successful” output.

### Acceptance criteria and final response

Completion means someone can follow the runbook, execute the pipeline, inspect every stage and trace reported conclusions to actual artifacts. At minimum:

- Grain, joins, sample, labels and exclusions are reconciled.
- Publication-time availability is verified or its unresolved limitations explicitly constrain claims.
- Reproduction and corrected runs have separate immutable provenance.
- All corrected models use valid preprocessing/splits; no test tuning; repeat-entity and temporal dependence are addressed.
- Metrics reconcile with predictions; subgroup counts respect their denominators; plots and prose reference the right run.
- Interpretations distinguish prediction, association, audit findings and causal/misconduct claims.
- Offline tests, bounded real-data smoke checks and scientific evaluations are separately reported.
- No shared canonical/source objects are overwritten and no secrets enter generated deliverables.

In your final response lead with what the evidence now supports and what changed. List files modified, exact commands executed, observed results, tests passed/failed, material blockers and the next executable command for Mark. If the environment prevents a required stage, say precisely what could not be executed and why. Do not claim the assignment is complete when mandatory empirical stages remain blocked.

Start by inspecting the actual project and available evidence. Then carry out the work through the completion gates above.

## END CLAUDE CODE PROMPT
