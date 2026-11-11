# P1a — manuscript reconciliation against stored artifacts

**Date:** 2026-09-21 · **Status:** partial P1 gate. The claim-to-artifact ledger is not complete;
what follows are the conflicts that stored artifacts now resolve.

**Artifact source.** `github.com/matthewrobertmac/prozorro-Distributed-Data` (public, 9 commits,
cloned 2026-09-21). This is **not** the repository Matt linked as the project repo
(`Prozorro-Research-Project`, which returns 404 — private or misnamed). It is a related public repo
containing an earlier paper draft, a dashboard, pipeline code, and — critically — three
`metrics.csv` result registers.

**Credential scan (mandatory, `CLAUDE.md` rule 4): clean.** All Snowflake credential references in
`snowflake_inference.py`, `live_dashboard/backend/main.py`, `prozorro-dozorro/*.py` and the
`platinum-v3*` pipelines go through `os.getenv`. A history scan across all 9 commits for hardcoded
`password|secret|token|api_key` assignments returned nothing. `.gitignore` opens with a secrets
section. Nothing to report.

---

## 1. RESOLVED — Figure 7's population is the companion run. `reproduced`.

The open question was which population produced Figure 7's confusion matrices, since they sum to
N=10,042 (peacetime) and N=54,858 (wartime), matching neither the stated test N of 29,387/34,748 nor
the 15,000-row SHAP sample.

**Answer: run `V_20260513_223800`, stored in `platinum-v2/metrics.csv`.**

All sixteen cells of all four panels reconstruct exactly from that file's `n`, `base_rate`,
`precision`, `recall`:

| Panel | TN fig / artifact | FP | FN | TP |
|---|---|---|---|---|
| peacetime to test | 2,442 / 2,442 | 953 / 953 | 2,178 / 2,178 | 4,469 / 4,469 |
| wartime to test | 13,819 / 13,819 | 7,608 / 7,608 | 8,431 / 8,431 | 25,000 / 25,000 |
| pooled to test peacetime | 2,096 / 2,096 | 1,299 / 1,299 | 762 / 762 | 5,885 / 5,885 |
| pooled to test wartime | 13,133 / 13,133 | 8,294 / 8,294 | 8,079 / 8,079 | 25,352 / 25,352 |

Exact to the unit on every cell. Script: `scratchpad/fig7.py`.

## 2. RESOLVED — Figure 12 is the same companion run; Table 5 is not. `reproduced`.

All six AUCs in Figure 12 match `platinum-v2/metrics.csv` to three decimals:

| Cell | Figure 12 | Artifact | Table 5 (different run) |
|---|---|---|---|
| peacetime on peacetime | 0.783 | 0.7827541985 | 0.7713 |
| peacetime on wartime | **0.546** | 0.5464812136 | **0.6416** |
| wartime on wartime | 0.772 | 0.7722205831 | 0.7909 |
| wartime on peacetime | 0.771 | 0.7709304451 | 0.7707 |
| pooled on peacetime | **0.870** | 0.8704169199 | **0.7979** |
| pooled on wartime | 0.768 | 0.7684538193 | 0.7916 |

The 0.546-vs-0.6416 and 0.870-vs-0.7979 conflicts are therefore **two different runs on two
different test populations**, exactly as the figure captions' "full-data companion run; see the
provenance note in §6" implies. The disclosure exists. The problem is that the paper's headline
transfer-asymmetry narrative is argued from Table 5 while its two most-reproduced figures come from
a run with a differently-constituted test set.

**But the caption's label looks wrong.** It calls `V_20260513_223800` the *full-data* companion run.
The full-data LR run in the same repo has test N of 85,382 / 548,488 — and 54,858 x 10 = 548,580,
i.e. `V_20260513_223800` is a **10% sample**, the same sampling fraction as the canonical run. Its
test set is not "full data". `inspected`; needs the pipeline code to confirm.

## 3. NEW — the companion run's regime split is inconsistent with its recorded boundary.

| Run | peacetime test N | wartime test N | split | recorded `regime_boundary` |
|---|---|---|---|---|
| `V_20260513_223800` (Fig 7, Fig 12) | 10,042 | 54,858 | 15.5 / 84.5 | **2022-10-12** |
| canonical (Table 5) | 29,387 | 34,748 | 45.8 / 54.2 | 2022-10-19 per manuscript |

A seven-day shift in the boundary cannot move ~19,000 rows between regimes. The 15.5/84.5 split is
what an **early-2022 boundary** produces. The same repository contains an earlier draft,
`Prozorro-competitiveness-paper.md` (title: *The Regime That Redistributed the Signal*), which states
explicitly: "We use the 24 February 2022 boundary as the regime split."

