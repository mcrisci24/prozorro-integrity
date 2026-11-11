# Machine learning and natural language processing in the Prozorro project

Mark Crisci · 29 October 2026

This document collects every part of the project that uses natural language processing
or machine learning, and writes each up as methods, results, interpretation and
conclusion. Every number is reproducible from a named script in
`cartel-screening-audit/analysis/` and the corresponding write-up (C6, C7, C12).

---

## Summary

Seven pieces of work use NLP or machine learning.

| # | technique | question it answers | headline result |
|---|---|---|---|
| 1 | Supervised multi-label text classification | Can we recover the violation codes DASU stopped recording? | micro F1 **0.836** on a temporal holdout; 87.1% of uncoded conclusions labelled |
| 2 | Adjusted classify-and-count | Did the *mix* of violations change, once model error is corrected? | yes: 4 codes move more than 5 points; rank correlation 0.636 |
| 3 | Unsupervised topic modelling (NMF) | Are there violation types the 2018 code list has no word for? | yes: 2 of 14 topics, including EU **Ukraine Facility** procurement |
| 4 | Cluster validation (k-means vs NMF) | How many categories does the data support? | no sharp answer; best stable choice **k-means, k=10, ARI 0.794** |
| 5 | Information extraction and entity linkage | Who and what do the audit texts name? | **68.4%** name a company; 1,039 people recur across monitorings |
| 6 | LLM vs classical benchmark | Is an LLM worth paying for? | **no**: micro F1 0.857 vs 0.878 for TF-IDF |
| 7 | Tabular ML forecasting with matched controls | Can bidding behaviour predict who AMCU sanctions next? | AUC 0.75, but **firm size alone gets 0.758**: it predicts enforcement, not collusion |

The classical models were chosen deliberately: each was tested against a more complex
alternative (an LLM, gradient boosting, neural networks) and the complex alternative was
no better.

---

## 1. Recovering the violation codes from the text

`analysis/analyses/dasu/04_baseline.py` · write-up C6 §5–6

### Problem

DASU, the State Audit Service, monitors public tenders and writes a free-text
conclusion for each violation it finds. Until 2024 every conclusion was also tagged with
one or more codes from an official dictionary of 21 violation types. In the fourth
quarter of 2024 the coding stopped:

| quarter | conclusions finding a violation | share carrying a specific code |
|---|---|---|
| 2024 Q3 | 1,537 | 81.1% |
| **2024 Q4** | 1,427 | **3.4%** |
| 2025 Q4 | 1,652 | 0% |

The narrative did not stop. It got longer, from about 6,100 to about 9,000 characters.
So **10,736 conclusions** after the break describe a violation in full but carry no
code. The task is to recover the codes from the text.

### Method

**Data.** 22,038 conclusions that found a violation: 11,302 with DASU's own codes
(training data) and 10,736 without (the target). Personal names were redacted before
modelling; names are not needed to classify the type of violation.

**Text representation: TF-IDF.** Each document becomes a vector of weighted term
frequencies. Two feature sets are combined:

- *word features*, single words and adjacent word pairs (1–2-grams)
- *character features*, 3–5-character fragments within words (`char_wb`)

The character features matter for Ukrainian. It is heavily inflected, so the same word
appears with many endings; character fragments capture the shared stem without needing a
Ukrainian stemmer or lemmatiser.

**Classifier: one-vs-rest logistic regression.** One binary logistic regression per
code. A conclusion can describe several violations at once (1.56 codes on average before
the break), so this is a **multi-label** problem, not multi-class: each code is predicted
independently, and a document can receive any number of them, including none.

**Evaluation: temporal holdout.** The model was trained on conclusions before
2023-10-01 and scored on conclusions after. This is stricter than a random split,
because the real use is applying the model forward in time to the post-break period.
Random 5-fold cross-validation is reported alongside for comparison.

### Results

| | random 5-fold CV | **temporal holdout** |
|---|---|---|
| micro F1 | 0.870 | **0.836** |
| macro F1, codes with 5+ examples | 0.692 | **0.648** |
| exact label-set match | – | 0.648 |
| at least one correct code | – | **0.925** |

Per code, the high-volume codes are recovered well and the rare ones poorly:

