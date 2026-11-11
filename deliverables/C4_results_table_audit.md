# Contribution 4, audit of the paper's own results tables

**Date:** 2026-10-07 · **Status:** `reproduced`, offline, from the committed CSVs only.
Script: `data/amcu/table_consistency.py`. Source:
`papers/cartel-screening/results/tables/` and `results/metrics.json`.

The predecessor paper's Table 3 did not cohere with itself, prevalence, precision, recall and
accuracy could not all hold at once, and that was only found by recomputing the arithmetic from
the printed table. So the same check was run here before trusting any number in the manuscript.

---

## 1. The arithmetic is clean. Say so plainly.

Every identity that must hold in `T3_model_metrics.csv` does hold, across all 42 fold × model
rows:

| Identity | Rows checked | Failures |
|---|---|---|
| `base_rate == positives / n` | 42 | **0** |
| `lift@k == p@k / base_rate`, k ∈ {50, 100, 250, 500, 1000} | 210 | **0** |
| `r@k == p@k · k / positives` | 210 | **0** (max deviation 0.000000) |
| point estimate inside its own bootstrap interval, 7 metrics | 294 | **0** |

This is a real improvement on the archived pipeline and it should be stated in the response to
reviewers rather than left implicit. The failure mode that broke *Displaced, Not Diminished* does
not occur here: numbers are generated into the tables rather than typed.

Headline, restated from the table itself:

| Fold | n | positives | base rate | `M6_ensemble` PR-AUC | PR-AUC lift | P@100 | 95% CI |
|---|---|---|---|---|---|---|---|
| F1 | 60,466 | 1,745 | 0.0289 | 0.1012 | 3.51x | 0.270 | [0.0904, 0.1148] |
| F2 | 54,512 | 1,474 | 0.0270 | 0.0980 | 3.62x | 0.310 | [0.0850, 0.1133] |

Caveat on what this check can and cannot do: it verifies the tables against themselves. It cannot
detect an error shared by the metric code and the table, and it does not verify either against
the warehouse.

## 2. `M7_cs` is not a model. It is `M3_graphfeat` under another name.

`M3_graphfeat` and `M7_cs` are **identical in all 36 numeric columns, in both folds**, same
PR-AUC, same ROC-AUC, same p@k at every k, same bootstrap bounds.

The cause is in the code, and it is not a bug:

```python
# models_extra.py:209, the baseline is seeded as a candidate with scale = 0
best = {"ap": average_precision_score(y, base_all[pop]), "a1": 0.0, "a2": 0.0, "scale": 0.0}

# train.py:141, and if nothing beats it, M7_cs falls through to the raw M3 prediction
g = mx.correct_and_smooth(...) if cs["scale"] > 0 else predict(m3["models"], full_te[m3["cols"]])
```

Correct & Smooth was tuned on the last **train** origin, no grid point beat the unsmoothed
baseline, `scale` stayed at 0, and the "model" is a pass-through. In both folds.

That is a legitimate negative result about label propagation. The problem is how it is reported.

- **The model count is wrong.** `T3` presents 21 models per fold; 20 are distinct. Any "best of"
  statement or multiple-comparison adjustment over that list double-counts one fit.
- **Four rows of `T4_paired_tests.csv` compare a model with itself**, and say so numerically:

  ```
  F1,M7_cs,M3_graphfeat,pr_auc,0.0,0.0,0.0,1.0
  F1,M7_cs,M3_graphfeat,p@250,0.0,0.0,0.0,1.0
  F2,M7_cs,M3_graphfeat,pr_auc,0.0,0.0,0.0,1.0
  F2,M7_cs,M3_graphfeat,p@250,0.0,0.0,0.0,1.0
  ```

  delta exactly 0, interval [0, 0], p = 1.0. A reader who does not know the fallback will read
  these as evidence that Correct & Smooth matches the graph-feature model on test. It was never
  evaluated on test.
- **The grid may be the reason, not the method.** `CS_GRID` is
  `a1, a2 ∈ {0.5, 0.8, 0.95} × scale ∈ {0.5, 1.0}`, 18 points, with no small scale values. A
  method that only helps at `scale ≈ 0.1` cannot be found by this grid, so "no improvement" is a
  statement about the grid as much as about Correct & Smooth.

**Recommended:** drop `M7_cs` from the tables and the figure legend, and replace it with one
sentence, label propagation (Correct & Smooth) was tuned on the final train origin, no setting in
an 18-point grid improved on the unsmoothed model, so it was not carried to test. Alternatively,
extend the grid to include `scale ∈ {0.1, 0.25}` and report whatever it finds.

