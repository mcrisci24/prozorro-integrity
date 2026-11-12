# C12. A forward-looking model of AMCU adjudication, and what it is really predicting

`reproduced`, `analysis/studies/6_models/pair_risk_model.py`, 2026-10-22.

The forecasting model the project set out to build. It works, in the narrow sense that
it ranks better than chance out of time. **It is mostly predicting firm size and
enforcement exposure rather than collusion**, and that is the finding.

## The design, which is the good part

Behaviour is observed 2019-12 to 2022-12. AMCU decisions run 2018-04 to 2026-09. So the
model trains on conduct that had already happened and predicts adjudications that had
**not yet happened**. When these firms were bidding, the decision did not exist. No
leakage is possible by construction, which is a far stronger design than a random split
on one period.

- 150,994 co-bidding pairs
- 4,579 dropped because a firm was already sanctioned before 2023: those firms were
  already known to AMCU, so including them rewards memory rather than prediction
- what remains is **2,140 firms AMCU first sanctioned in 2023 or later**

**Three-way split, which the project has owed since Peter raised it.** Train 60,
validation 20, test 20, with **firms partitioned** and a pair kept only when both its
firms land in the same split. 83,012 pairs straddle two splits and are dropped. That is
expensive, and it is the only way the split means anything.

| split | pairs | firms | positives | rate |
|---|---|---|---|---|
| train | 51,123 | 19,109 | 5,740 | 11.23% |
| validation | 6,309 | 3,967 | 666 | 10.56% |
| test | 5,971 | 3,956 | 659 | 11.04% |

Train/test firm overlap: **0**, asserted in code.

## Two bugs found and fixed before any number was believed

**1. The split did not split.** The first version assigned each pair by
`max(rank_a, rank_b)`, which does not partition firms: **9,667 firms appeared in both
train and test**.

**2. The metric counted one firm ninety-four times.** Ranking *pairs* let a single
prolific sanctioned company occupy 94 of the top 100 and report it as **98% precision**.
Evaluation is now at **firm** level, a firm taking the best score of any pair it is in,
which is also the unit AMCU actually sanctions.

Both inflated the result enormously. The honest numbers follow.

## Results, firm level, on a test set touched once

Test: 3,956 firms, 695 newly sanctioned 2023-2026, base rate **17.57%**.

| k | precision | lift | hits |
|---|---|---|---|
| 50 | 62.0% | 3.5x | 31 |
| 100 | 43.0% | 2.4x | 43 |
| 250 | 32.0% | 1.8x | 80 |
| 500 | 35.2% | 2.0x | 176 |
| 1000 | 32.7% | 1.9x | 327 |

Firm-level AUC **0.700**, average precision 0.3103.

**Gradient boosting adds nothing.** LightGBM halts at 2 rounds under early stopping on
validation AUC with patience 300, and loses to logistic regression on test (0.639 vs
0.644 at pair level). The signal is weak and essentially linear. That is the same
result shape as the LLM-versus-TF-IDF comparison in C6: the more complex model does not
earn its place.

## The test that undercuts the headline

The top coefficients are lot value and bid count, and `share_just_two`, the strongest
descriptive collusion signal in the whole project, carries a **negative** weight. That
is the signature of a model predicting exposure rather than conduct: a bigger, busier
firm bids more often and so has more chances to be investigated.

So the features were split and refitted.

| model | features | firm AUC | precision@50 |
|---|---|---|---|
| **size and activity only** | 5 | **0.703** | 32.0% |
| behaviour only, no size | 20 | 0.687 | 48.0% |
| everything | 25 | 0.732 | 42.0% |

**Five size and activity variables alone reach AUC 0.703. Twenty behavioural variables
alone reach 0.687, which is worse.** Adding behaviour to size moves AUC from 0.703 to
0.732, a gain of 0.029.

Precision@50 differences across these three rows are on 50 items and are not
distinguishable from noise; do not read them as a ranking.

## What this means, stated plainly

1. **The model predicts who AMCU investigates, not who colludes.** Most of its
   discrimination is available from firm size and bid volume before any behavioural
   feature is added. This is the standard pathology of training on enforcement
   outcomes, and it is consistent with C3 on enforcement selection.