| code | training examples | precision | recall | F1 |
|---|---|---|---|---|
| corruptionBiddingDocuments | 914 | 0.906 | 0.932 | **0.919** |
| corruptionAwarded | 847 | 0.837 | 0.979 | **0.902** |
| corruptionPublicDisclosure | 353 | 0.880 | 0.666 | 0.758 |
| documentsForm | 65 | 0.806 | 0.385 | 0.521 |
| corruptionUntimely | 12 | 0.400 | 0.167 | 0.235 |
| servicesWithoutProcurementProcedure | 14 | – | 0.000 | 0.000 |

**Training size mattered.** A first run on 1,425 documents gave micro F1 0.753 and
macro 0.448, with six codes at zero. Scaling to 11,302 rescued three of them
(for example `rejectionOfBidsNotByLaw`, 0 to 0.760).

Applied to the 10,736 uncoded conclusions, **9,347 (87.1%) receive at least one code**
and 1,389 are left uncoded because no code clears the decision threshold.

### Interpretation

The temporal-holdout figures are the ones to quote; the random-split figures are
optimistic by about 0.03. Micro F1 is dominated by the common codes, which the model
handles well; macro F1 is lower because rare codes have too few examples. The model is
reliable for describing the overall mix of violations and for the main codes, and
unreliable for codes with fewer than about 50 training examples.

### Conclusion

The post-2024 violation data is now labelled, with a stated and measured accuracy rather
than an assumed one.

---

## 2. Did the mix of violations change? Correcting for model error

`analysis/analyses/dasu/06_prevalence_correction.py` · C6 §6

### Method

Counting the model's predictions ("classify and count") gives biased shares when the
classifier is imperfect: a code with low recall is undercounted. **Adjusted
classify-and-count** corrects each share using the model's true-positive and
false-positive rates measured on the temporal holdout:

    corrected share = (observed share − FPR) / (TPR − FPR)

### Results

| code | before the break | raw prediction | **corrected** | change |
|---|---|---|---|---|
| corruptionBiddingDocuments | 42.4% | 26.1% | **21.4%** | **−21.0 pp** |
| corruptionAwarded | 39.4% | 44.5% | 36.7% | −2.7 pp |
| corruptionPublicDisclosure | 20.1% | 23.0% | **32.6%** | **+12.4 pp** |
| documentsForm | 14.4% | 2.0% | **4.4%** | **−10.0 pp** |
| corruptionCancelled | 13.9% | 3.1% | **2.0%** | **−11.9 pp** |

Rank correlation between the before and after distributions, over 11 codes above 1%:
**+0.636, p = 0.035.**

The correction changes conclusions. `corruptionPublicDisclosure` looks flat raw (23.0%)
but is 32.6% once its low recall (0.67) is accounted for.

### Interpretation and caveats

Four codes move more than 5 points, so the break was not only a change in record-keeping;
what auditors find also shifted, away from defects in tender documents and cancellations
and towards disclosure failures. The correction is unstable where recall is very low:
`contractsWithoutProcurement` (TPR 0.27) and `corruptionUntimely` (TPR 0.17) should not
be read as estimates, and three codes are not estimable at all.

### Conclusion

The violation mix after 2024 is related to the mix before it, but measurably different.

---

## 3. Discovering categories the official list does not have

`analysis/analyses/dasu/05_label_and_discover.py` · C6 §7, §15.2

### Method

Supervised classification can only find the 21 categories it was trained on. To find
categories the 2018 dictionary has no word for, **non-negative matrix factorisation
(NMF)** was run on TF-IDF vectors of the post-break text, with no labels involved. NMF
decomposes the document-term matrix into topics, each a weighted set of terms, and lets
each document load on several topics, which suits a multi-label problem. Each topic was
then compared against the recovered codes: a topic where no official code covers at
least 40% of its documents is a candidate new category.

### Results

Fourteen topics, named from their distinctive terms and the statutes they cite:

| category | documents | share | covered by the 2018 list? |
|---|---|---|---|
| Tender documentation non-compliant | 2,540 | 23.7% | yes |
| Discrepancy notice not issued | 1,419 | 13.2% | no |
| Construction price build-up wrong | 1,040 | 9.7% | no |
| Prices published unreadably | 971 | 9.0% | yes |
| Winner not disqualified | 897 | 8.4% | yes |
| Construction contract terms defective | 601 | 5.6% | **no, best code covers 24%** |
| **Ukraine Facility conditions breached** | 546 | 5.1% | **no, best code covers 31%** |
| Announcement data inaccurate | 503 | 4.7% | yes |
| Auditor request unanswered | 446 | 4.2% | yes |
| Localisation requirement unverified | 417 | 3.9% | no |
| Unjustified off-system contracting | 389 | 3.6% | yes |
| E-catalogue threshold avoided | 369 | 3.4% | yes |
| Expected value justification missing | 356 | 3.3% | no |
| Invalid electronic signature | 242 | 2.3% | no |

### Interpretation

The clearest new category is **Ukraine Facility**, the EU's 2024 financing instrument
for Ukraine: 546 conclusions concern procurement under it, and a code list written in
2018 could not contain it. Construction contracting under Resolution 668 is the second.
The topic names were proposed with an LLM's help from each topic's terms and then
checked by reading; the topics themselves come from NMF, not the LLM.

### Conclusion

A taxonomy frozen in 2018 cannot describe procurement governed by law written in 2024.
That is an argument for re-deriving categories periodically rather than relabelling once.

---

## 4. How many categories does the data actually support?

`analysis/analyses/dasu/10_cluster_validation.py`, `10b_cluster_selection.py`,
`11_topics_kmeans.py` · C7 §6

### Problem

The 14 topics above used a hand-picked number. A chosen cluster count is a free
parameter that can be tuned until the story looks good, so it was tested.

### Method

NMF and k-means were compared on identical TF-IDF features (k-means after reducing
dimensions with truncated SVD), for k from 4 to 24. Each solution was scored on:

- **split-half stability**: fit on two disjoint halves of the data, project both onto
  the full set, and measure agreement with the adjusted Rand index (ARI)
- silhouette
- size of the largest cluster

The k-means run is **fully blind**: the script asserts that no label column reaches the
clustering step, as the professor asked ("do not assume the codes").

### Results

The first verdict was wrong. It picked NMF with k=4, stability 0.911, but that puts 67%
of documents in one cluster, and a solution that is one blob plus crumbs is trivially
stable. A rule excluding solutions whose largest cluster exceeds 30% was added before
looking at which k then won.

| method | k | split-half ARI | largest cluster | |
|---|---|---|---|---|
| NMF | 4 | 0.911 | 67% | excluded: degenerate |
| **k-means** | **10** | **0.794** | 25% | **best admissible** |
| NMF | 16 | 0.684 | 18% | best NMF |
| NMF | 14 | 0.618 | 24% | what was used in §3 |

### Interpretation

- **Stability alone rewards degenerate solutions**; the size rule is essential.
- **The structure is soft.** Across admissible solutions, ARI runs 0.535 to 0.794. There
  is signal but no single number of categories the data insists on.
- k-means is more stable; NMF was kept for §3 because it allows a document to belong to
  several topics.

### Conclusion

The 14 categories are **one readable partition** of the corpus, not *the* number of
violation types that exist. Their value is in the definitions and statute mapping, which
do not depend on k being optimal.

---

## 5. Extracting people and companies from the text

`analysis/analyses/dasu/07_entities_and_links.py` · C6 §13

### Method

Rule-based information extraction over all 22,038 conclusions, using patterns for
Ukrainian full names (`Surname Given Patronymic`), initials (`Surname G.P.`), company
names with legal-form prefixes, and 8-digit EDRPOU codes. Extracted entities were linked
to the 6.26-million-row company owner register.

### Results

| | coverage |
|---|---|
| conclusions naming a person | 22.3% |
| conclusions quoting an EDRPOU | 17.0% |
| **conclusions naming a company** | **68.4%** |
| distinct people | 7,585 |
| people appearing in 2+ monitorings | 1,039 (858 hold a registered company position) |

The first version matched full names only and missed the initials form; adding it
roughly doubled every figure.

### Interpretation and conclusion

Company names are three times more common than person names in the text, so the
productive link is **audit finding → company → owners → other companies** rather than
direct person mentions. Names are used only as join keys; no individual is named in any
output.

---

## 6. Is an LLM worth it? A controlled comparison

`analysis/analyses/dasu/03_classify.py`, `08_llm_offline.py` · C6 §15.5

### Method

