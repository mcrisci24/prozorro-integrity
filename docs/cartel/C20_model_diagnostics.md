# C20. Every model, what kind it is, and how well it performs

`reproduced`, 2026-11-12. Script: `analysis/studies/6_models/model_diagnostics.py`. Outputs in
`data/gold/`: `model_cards.csv`, `model_thresholds.csv`, `model_curves.csv`,
`dasu_code_metrics.csv`. On the dashboard: tab **9 Model performance**.

Every number is on data the model did not see: a later period, firms held out, or an outside
label. A "best F1 on test" threshold is chosen on the data it is scored on, so it is labelled
optimistic and never used as the headline.

## What kinds of model the project uses

| family | what it is | used for | on the dashboard |
|---|---|---|---|
| **Logistic regression** | A generalised linear model (GLM), binomial family, logit link. Fitted by penalised maximum likelihood (L2), solved by lbfgs (quasi-Newton) or liblinear (coordinate descent). Outputs a probability. | DASU violation codes (one per code); who AMCU sanctions next; who wins a lot | yes: DASU codes (tab 4) |
| **Poisson test with false-discovery control** | Expected wins = the supplier's strength at every *other* buyer or officer × the "par" of its lots here; exact Poisson upper-tail probability; Benjamini-Hochberg at 1%. No fitted parameters. | favoured supplier at a buyer or officer | yes: tab 6 |
| **Rules** | Fixed conditions (a tie; shared lots; only-the-two share; the cheapest bid lost). No fitted parameters. | review tiers, company review flag, Tender X-ray | yes: tabs 1, 3, 8, 10 |
| **Compared, not used** | Random forest (400 trees), gradient-boosted trees (LightGBM, two depths), neural networks (scikit-learn multi-layer perceptrons, 1×32 and 64-32, trained with Adam, a form of stochastic gradient descent) | the AMCU forecast only (C12) | no |
| Unsupervised | NMF and k-means topic models of DASU texts, judged by split-half stability (ARI) | finding violation types | no |
| Statistical tests | Fisher exact, Mantel-Haenszel | comparing rates | the results only |

No neural network and no gradient boosting is used in any dashboard tool. Both were tried on
the one task where more capacity could have helped, and neither beat logistic regression.

## Results

`n` is test cases; positives and the base rate are the true share. Precision, recall (= true
positive rate, TPR), F1, false positive rate (FPR) and the confusion matrix are at the stated
operating point.

### DASU violation codes (C6, and the dashboard version)

Trained on 9,264 conclusions before 1 October 2023, tested on 2,038 later ones. Scored per
(conclusion, code) cell, at threshold 0.5 as used.

| | full model (C6) | dashboard version |
|---|---|---|
| features | word + character n-grams, TF-IDF | word n-grams, TF-IDF |
| codes | 18 | 16 |
| ROC AUC / PR AUC | **0.987 / 0.903** | 0.984 / 0.873 |
| precision / recall (TPR) | 82.1% / 85.6% | 77.7% / 86.5% |
| F1 micro / macro | **0.838** / 0.690 | 0.819 / 0.697 |
| FPR / specificity | 1.59% / 98.4% | 2.38% / 97.6% |
| MCC | 0.824 | 0.802 |
| Brier / log loss | 0.021 / 0.080 | 0.032 / 0.134 |
| TP / FP / FN / TN | 2,461 / 538 / 414 / 33,271 | 2,463 / 707 / 383 / 29,055 |
| exact label-set match | 0.648 | 0.586 |
| at least one correct code | 0.926 | 0.932 |

The strongest model in the project. The dashboard version gives up a little precision for
speed. Per-code results are in `dasu_code_metrics.csv` and on tab 9.

### Who AMCU sanctions next (C12)

2019-2022 bidding, 2023-2026 decisions. Firm-partitioned 60/20/20 split; the test set (3,956
firms, 695 later sanctioned, base rate 17.6%) was touched once. A firm's score is its highest
pair score. Operating point: the top 10% of firms.

| | logistic regression | gradient-boosted trees |
|---|---|---|
| ROC AUC / PR AUC | **0.752 / 0.382** | 0.718 / 0.308 |
| precision / recall (TPR) | 48.5% / 27.6% | 37.1% / 30.6% |
| F1 | 0.352 | 0.336 |
| FPR / specificity | 6.26% / 93.7% | 11.07% / 88.9% |
| MCC / lift | 0.271 / 2.8x | 0.212 / 2.1x |
| Brier / log loss | 0.209 / 0.603 | 0.144 / 0.461 |
| TP / FP / FN / TN | 192 / 204 / 503 / 3,057 | 213 / 361 / 482 / 2,900 |

- **Seven learners on the same split** (firm AUC / average precision): logistic 0.752 / 0.382;
  with all interactions 0.751 / 0.382; random forest 0.762 / 0.409; boosting shallow
  0.662 / 0.252; boosting deep 0.730 / 0.359; neural net 1×32 0.754 / 0.402; neural net 64-32
  0.751 / 0.385. All within 0.01 of logistic regression except the boosters, which stopped
  after 1 to 4 trees.
- **The limit is the label, not the algorithm.** Five size features alone reach AUC 0.758.
  The model mostly ranks firms by how big and active they are, which is who AMCU
  investigates.
