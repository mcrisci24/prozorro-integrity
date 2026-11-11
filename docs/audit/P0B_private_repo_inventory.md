# P0-B — private repository inventory

**Date:** 2026-09-22 · **Repo:** `matthewrobertmac/Prozorro-Research-Project` (private, access by
invitation), cloned to `Prozorro-Research-Project/`. 8 commits, ~1 GB, 2,417 files.

---

## 1. Credential scan: CLEAN. `reproduced`.

- No hardcoded `password|secret|api_key|private_key|token` assignments in any tracked text file.
- Full-history scan across all 8 commits: nothing.
- No `.env`, `.p8`, `.pem`, `.key`, `connections.toml`, or credential-named file has ever been
  committed.
- No `.ipynb` files exist in this repo, so the notebook-output leak path does not apply.

Nothing to report to Matt on this front.

## 2. This is nine research modules, not one project.

The root `README.md` opens with its own disclaimer: *"This README was AI-generated. Not all runs
documented here are useful. V2 is believed to be the latest run of the main Prozorro predictors
paper (Paper 1)."* Treat its contents as `reported`, not authoritative.

| Module | What it is |
|---|---|
| V1 | Cloud-scale bid-suppression detection; XGBoost + NN on ~1M lots |
| `Prozorro_V2/` | Competitiveness inference — what Matt calls the most current work |
| `Prozorro_V3/` | Methodological critique and macro-economic context |
| `Prozorro_V4/` | 100 insights, XGBoost interpretability |
| `prozorro-v6_50Charts/` | 50-chart research platform; parquet datasets, 4 model families, MLflow runs |
| `gnn_v2_clean/` | Graph neural network for coordinated-bidding detection |
| `prozorro prototype language/` | **NLP corruption screening — see §5** |
| `prozorro_foreign_vs_domestic/` | Wartime supplier analysis |
| `Dozorro_Monitorings_Analysis_2026/` | "The Vanishing Violation" — auditor free-text mining |

## 3. IMPORTANT — the manuscript's code is not in this repository.

Searched the full tree for the constants that identify the *Displaced, Not Diminished* pipeline:

- `allowlisted_columns.yaml` — **absent**. The only YAMLs are `gnn_v2_clean/config.yaml` and
  `prozorro-v6_50Charts/config/{base,features,models}.yaml`.
- `13_full_rerun_10pct.ipynb` — **absent**. There are no `.ipynb` files at all.
- `REGIME_BOUNDARY`, `2022-10-12`, `2022-10-19`, `SIGNAL_IS_SINGLE_BIDDER` — matched only in four
  tangential files, none of which is a training pipeline.
- The canonical run `v_10pct_20260507_230051` and its metrics register — **absent**.

**Conclusion.** The code behind the manuscript lives in neither repository. The public repo's
`platinum-v2`/`platinum-v3` reproduces Figures 7 and 12 exactly
(`P1a_artifact_reconciliation.md` §1–2) but is a separate lineage. The most likely home for the
canonical pipeline is **Snowflake itself** — a Snowflake notebook under Container Runtime, which is
stored in the warehouse and not in git. That is consistent with the documented stack and would
explain why an entry "notebook" exists with no `.ipynb` anywhere on disk.

This is now the top ask for Matt, and it is more specific than "send the repo."

## 4. `Prozorro_V2` is not the regime-boundary study.

`Prozorro_V2/Prozorro_V2_trainer.py` (920 lines):

```python
train_mask = lot_agg['lot_announce_date'] <  '2018-01-01'
test_mask  = lot_agg['lot_announce_date'] >= '2019-01-01'
```

Lot-level aggregation, a pre-2018 training window and a post-2019 test window. **There is no 2022
regime boundary in it.** Matt's statement that V2 is the most current work is accurate for *his*
competitiveness-inference line; it is not the code behind the paper under review.

Worth noting as a positive: the full 2018 calendar year is excluded, which is a deliberate forecast
gap / embargo between train and test. That is better practice than the regime-boundary pipeline's
adjacent splits, and it is the design the rolling-origin work in P3 should borrow.

## 5. The NLP direction is already substantially built.

`prozorro prototype language/` is not a sketch. It contains:

- `document_fetcher.py`, `document_extractor.py`, `data_loader.py`, `nlp_screens.py`,
  `run_nlp_prototype.py`, `run_v2_pipeline.py`, `run_phase3_scaled.py`, `audit_analysis.py`