An LLM labelled 60 conclusions from the temporal holdout, with DASU's codes hidden. The
TF-IDF model's predictions on the same 60 were computed and stored before the LLM ran, so
the comparison could not be adjusted afterwards.

### Results

| metric | LLM | TF-IDF model |
|---|---|---|
| micro F1 | 0.857 | **0.878** |
| macro F1 | 0.639 | **0.719** |
| precision | **0.904** | 0.867 |
| recall | 0.815 | **0.889** |
| exact label set | 0.733 | 0.733 |

### Interpretation

At n = 60 a gap of 0.021 is noise, so the honest reading is that the LLM is **no better**
on the bulk task. The two differ in character: the LLM is more precise and assigns fewer
codes; the classical model recalls more.

### Conclusion

There is no case for paying for 10,736 API calls when a model trained on our own labelled
data matches it. The classical model was a tested choice, not a default.

---

## 7. Forecasting who AMCU sanctions next

`analysis/analyses/model/pair_risk_model.py`, `model_capacity_sweep.py`,
`size_matched_test.py` · C12

### Problem

Can bidding behaviour in 2019–2022 predict which firms the Anti-Monopoly Committee
(AMCU) rules against for bid rigging in 2023–2026?

### Method

- **Unit:** a pair of firms that bid on the same lot 3+ times (146,415 pairs after
  exclusions). Scored and evaluated per firm.
- **Target:** either firm receives a *new* AMCU decision after 1 January 2023. Firms
  already sanctioned before then are dropped, so the model cannot win by memory. 2,140
  firms qualify.
- **Features (27):** co-bidding behaviour (how often the pair are the only two bidders,
  whether one firm takes every win, the price gap), shared ownership, firm-level win and
  disqualification rates, buyer concentration, and size and activity. Heavy-tailed counts
  logged; a 67%-missing price feature given an explicit missingness flag rather than
  imputed.
- **Leakage control:** behaviour strictly precedes the outcome, and a **three-way
  train/validation/test split partitioned by firm**, so no company appears in two splits
  (asserted in code).
- **Learners:** logistic regression, logistic with all pairwise interactions, random
  forest, gradient boosting at two depths, and two neural networks.
- **Size control:** each sanctioned firm matched to up to three unsanctioned firms of the
  same size (nearest neighbour on bid count and contract value, caliper 0.2 SD), then
  behaviour compared within matched sets.

### Results

| model | firm-level AUC |
|---|---|
| logistic regression | 0.752 |
| logistic + pairwise interactions | 0.751 |
| random forest | **0.762** |
| gradient boosting (stopped at 1–4 rounds) | 0.662–0.730 |
| neural networks | 0.751–0.754 |
| **size and activity only (5 features)** | **0.758** |

After matching on size, size itself scores AUC 0.516 (matching worked) and behaviour
still scores 0.680. But **five of seven behaviour features with a predicted direction
point the wrong way**: sanctioned firms are *less* often the only two bidders and bid in
*more* competitive lots than matched firms never sanctioned.

### Interpretation

Seven learners land within 0.01 of each other and five size variables match all 27
features, so model capacity is not the constraint. The model largely predicts **who AMCU
investigates**, and investigation follows size and competition: AMCU acts where there is
a rival to complain. Bid-submission timing, tested later, added 0.002 AUC.

### Conclusion

Useful as a triage ranking (about 3.5x the base rate in the top 50 firms) and not as a
detector of collusion. This is an informative negative result: the enforcement label
itself is shaped by who gets investigated.

---

## What the professor asked for, and where it is answered

| request | answered in |
|---|---|
| multi-label classification of violation types | §1 |
| precision and recall, not just accuracy | §1, §6 |
| infer categories from descriptions without assuming the codes | §3, §4 (fully blind k-means) |
| check the clustering method properly | §4 |
| train / test / validate, as Peter proposed | §7 (firm-partitioned three-way split) |
| criminal versus administrative | C10, C11: the codes are administrative, and Ukraine produces no criminal bid-rigging convictions |

## Limits

- §1–5 classify **DASU audit findings**, which describe a buyer breaking a procedure
  rule. They are not findings of corruption or collusion.
- Rare codes are not reliably recovered (§1), and their corrected shares are not
  estimable (§2).
- The category structure is soft (§4).
- The forecasting model predicts enforcement, not conduct (§7).

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