## 3. Pair recovery: every recall figure in `T8` is relative to half the known pairs

`T8_pair_recovery.csv` reports its own ceiling in two columns that are easy to read past:

| Fold | candidate pairs | positive pairs **in candidates** | positive pairs **total** | coverage |
|---|---|---|---|---|
| F1 | 1,601,143 | 1,050 | 2,072 | **50.7%** |
| F2 | 1,582,416 | 964 | 1,749 | **55.1%** |

The recall columns use the in-candidate count as denominator, `r@50 = p@50 · 50 / positives`
with `positives = 1,050` reproduces exactly. So the headline `combined` scorer's
`recall@5% = 0.417` at F1 means **0.417 × 50.7% = 21.1%** of all known cartel pairs. Roughly half
the adjudicated pairs are not in the candidate set at all and cannot be recovered at any
threshold.

Second point from the same table, and the one that matters for R6: **the firm-level scores barely
transfer to pairs.**

| F1 scorer | PR-AUC | ROC-AUC | lift @250 |
|---|---|---|---|
| `combined` (shared lots + identity kinds) | 0.0147 | 0.704 | 170.8x |
| `shared_lots` | 0.0038 | 0.736 | 24.4x |
| `identity_kinds` | 0.0037 | 0.619 | 12.2x |
| `firm_M6` | 0.0025 | **0.573** | 54.9x |
| `firm_M3` | 0.0028 | 0.569 | 30.5x |
| `firm_M5` | 0.0021 | 0.570 | 54.9x |

Firm scores rank pairs at ROC-AUC 0.57, barely above chance. Only the hand-built `combined`
scorer works, and it is built from shared lots and shared identity, which is close to what AMCU
itself uses to find cartels. So the paper's strong firm-level ranking does **not** translate into
identifying *which* firms colluded *with which*. That is worth stating directly rather than
leaving in a supplementary table, and it bounds what an enforcement agency could do with the
output: a watchlist, not a case.

## 4. The 2022 enforcement collapse appears in the paper's own table too

`T0_amcu_by_year.csv`, from the pipeline's 144-snapshot parse:

| 2018 | 2019 | 2020 | 2021 | **2022** | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| 188 | 680 | 655 | 657 | **183** | 617 | 1,143 | 1,335 | 862 |

The independent 265-snapshot parse gives 196 / 738 / 708 / 662 / **199** / 623 / 1,167 / 1,517 /
1,043, the same shape, with the same collapse in 2022. So this is a property of the register, not
of either parse. The 2020-12-31 and 2021-12-31 origins carry the panel's lowest positive counts
(394 and 477) and their two-year label windows run through the collapse. This belongs in the
threats table as a label-availability shock.

## 5. What is still unchecked

- `T3` has not been verified against the warehouse. That needs `firm_features_*.parquet`, which is
  `unavailable`.
- `M6_ensemble` is not among the committed score files, so the headline model's ranking cannot be
  independently recomputed at all, only the per-model deltas can.
- `T6_single_screen_rules.csv`, `T7_dasu_by_decile.csv` and `T9_lr_odds_ratios_*.csv` have not been
  audited.
- Fold F2 has not been recomputed against the rebuilt label set. C1 §10 checks F1 only, and the
  committed scores on disk are F1 only, so this is blocked on Matt for the F2 score files.

---

## 6. R8, settled with a number: the DASU check measures monitoring, not violations

`reproduced` 2026-10-07. Script: `data/amcu/dasu_conditional.py`. Output:
`data/amcu/dasu_conditional.csv`.

The referee judged the paper's only independent validation. DASU audit monitorings by score
decile, to measure monitoring selection rather than violations, and instructed that "independent
check" be dropped from the heading. `T7_dasu_by_decile.csv` contains everything needed to prove
that, and the decisive quantity is not among its columns.

The table reports `monitored_rate = monitored / tenders` and `violation_rate = violations /
tenders`. Both have `tenders` in the denominator, and `tenders` is itself a function of the score.
The quantity that tests whether DASU finds **more wrongdoing** among high-scoring firms is the
conditional share `violations / monitored`: of the audits that happened, how many found something.

Pooled across 4 models × 2 folds:

| Decile | Tenders per firm | Monitored % | Violation % | **Violations / monitored** |
|---|---|---|---|---|
| 1 | 4.8 | 1.140% | 0.726% | **63.7%** |
| 2 | 9.1 | 1.147% | 0.728% | 63.5% |
| 3 | 14.6 | 1.081% | 0.664% | 61.4% |
| 4 | 18.0 | 1.287% | 0.783% | 60.8% |
| 5 | 22.0 | 1.399% | 0.850% | 60.8% |
| 6 | 30.1 | 1.368% | 0.825% | 60.3% |
| 7 | 35.4 | 1.609% | 0.959% | 59.6% |
| 8 | 42.6 | 1.772% | 1.039% | 58.6% |
| 9 | 52.9 | 2.053% | 1.177% | 57.3% |
| 10 | **119.4** | 2.065% | 1.129% | **54.7%** |

| | ρ with decile | p |
|---|---|---|
| Tenders per firm | **+1.000** | < 0.0001 |
| Monitored rate (published) | +0.952 | < 0.0001 |
| Violation rate (published) | +0.939 | 0.0001 |
| **Violations / monitored** | **−1.000** | **< 0.0001** |

Decile 10 against decile 1: tenders per firm **24.8x**, monitored rate 1.81x, violation rate
1.56x, and conditional violation share **0.86x, it goes down.**

Per fold and model, the conditional share is **negative in 8 of 8 combinations**, median
ρ = −0.861, six of the eight at p < 0.05:

| Fold | Model | ρ | p | Decile 1 | Decile 10 |
|---|---|---|---|---|---|
| F2 | `M5_gnn` | −0.976 | 0.000 | 63.7% | 51.9% |
| F2 | `M3_graphfeat` | −0.891 | 0.001 | 64.5% | 53.5% |
| F2 | `M6_ensemble` | −0.891 | 0.001 | 60.7% | 52.2% |
| F1 | `M6_ensemble` | −0.879 | 0.001 | 61.3% | 55.6% |
| F1 | `M3_graphfeat` | −0.842 | 0.002 | 65.7% | 56.9% |
| F1 | `M0_activity` | −0.794 | 0.006 | 69.8% | 56.7% |
| F1 | `M5_gnn` | −0.636 | 0.048 | 64.8% | 55.2% |
| F2 | `M0_activity` | −0.406 | 0.244 | 55.7% | 52.9% |

**So the published gradient is an activity gradient.** High-scoring firms bid on 25 times more
tenders, which draws 1.8 times more monitorings per tender, and conditional on being looked at,
their tenders are *less* likely to be found irregular than a bottom-decile firm's. The referee's
instruction to drop "independent check" is correct, and this is the number that justifies it
rather than asserting it.

What should replace it is the ownership validation in `C2_ownership_validation.md`, which uses a
source outside the enforcement system entirely and reaches 5.49x / 5.68x.

### Three caveats on this computation

1. **`violations / monitored` is a share of tender-monitorings, not a probability of guilt.** One
   monitoring can record several findings, and a DASU finding is a **detected irregularity, not a
   conviction**. Unaudited tenders are unlabeled, not clean.
2. **DASU's own coding changed.** The companion study *The Vanishing Vocabulary* finds DASU stopped
   coding violation types in October 2024, which falls inside both folds' label windows. The
   conditional share may be partly measuring that change, not firm behaviour. Worth re-running
   split at October 2024.
3. **Decile 1 is thin in audits.** 1.14% of 4.8 tenders per firm means few monitorings per
   bottom-decile firm, so the 63.7% rests on a smaller base than the 54.7%. The monotone trend
   across all ten deciles, and the 8-of-8 sign agreement, are what carry the result, not the
   endpoint ratio alone.

---

## 7. The canonical bid-rigging screens from the literature do not work here

`reproduced` 2026-10-07, from `T6_single_screen_rules.csv`. The table ranks ten single features
used alone as a ranking rule. Sorting them by PR-AUC lift over the base rate makes a pattern
visible that the table's own ordering hides, and it is **identical in both folds**.