- **1,558 real tender documents** (`.doc`/`.docx`) cached in `data_cache/documents/`
- Two output generations, including `paper_v2.md`, a regression table, an I.b ablation, a manual
  audit sample, a citation verification log, a document manifest, and six figures

**Five screens, aligned to the Romanova typology:**

| Screen | Typology | Detects |
|---|---|---|
| I.b | Missing «або еквівалент» | Brand names without the required equivalence qualifier |
| I.c / V.b | Vagueness and subjectivity | Modal markers, subjective adjectives, absent measurements |
| II.b | Excessive documentation | Privacy-invasive demands (staff lists, equipment inventories) |
| II.d | Late amendments | Document changes within 24h of the submission deadline |
| VI.a | CPV mismatch | Semantic distance between CPV code and actual description |

### 5a. Three of the five screens are miscalibrated. `reproduced` from `outputs/run_summary.json`.

Over 7,000 tenders:

| Screen | Non-zero fraction | Assessment |
|---|---|---|
| `missing_equivalent_score` | 20.6% | Usable distribution |
| `vagueness_score` | **97.9%** | Fires on almost everything — no discriminative power as specified |
| `excessive_docs_score` | **0.07%** | Effectively never fires |
| `late_amendment_score` | **0.01%** | Effectively never fires |

A screen that flags 98% of tenders and two that flag under 0.1% contribute nothing to a composite
risk score. Any aggregate built from all five is, in practice, screen I.b plus noise. **This is the
highest-value, lowest-cost repair available in the NLP line** and it does not need new data.

### 5b. Document coverage is the binding constraint.

From `outputs_v2/doc_extraction_report.json`:

    total documents attempted   2,104
    extracted successfully      1,837
    failed                        105
    needs OCR                     162
    characters extracted  137,618,538
    tenders with text             781
    tenders in sample           2,905

**Only 26.9% of sampled tenders have extracted document text.** Scaling that is the real engineering
problem, and 162 scanned documents already need OCR — the cost class flagged in
`CLAUDE_CODE_PROMPT` §6/P5-NLP is confirmed, not hypothetical.

### 5c. Descriptions do exist in the source JSON.

`outputs/run_summary.json`: of 7,000 tenders loaded, **4,101 (58.6%) have a description** and 6,759
have documents. So description text is retrievable from the raw payloads even if it was not
persisted into GOLD. This partially answers the §7 question in `P0_environment_preflight.md`.

## 6. The raw JSON is in Google Cloud Storage, not (only) AWS.

`prozorro prototype language/README.md`:

> Tender JSON records from `gs://dozorro-data-gcs/prozorro-tenders/` (Prozorro public API, OCDS
> format). Data spans 2015–2026 with 12.3M+ records synced as of August 2026.

Matt reported the raw JSON sits in an **unpaid AWS account** and suggested re-scraping. The NLP
module reads from **GCS**. Either there are two copies, or the cloud was misremembered.

**This materially changes the urgency and the recommendation.** Before paying an AWS bill or
starting a scrape, check whether `gs://dozorro-data-gcs/prozorro-tenders/` is alive and billable.
If it is, the corpus is already accessible and no backfill is needed at all.

## 7. MLflow and neural networks are already in the stack.

`prozorro-v6_50Charts/artifacts/mlruns/` contains live MLflow run metadata, and
`Prozorro_NN_trainer.py` / `Prozorro_NN_GCP_deploy.py` are neural pipelines.

`CLAUDE.md` rule 7 forbids *introducing* MLflow or neural networks. Both predate this work. The rule
still holds prospectively — do not extend them — but any statement that this project has no MLflow
or no NN is factually wrong, and the rule should be read as "do not add more," not "none exists."

## 8. Revised asks for Matt

1. **Where is the pipeline that produced *Displaced, Not Diminished*?** Specifically
   `13_full_rerun_10pct.ipynb`, `allowlisted_columns.yaml`, and the register for run
   `v_10pct_20260507_230051`. If it is a Snowflake notebook, say so — the read-only role plus
   Snowsight access is then all that is needed.
2. **Is `gs://dozorro-data-gcs/` still live?** This supersedes the AWS question if so.
3. Does `platinum_pipeline_v2.ipynb` (public repo) use the same splits as `run_pipeline.py`? Still
   unanswered and still determines the blast radius of the pooled train/test overlap.
4. Is `SILVER` missing from the grant on purpose?

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