2. **It is still useful, as a triage tool, described correctly.** 62% of the top 50
   firms by score were sanctioned within four years against a 17.6% base rate. For an
   agency deciding where to look, a 3.5x enrichment is worth having. It is not evidence
   about any individual firm.

3. **It does not support "we built a model that predicts corruption."** It supports
   "we built a model that predicts which firms the competition regulator sanctions
   next, and most of that is explained by how large and active the firm is."

4. **The descriptive results are unaffected.** The 24x ownership enrichment, the 8.4x
   AMCU enrichment in the 188 strict pairs and the cover-bidding asymmetry are
   measurements, not predictions, and nothing here touches them. They remain the
   stronger evidence.

## What would actually improve it

- **`SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP`**, sitting unused in GOLD. Shared
  document metadata between two bidders is joint preparation and is not a size proxy.
  The single most promising unused feature in the warehouse.
- **Condition on size explicitly**: match sanctioned and unsanctioned firms on bid
  volume and lot value, then ask whether behaviour separates them within strata. That
  isolates conduct from exposure and is the right next experiment.
- **Bid timing**, submission timestamps and withdrawal patterns, which are behavioural
  and not available to a size model.

## Reproducing

```
py -3.12 analysis/run.py pair_risk_model
py -3.12 analysis/run.py pair_risk_model --seed 11
```

Needs `edr_owners.csv`. Scores land in `data/amcu/pair_risk_scores.csv`. Change the
seed first: if the ranking moves materially, it was not a result.

---

## Addendum: would a bigger model help? No.

`reproduced`, `analysis/studies/6_models/model_capacity_sweep.py`, 2026-10-22. Asked directly:
what about a neural network, XGBoost, or gradient boosting?

Worth separating two things first. **LightGBM is gradient boosting and it was already
in the pipeline.** It halts at 2 rounds under early stopping with patience 300 and then
loses to logistic regression. A model that stops improving after two trees is not short
of capacity; it is reporting that there is almost no non-linear structure to find.
XGBoost is the same algorithm family and would be expected to land in the same place.

Six learners on the identical firm-partitioned split, 27 features:

| model | pair AUC | firm AUC | firm AP |
|---|---|---|---|
| logistic (incumbent) | 0.663 | 0.752 | 0.3817 |
| logistic + all 2-way interactions | 0.659 | 0.751 | 0.3821 |
| **random forest, 400 trees** | 0.707 | **0.762** | **0.4086** |
| gradient boosting, shallow | 0.591 | 0.662 | 0.2524 |
| gradient boosting, deep | 0.675 | 0.730 | 0.3587 |
| neural net, 1 layer x 32 | 0.665 | 0.754 | 0.4017 |
| neural net, 2 layers 64-32 | 0.674 | 0.751 | 0.3849 |

The shallow and deep boosters stopped at 1 and 4 rounds respectively.

**The best model beats the simplest by 0.010 firm AUC**, on a 3,956-firm test set,
which is inside the noise. Two neural networks land exactly on the logistic. Adding
every pairwise interaction changes nothing.

### The comparison that settles it

**Five size and activity features alone give firm AUC 0.758.** The best of seven
learners on all 27 features gives 0.762.

Capacity is not the binding constraint, so changing the learner is not the lever. The
binding constraint is the label: AMCU adjudication is mostly predictable from how large
and busy a firm is, before any behavioural feature is added.

### A note on the transforms

Logging the bid counts, winsorising `med_amount_ratio` at the 99th percentile and
adding explicit missingness flags (it is **67.7% missing**, max 5,486,110, skew 179)
moved the full model from firm AUC 0.700 to 0.718, and the size-only baseline from
0.703 to **0.758**. The transforms mostly helped the size model, which sharpens the
conclusion rather than softening it. `precision@50` swung from 62% to 20% across these
runs, which is a warning that k=50 was never a stable metric on this test set; use AUC
and average precision.

### What would actually move it

Features a size model cannot see:

- **`SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP`**, computed and unused in GOLD
- bid submission timing and withdrawal patterns
- a size-matched design: match sanctioned and unsanctioned firms on bid volume and lot
  value, then ask whether behaviour separates them within strata

Not a bigger model on the same 27 columns.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