| Rule | F1 PR-AUC | F1 PR lift | F1 ROC | F2 PR lift | F2 ROC | Family |
|---|---|---|---|---|---|---|
| `n_bids` | 0.0574 | **1.99x** | 0.670 | **1.80x** | 0.650 | activity |
| `n_shared_file` | 0.0524 | **1.82x** | 0.641 | 1.66x | 0.624 | identity |
| `n_identity_links` | 0.0524 | **1.82x** | 0.639 | **1.67x** | 0.626 | identity |
| `n_shared_file_same_tender` | 0.0467 | 1.62x | 0.639 | 1.57x | 0.636 | identity |
| `partner_win_asym` | 0.0354 | 1.23x | 0.611 | 1.19x | 0.602 | **classic screen** |
| `share_wins_not_cheapest` | 0.0342 | 1.19x | 0.591 | 1.16x | 0.575 | **classic screen** |
| `top_partner_share` | 0.0324 | 1.12x | 0.580 | 1.16x | 0.586 | **classic screen** |
| `share_close_loser` | 0.0305 | 1.06x | 0.558 | 1.05x | 0.556 | **classic screen** |
| `share_low_cv_lots` | 0.0300 | 1.04x | 0.551 | 1.00x | 0.532 | **classic screen** |
| `share_within_10min` | 0.0252 | **0.87x** | **0.485** | **0.90x** | **0.500** | **classic screen** |

Two readings, both worth putting in the paper.

**The signal is activity and identity, not bidding behaviour.** The top four rules are how much a
firm bids and whether it shares documents and contact details with rivals. Every behavioural
screen drawn from the collusion-detection literature sits between 1.00x and 1.23x, within noise
of ranking at random.

**Two of them are at or below chance.** `share_low_cv_lots`, low dispersion of bids within a lot,
the most-cited bid-rigging screen there is, scores 1.04x and 1.00x, ROC 0.551 and 0.532.
`share_within_10min`, rivals submitting within ten minutes of each other, is **below chance in
both folds**: ROC 0.485 and 0.500, PR lift 0.87x and 0.90x, and lift@250 of 0.14x and 0.44x,
meaning the firms it puts at the very top are *less* likely to be sanctioned than a random draw.

This is a genuine contribution and it is currently buried in a supplementary table. The screens
were developed on sealed-bid auctions with a fixed set of bidders; Prozorro runs an open
electronic reverse auction where every bidder sees the current best price and can revise, so
within-lot price dispersion and submission timing are generated by the auction mechanism rather
than by the bidders' intent. A paper that says so, with these numbers, tells practitioners
something useful: **do not port the sealed-bid screens to an open e-auction without revalidating
them.**

Caveat: these are single-feature rules evaluated alone. A screen that carries no marginal signal
by itself may still contribute inside a model, and `M1_screens` (all screens together) does reach
PR-AUC 0.0822 / 2.85x. The claim is about the individual screens as deployable rules, which is
how enforcement agencies actually use them, not about their value as model inputs.

---

## 8. The LR odds-ratio table: one real defect, one clean bill of health, and a partial answer to R9

`reproduced` 2026-10-07. Script: `data/amcu/lr_coefficient_audit.py`. Output:
`data/amcu/lr_coefficient_audit.csv`. Sources: `T9_lr_odds_ratios_F1.csv`, `_F2.csv`, 113
features each.

A table of 113 odds ratios with significance flags invites being read as "which behaviours
indicate collusion". Three tests of whether it can be.

### 8a. Clean bill of health: the coefficients are stable across folds

This was the test I expected to fail, and it does not.

| | |
|---|---|
| Features present in both folds | 113 |
| Coefficient changes sign between F1 and F2 | 21 (18.6%) |
| **... and is flagged significant in both** | **0** |
| Pearson correlation of coefficients across folds | **+0.895** |

Not one feature is significantly positive in one fold and significantly negative in the other, and
the two coefficient vectors correlate at 0.895 over independent origins. **The fit is reproducing a
consistent structure, not noise.** That is worth stating to reviewers; it is the kind of check
that usually goes unreported until someone asks for it.

### 8b. Real defect: the design matrix is rank-deficient, and only in the missingness flags

Several groups of features carry **byte-identical** coefficients, which happens when columns are
perfectly collinear and the fit splits one direction arbitrarily among them:

| Fold | Features | Distinct coefficients | Tied groups | Features in a tied group |
|---|---|---|---|---|
| F1 | 113 | ~90 | 11 | ~30 |
| F2 | 113 | 93 | 9 | 29 (25.7%) |

Every tied group is a set of `missing:` indicators that are always absent together, for example
seven lot-screen flags at F2 all at coefficient −0.082370:

```
missing:share_low_cv_lots  missing:mean_lot_cv  missing:med_lot_cv
missing:share_lots_winner_not_cheapest  missing:share_lots_with_dq
missing:mean_lot_spread  missing:n_screened_lots
```