So three different boundary dates appear across artifacts and drafts — 2022-02-24 (earlier draft),
2022-10-12 (companion run's metadata column), 2022-10-19 (revised manuscript). Figures 7 and 12 in
the Resolution-1178 paper are generated from a run whose regime split does not match the
Resolution-1178 boundary. `inspected`; resolving which date actually governed the split requires the
pipeline code.

**This is the most consequential finding in this document.** If the companion run splits on February
2022, then Figure 12's headline asymmetry (0.546 forward vs 0.771 backward) is evidence about the
*invasion* boundary, not the *Resolution 1178* boundary, and it is being presented in a paper about
Resolution 1178.

## 4. CONFIRMED — Table 5's native rows are not internally consistent. `reproduced`.

Using base rates from Figure 5 (peacetime 0.662, wartime 0.609):

| Row | prevalence | precision | recall | accuracy reported | accuracy implied | gap |
|---|---|---|---|---|---|---|
| Peacetime native | 0.662 | 0.790 | 0.707 | 0.693 | 0.6816 | **-0.0114** |
| Wartime native | 0.609 | 0.780 | 0.764 | 0.720 | 0.7250 | **+0.0050** |

Three-decimal rounding of the inputs perturbs implied accuracy by at most ~±0.002. The peacetime gap
is over five times that, and **the two gaps have opposite signs**, which rules out a single
systematic cause such as sample weighting applied uniformly.

**The stored artifacts do not have this problem.** All 18 rows across the three `metrics.csv` files
reconstruct their own reported accuracy and F1 to a maximum residual of 7.8e-11 — machine precision.
Script: `scratchpad/recon.py`.

**Conclusion: the metric computation in the pipeline is sound; the defect is in the manuscript's
tables.** Table 5's rows are most likely transcribed from more than one source, or from a run whose
register is not among these three files. This narrows the search considerably and means no pipeline
code needs fixing for this particular issue.

## 5. NEW — the feature count has a fourth, lower value. `inspected`.

| Source | Feature count |
|---|---|
| §5.4 allowlist entries | 51 |
| Table 4 "N features" column summed | 61–67 (A 11, E 5, B 7–8, D 5, I 9–12, J 3, H 4–5, C 5–6, G 7, F 2, K 3) |
| §8.6 typology features | 46–49 |
| **`platinum-v2/metrics.csv` `n_features`** | **34** |
| **`platinum-v3-*` `n_features`** | **27** |

The artifact's 34 is a hard number recorded by the run that produced Figures 7 and 12, and it
disagrees with every count in the manuscript. Table 4 attributes 11 features to Family A alone.

## 6. CONFIRMED — §7.4 contradicts Table 4 on Family J. `inspected`.

Table 4 (p.21–22), Family J: peacetime 0.224 to wartime 0.249, delta +0.025. J **rises**. Any prose
saying J falls is wrong. Family A: 1.998 to 0.877, ratio 2.278, which is the "2.3x" headline —
computed on raw mean |SHAP|, which is in per-model log-odds units and not comparable across
independently trained boosters.

## 7. NEW — the logistic-regression collapse may already be fixed. `inspected`.

The manuscript reports pooled LR collapsing to AUC ~0.55, which the third-party assessment argued was
an encoding artifact rather than evidence about linearity. In this repo:

- Commit `de3ad1e`: *"fix: proper label encoding + missing features -> stable model scores"*.
- `platinum-v3-logistic-regression/metrics.csv` (run `V_20260519_033412`): peacetime native AUC
  **0.7312**, wartime **0.7060**, pooled-on-wartime 0.6769.
- Full-data v3 (`V_20260519_050419`): peacetime 0.7294, wartime 0.7072.

A LR reaching ~0.71–0.73 rather than 0.55 supports the encoding-artifact reading.

**CORRECTION (added after reading the pipeline code — see `P2a_static_code_audit.md` §5).** It is
*not* fixed. `run_pipeline.py` still label-encodes categoricals to alphabetical integers and feeds
them to a linear model. What commit `de3ad1e` fixed was train/test *mapping consistency* and
missing-value handling, not the encoding itself. The baseline is still mis-specified, the LR
comparison is still not a fair one, and P3's baseline repair is still required. The earlier sentence
in this section overstated the situation and is retracted.

**Separate red flag in the same file:** LR `peacetime_on_wartime` AUC is **0.3788** (sampled) and
**0.3768** (full) — materially *below* chance, in both runs. A systematically inverted ranking is
usually a label-polarity or category-mapping error in the transfer path, not poor generalization.
Worth its own test in P2.

## 8. Open, not resolved here

- Which run is `v_10pct_20260507_230051` and where is its register? Not in this repo.
- Table 7's wartime subgroup N=35,842 vs wartime test N=34,748.
- §5.5's 500-round cap vs Figure 3's 606 / 1,088 best iterations.
- §3's 20 enumerated mechanisms vs the text's 25.
- `platinum-v3` has peacetime test N=8,544 in its `peacetime/test` row but N=10,042 in its
  `pooled/test_peacetime` row — two different peacetime denominators inside one run. Same class of
  problem as Table 7.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
