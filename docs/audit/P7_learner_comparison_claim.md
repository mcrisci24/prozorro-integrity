# P7. The "within 0.01 AUC" claim about the seven learners was wrong

**Found:** 17 November 2026, while checking every figure in the investor video script.
**Status:** `contradicted`, then corrected in the console and the platform.

## What the console said

Model performance tab (`analysis/dashboard/app.py`, the C12 comparison chart caption):

> Logistic regression, random forest, gradient boosting and two neural networks land within 0.01 AUC
> of each other.

The platform copied the sentence (`platform/apps/web/src/components/sections/models-view.tsx`).

## What the data says

`data/gold/model_cards.csv`, rows `amcu_cmp_*`, firm-level test ROC AUC (`reproduced` 17 Nov 2026):

| Learner | ROC AUC |
|---|---:|
| random forest (400 trees) | 0.762 |
| neural net, 1 layer x 32 | 0.754 |
| logistic (incumbent) | 0.752 |
| logistic + all 2-way interactions | 0.751 |
| neural net, 2 layers 64-32 | 0.751 |
| gradient boosting, deep | 0.730 |
| gradient boosting, shallow | 0.662 |

Spread across the seven: 0.100. The logistic models, the neural nets and the random forest sit
within 0.011 of each other; gradient boosting does not (0.022 and 0.090 below the incumbent).

## What changed

The caption now gives the numbers: the best learner (random forest, 0.762) beats logistic
regression (0.752) by 0.010 AUC; the neural networks match the regression; gradient boosting does
worse (0.730 and 0.662). The conclusion stands: the limit is the label, not the algorithm, and the
explainable model was kept. Any write-up that repeats "within 0.01 AUC" for all learners needs the
same correction (not checked here: C12).

Also changed in the same pass, text only (rendered numbers identical, AppTest re-run: 0
differences): the co-author's name and the A2/A3/A5, Study A and Case A/B labels removed from the
console; American spelling for every English label (the research files keep their column names,
`favoured` and `defence and security`, which the code maps for display).