and four identity flags all at −0.020961. A firm with no screened lots is missing all seven at
once, so they are one column repeated seven times.

**Scope of the damage is narrow.** The substantive features are identified; it is the missingness
indicators whose individual coefficients are not. **Fix:** collapse each always-co-missing group
into a single indicator, which also takes the feature count from 113 to roughly 90 and makes the
"51 vs 61–66 vs 46–49 features" confusion in the manuscript lineage easier to state cleanly.

### 8c. Do not read individual odds ratios as effects

Near-duplicate features take opposite signs within the same fold, which is what collinearity does:

| Feature A | Coef | Feature B | Coef |
|---|---|---|---|
| `n_shared_file` | **+0.311** | `n_identity_links` | **−0.437** |
| `cobid_degree` | **+0.578** | `cobid_wdegree` | **−0.427** |
| `n_bids` | **+0.542** | `n_wins` | **−0.344** |
| `mean_bidders` | **−0.417** | `max_bidders` | **+0.128** |

`n_shared_file` and `n_identity_links` perform almost identically as single screens. PR-AUC
0.052431 against 0.052419 in `T6`, so they carry the same information, and the split into
+0.311 / −0.437 is arbitrary. Nothing follows from "more identity links means less likely to be
sanctioned". **Recommended:** report grouped or permutation importance instead of per-feature odds
ratios, or state in the caption that the coefficients are conditional and collinear and should not
be read marginally.

### 8d. R9 has a partial answer already in this table

The paper ranks firms but never shows the ranking has a price consequence. Two price-side features
are **significant in both folds**:

| Feature | F1 OR [CI] | F2 OR [CI] |
|---|---|---|
| `log_mean_lot_value` | **1.663** [1.457, 1.914] | **1.682** [1.409, 1.890] |
| `share_lots_winner_not_cheapest` | **1.188** [1.013, 1.362] | **1.256** [1.072, 1.460] |
| `med_rel_to_estimate` | 1.264 [1.063, 1.449] | 1.163 [0.998, 1.302], not significant |
| `log_won_value` | 1.153 [1.021, 1.291] | 1.066 [0.940, 1.249], not significant |
| `share_cheapest` | 1.136, ns | 1.062, ns |
| `mean_rel_when_losing` | 0.982, ns | 0.971, ns |

**Sanctioned firms bid on larger lots, and they win lots where they were not the cheapest bidder**
- both replicated across independent origins, conditional on activity, identity and screen
features. That is a price-consequence story the paper can tell today, from a table it already
has.

Two honest limits. First, `share_lots_winner_not_cheapest` performs at 1.19x PR lift as a single
screen (§7), so its marginal contribution in the model is modest and the odds ratio is conditional
- and §8c says conditional odds ratios here are collinear. Second, this is a *sanction* outcome,
not a *price* outcome: it says firms that win without being cheapest are more likely to be caught,
not that the ranking identifies overpayment. The direct test, do top-decile winning bids sit
closer to or above the buyer's estimate, still needs the warehouse query in
`data/amcu/firm_econ_query.py`, which is blocked on warehouse size. `unavailable` for now, and
worth doing, because it would turn a correlation with enforcement into a number in hryvnia.

---

## 9. R9 answered directly: the ranking carries almost no price information

`reproduced` 2026-10-13, against Snowflake. Query id `01c7b46b-0103-7f7b-001b-805b01ad5112`,
2,340 s (39 min), 97.5 GB scanned, 58,677 firms returned. Scripts:
`data/amcu/firm_econ_cheap.py` then `data/amcu/r9_analysis.py`. Output:
`data/amcu/firm_econ_single_lot.csv`, `data/amcu/r9_results.csv`.

Section 8d found two price-side coefficients significant in both folds and said the direct test
still needed the warehouse. This is that test: for each score decile, the median winning bid as a
fraction of the buyer's own announced estimate.

**Restriction, stated up front.** Single-lot tenders only (`ARRAY_SIZE(d:lots) <= 1`), so the
tender-level value is the lot estimate and neither the lots nor the items flatten is needed. That
is what made the query affordable on an X-Small warehouse. It drops multi-lot tenders, which are
systematically larger, so this speaks to the small and medium end of the market. The population
is 58,677 firms with 3 or more single-lot bids in the window, **not** the paper's 60,993, which
counts lot-bids across all tenders.

### The answer: no economically meaningful price gradient

Pooled across the five models with committed scores:

