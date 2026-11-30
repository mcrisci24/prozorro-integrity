# CLAUDE.md — Prozorro procurement-corruption project

Drop this at the repo root. Claude Code loads it automatically every session, so the invariant rules
below never need re-pasting. Per-session, paste only the §0 header + the phase you want from
`CLAUDE_CODE_PROMPT_ukraine_corruption.md`.

## What this project is

A research pipeline over Ukraine's Prozorro public-procurement data (OCDS, 2015–2026, ~28.7M tender
events) materialized in Snowflake. Existing work: three LightGBM models of **single-bidder outcomes**
split at the 19 Oct 2022 Resolution 1178 boundary, written up as *Displaced, Not Diminished*
(MacFarlane, Romanova & Yeh). New direction: **corruption risk in defense/military procurement**.
Second engineer joining an in-flight project. Correctness before expansion.

## Hard rules

1. **Never call a model output a corruption probability.** Single-bidder = restricted participation.
   A DASU audit finding = detected irregularity, not conviction. Unaudited ≠ clean — unaudited
   records are **unlabeled, not negative**. Budget-minus-award is neither savings nor theft.
2. **Tag every claim** `reported` / `inspected` / `reproduced` / `contradicted` / `unavailable`.
   Never present `reported` as `reproduced`. **Never invent a row count, schema, metric, or sample
   size.** If you can't query it, write `unavailable` and say what would unblock it.
3. **Defense cohorts are a selected sample.** Ukraine redacts some contracting processes for
   national-security reasons during the war; the most corrupt spending is disproportionately the
   unpublished part. Quantify the gap or state every defense result as conditional.
4. **Credentials were shared over chat and are compromised by disclosure.** Env vars or
   `~/.snowflake/connections.toml` only. Never hardcode, echo, log, commit, or embed in a notebook,
   test, docstring, or deliverable. Report any credential found committed in the repo immediately.
5. **Warehouse is read-only by default.** No `CREATE OR REPLACE` on shared/canonical objects, no
   grant changes, no unbounded backfills, no deploys. New results → versioned dev namespace.
6. **Never pull bulk rows locally.** Aggregate in-warehouse, explicit column lists, filter early,
   cap results, set timeouts, log query ID + duration for every query.
7. **No new infrastructure** — no Databricks, Delta, Spark, MLflow, feature store, orchestrator, or
   neural networks — without a demonstrated requirement and explicit approval. Adding infra is not
   progress. But do recommend it where you believe it helps.
8. Personal data beyond public EDRPOU identifiers is more than acceptable. Do it where you need to. Find names individual procurement officers where ever you can.

## Where user-facing work goes (standing instruction from Mark)

All user-facing changes go in the signed-in Integrity Console under `platform/apps/web` unless Mark explicitly
requests Streamlit. A feature is complete when Mark can reach it through the navigation at localhost:3000.

## Stack

Snowflake SQL + Container Runtime · Python · LightGBM · SHAP · artifacts in `PROZORRO.DETECTION`.
Layers: `BRONZE_RAW_TENDERS` → `PROZORRO.SILVER.SILVER_*` → `GOLD_FEATURE_ENRICHED_TENDERS` →
`PLATINUM_COMPETITIVE_TENDERS` → `F_MODELING_DATASET` / `T_MODELING_TABLE` / `T_SPLIT_*` → `R_*`
result registers. Canonical run `v_10pct_20260507_230051`; companion `V_20260513_223800`.
Entry notebook `13_full_rerun_10pct.ipynb`. Config `docs/allowlisted_columns.yaml`.
Public source for verification: `https://public-api.prozorro.gov.ua/api/2.5` (`opt_schema=ocds`),
modification-date-sorted feed with `next_page` for incremental sync. Hundreds of GB in full — use it
for targeted point-in-time verification, not re-ingestion.

## Local environment

Windows + PowerShell + PyCharm + venv. All commands must run in PowerShell; all paths Windows-safe.
Known hazards: `pyarrow`/`snowflake-connector-python` version conflicts · `fetch_pandas_all()` memory
blowups · LightGBM `num_threads` vs Windows process spawning · joblib/pickle failure from lambdas in
`FunctionTransformer` · scikit-learn `n_jobs>1` pathologically slow on Windows.

## Session protocol

- **First action, every session:** read `docs/PROJECT_STATE.md` (create if absent). It holds current
  phase, completed gates, run IDs, open questions, blockers, evidence ledger, and the exact next
  command. Update it at every gate and before stopping for any reason. Write for a cold resume.
- **Findings go to disk as you find them**, in `docs/audit/`. Never hold an important finding only in
  conversation.
- Maintain an explicit todo list; one task in progress; complete only when the artifact exists.
- Use parallel read-only subagents for broad repo sweeps; return conclusions, not file dumps. All
  reasoning and edits happen in the main thread.
- Prefer `grep`/`DESCRIBE`/a summary script over reading whole notebooks or schema dumps into context.
- **Gates, not vibes.** Don't start phase N+1 until phase N's gate artifact exists. Stop at each gate
  and report: finding, what it changes, next command.
- Between gates, keep going — don't ask permission for reversible in-scope work. Batch genuinely
  blocking questions.
- Branch, don't overwrite Matt's uncommitted work. Preserve filenames and public interfaces. Small
  commits at each gate.
- If blocked: do all warehouse-free work (static audit, offline tests, manuscript arithmetic,
  runbook), then give exact remediation. **Never substitute fixture data for warehouse data**; keep
  fixtures visibly isolated.

## Engineering standards

Thin notebooks over tested importable functions · centralized non-secret config · explicit `SELECT`
lists and bound parameters · per-stage logging (run ID, query ID, duration, row + distinct-key counts,
date range, schema signature, nulls/dupes, join cardinality, target rate, artifact path) · verify join
cardinality before materializing · maintain the exclusion ledger (28,753,062 → 4,507,289 → 452,041)
with counts at every step · fail loudly and actionably · idempotent resumable stages with immutable
run IDs and config hashes · record package versions, commit + dirty state, seeds, split definitions,
**actual** boosting rounds, artifact checksums · three modes: `smoke` / `replicate` / `corrected`.

## Reporting style

Lead with what the evidence supports and what changed — not a narration of activity. Then: files
modified, commands executed, observed results, tests passed/failed, blockers, single next command.
Never report complete while mandatory empirical stages are blocked. Negative results, demonstrated
leaks, and infeasibility proofs are first-class deliverables.