- **Calibration.** The logistic model was fitted with class-balanced weights, so its
  probabilities run high (Brier 0.209). It is used to rank, not to read off a probability.
  The boosted model's top-10% cut flags 574 firms rather than 396, because two trees give few
  distinct scores.
- **A correction made while writing this.** The saved score file labelled the 83,012 pairs
  that straddle two splits as "test". Scored that way, the test set appeared to be 31,140 firms
  with AUC 0.792, which is leaky. The labels are fixed (`dropped (straddles splits)`) and the
  numbers above use the true test set.

### Who wins a lot (C16 C, C19 A)

Logistic regression on grouped bids (bid counts as weights). Trained on pre-war bids, tested on
817,284 wartime bids (34.6% won). Threshold 0.5.

| | price, track record, size, crowding | plus AMCU status |
|---|---|---|
| ROC AUC / PR AUC | **0.841 / 0.731** | 0.832 / 0.686 |
| precision / recall (TPR) / F1 | 73.0% / 73.2% / 0.731 | 73.0% / 73.2% / 0.731 |
| FPR / specificity / MCC | 14.33% / 85.7% / 0.589 | same |
| Brier / log loss | 0.145 / 0.463 | 0.148 / 0.471 |

An explanatory model, not a corruption model. Price position does most of the work (price
alone 0.795). Adding AMCU status changes nothing at 0.5, because sanctioned bids are rare.

### Company review-priority flag (C19 D)

A rule, the count of ties. Tested forward: signals before 2023, a first AMCU decision from 2023
on; 46,562 firms, 1,627 later sanctioned (3.5%).

| | ties-only flag (in use) | first version (failed) |
|---|---|---|
| ROC AUC / PR AUC | 0.590 / 0.049 | 0.558 / 0.051 |
| operating point | 1+ ties | top 10% |
| precision / recall (TPR) | 7.1% / 33.9% | 7.1% / 20.4% |
| F1 / FPR | 0.118 / 16.0% | 0.106 / 9.63% |
| lift / MCC | 2.0x / 0.088 | 2.0x / 0.066 |
| TP / FP / FN / TN | 551 / 7,189 / 1,076 / 37,746 | 332 / 4,325 / 1,295 / 40,610 |

- **Weak as a ranking.** Size alone reaches AUC 0.634.
- **Useful as a flag.** Within firms of the same size, flagged firms were later sanctioned
  6.5% vs 3.0%.
- **Two ties are stronger:** 13.2% (3.9x).
- **Optimistic.** It was chosen after the first version failed on the same test.

### Screening rules against AMCU (C19 C)

All 150,994 pairs that met on 3+ lots; 1,821 have AMCU decisions against both firms (1.2%).

| rule | flagged | precision | recall (TPR) | F1 | FPR | lift |
|---|---|---|---|---|---|---|
| a shared owner, phone or email | 492 | 10.4% | 2.8% | 0.044 | 0.30% | 8.6x |
| 10+ shared lots and such a tie | 105 | 12.4% | 0.7% | 0.013 | 0.06% | 10.3x |
| shared owner only (the 188 pairs) | 188 | 10.1% | 1.0% | 0.019 | 0.11% | 8.4x |
| 10+ lots, alone together on 40%+ | 5,706 | 3.0% | 9.6% | 0.046 | 3.71% | 2.5x |

**High precision for a rare event, low recall by design.** Most sanctioned pairs leave no
trace a register can see: no shared owner and no shared phone. The rules point to where to
look first, not to all collusion.

### Favouritism tests against DASU (C16 B, C18 A)

Label: DASU recorded that a bid which should have been rejected was not (`corruptionAwarded`),
among audited, coded tenders at the same buyers or officers.

| | flagged | precision | recall (TPR) | F1 | FPR | lift |
|---|---|---|---|---|---|---|
| favoured supplier at a buyer | 251 | 54.6% | 12.0% | 0.197 | 6.42% | 1.4x |
| favoured supplier of an officer | 121 | 54.5% | 17.6% | 0.266 | 11.25% | 1.3x |

Base rates are high here (39% and 43%), because DASU audits tenders it already suspects. That
is why the lift is modest even at 54% precision.

### The winner model as a surprise-award detector (C21)

Against DASU's unlawful-rejection finding on 8,328 audited, coded tenders (base rate 3.6%):
model ROC AUC 0.769; at a winner's chance under 10%, precision 9.3%, recall 19.8%, F1 0.126,
FPR 7.2%. The plain rule "the cheapest bid lost" does as well: AUC 0.756, precision 7.1%,
recall 99.0%, F1 0.133, FPR 47.8%, lift 2.0x. Within those lots the model ranks nothing
further (0.525). As first specified (either award finding) the detector fails, AUC 0.467.
The rule is on the dashboard (tab 10); the model is not.

## How to read these numbers

- **Precision** answers "if the tool flags something, how often is it right?" **Recall (TPR)**
  answers "of everything there is to find, how much does it find?" The rules are high
  precision and low recall: good for deciding where to look first, not for claiming
  coverage.
- **ROC AUC** is how well the scores rank positives above negatives (0.5 = chance). **PR AUC**
  matters more when positives are rare, and should be compared with the base rate.
- **Brier and calibration** apply only to models that output probabilities.
- No model output in this project is a probability of corruption (rule 1). Labels are AMCU
  decisions or DASU findings: enforcement and audit outcomes, shaped by who gets investigated.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