| Decile | Win rate | Mean bidders | Single-bidder share | **Median winning bid / estimate** | Buyer HHI | Buyers | Sanctioned |
|---|---|---|---|---|---|---|---|
| 1 | 51.6% | 2.63 | **48.6%** | **0.9967** | 0.564 | 3.2 | 0.2% |
| 2 | 40.5% | 2.88 | 33.7% | 0.9664 | 0.466 | 4.9 | 0.5% |
| 3 | 36.9% | 2.96 | 29.8% | 0.9608 | 0.419 | 6.5 | 0.9% |
| 4 | 36.2% | 2.84 | 26.0% | 0.9625 | 0.404 | 7.2 | 1.4% |
| 5 | 36.1% | 2.77 | 23.1% | 0.9639 | 0.379 | 8.8 | 1.8% |
| 6 | 37.5% | 2.74 | 21.2% | 0.9647 | 0.343 | 11.4 | 2.6% |
| 7 | 38.2% | 2.74 | 20.0% | 0.9673 | 0.306 | 14.6 | 3.3% |
| 8 | 39.1% | 2.75 | 18.7% | 0.9709 | 0.276 | 18.5 | 4.1% |
| 9 | 39.9% | 2.76 | 17.5% | 0.9734 | 0.256 | 24.6 | 5.8% |
| 10 | 38.6% | 2.85 | **15.0%** | **0.9741** | 0.231 | 60.7 | 9.3% |

- Across all ten deciles: **Spearman +0.333, p = 0.35.** Not significant, in any of the five
  models individually either (p = 0.35, 0.47, 0.96, 0.63, and one at 0.47).
- Excluding decile 1, which is structurally different for the reason below: Spearman **+0.833,
  p = 0.005**, but the whole range is **0.9608 to 0.9741**. That is **1.3 percentage points** of
  the buyer's estimate. Statistically ordered, economically trivial.
- The sharper test, inside the top decile only: sanctioned firms' median winning bid is
  **0.9709** against **0.9741** for never-sanctioned firms, Mann-Whitney **p = 0.49**. No
  difference, and the sign is the wrong way round.

**So the ranking does not identify firms that win at higher prices.** That is a real limit on what
the paper can claim and it belongs in the text. A screen that finds coordination but cannot show
a price consequence is still useful to an enforcement agency, but it cannot be sold as money
recovered.

Descriptively, and worth one line in the paper: across the whole population the median winner
pays about **96 to 97% of the buyer's announced estimate**. The auction extracts roughly three
percent at the median, everywhere, at every score level.

### What the query did find, strongly: the score tracks market breadth

Three monotone relationships, all with **perfect rank correlation across the ten deciles**:

| | Decile 1 | Decile 10 | Spearman | p |
|---|---|---|---|---|
| Buyer concentration (HHI) | 0.564 | 0.231 | **-1.000** | < 0.0001 |
| Distinct buyers | 3.2 | 60.7 | **+1.000** | < 0.0001 |
| Share of lots with a single bidder | 48.6% | 15.0% | **-1.000** | < 0.0001 |

High-scoring firms bid widely, to sixty buyers, in contested lots. Low-scoring firms are captive
suppliers: three buyers, half their lots uncontested, and they win 52% of the time because nobody
else turns up.

Two things follow.

1. **It independently settles the decile-1 question.** `C2` Result 3 concluded the elevated
   shared-owner density in decile 1 was a person-name collision artefact, from the ownership data
   alone. This reaches the same place from the bidding side: decile 1 is not a coordination
   cluster, it is a structurally different population of small captive suppliers, and the
   0.9967 winning ratio is simply what happens when half the lots have one bidder.
2. **It restates the activity-selection concern precisely.** The score is strongly ordered by how
   broadly a firm bids, and AMCU also prosecutes firms that bid broadly. That is the concern R7
   raises, now with a number on it. The answer remains the ownership validation in `C2`, which
   survives among the 36,111 firms the regulator never touched, and the per-office test in `C3`.

### Caveats

- **Single-lot tenders only.** Multi-lot tenders are excluded and are systematically larger.
- **The estimate is the buyer's own figure.** A winning bid near it is weak price competition, not
  proven overpayment, and budget minus award is neither savings nor theft.
- **The plausibility filter** (UAH, bid between 5% and 300% of the estimate) is the pipeline's
  own and is applied here identically, but it does trim the tails.
- **Medians per firm, then medians across firms.** A firm with three bids counts as much as one
  with three hundred. Value-weighting would be a different and also defensible statistic, and is
  not computed here.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
