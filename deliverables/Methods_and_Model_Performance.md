# Methods and Model Performance

Mark Crisci · Prozorro integrity research · 12 November 2026

This document explains every method used in the project: what kind of method it is, what it
predicts or measures, the data it uses, how it was tested, and how well it performs. It
covers the work of 5 to 12 November in most detail, and especially the four ideas from the
10 November meeting notes. Every number comes from the project's own scripts, run on the
data described. Write-ups C16 to C20 hold the full results; this document explains the
methods behind them.

## 1. Principles that apply to every method

1. **Test on data the method did not see.** Every model is scored on one of these:
   - a later period (trained before a date, tested after);
   - firms held out of training;
   - an outside label the method never used: AMCU decisions, or DASU audit findings.
2. **Use outside labels, and say what they are.**
   - An AMCU decision is a competition-law finding that firms colluded.
   - A DASU finding is an auditor recording that a buyer broke a procurement rule.
   - Neither is a criminal conviction. Both are shaped by who gets investigated: AMCU acts
     mostly on complaints, and DASU audits tenders it already suspects.
   - So these labels measure "investigated and found", not "corrupt".
3. **No output is a probability of corruption.** Scores rank where to look first.
4. **Report failures.** A method that fails its test is reported, and is not quietly
   replaced. If a better version is chosen *after* a failure on the same test, its numbers
   are labelled optimistic.
5. **Correct for many tests.** When thousands of relationships are tested at once, the
   Benjamini-Hochberg procedure keeps the expected share of false discoveries under 1%.
6. **Exclude what cannot be seen, and say so.**
   - Under martial law Prozorro masks some tenders with zeros: 4.6% of pre-invasion tenders.
   - Secret wartime defence purchases are not published at all.
   - Every result is for what is visible.

## 2. How performance is measured

Each tested method flags some cases. Comparing the flags with the true labels gives four
counts, the **confusion matrix**:

| | flagged | not flagged |
|---|---|---|
| **actually positive** | true positive (TP) | false negative (FN) |
| **actually negative** | false positive (FP) | true negative (TN) |

From these counts:

| measure | formula | plain meaning |
|---|---|---|
| precision | TP / (TP + FP) | if the tool flags something, how often it is right |
| recall = true positive rate (TPR) | TP / (TP + FN) | of everything there is to find, the share it finds |
| F1 | 2 × precision × recall / (precision + recall) | one number balancing precision and recall, 0 to 1 |
| false positive rate (FPR) | FP / (FP + TN) | of the negatives, the share wrongly flagged |
| specificity | TN / (FP + TN) = 1 − FPR | of the negatives, the share correctly left alone |
| accuracy | (TP + TN) / all | share of all cases called correctly; misleading when positives are rare |
| Matthews correlation (MCC) | correlation between flags and labels, −1 to 1 | a fair single number when positives are rare |
| lift | precision / base rate | how many times better than picking at random |
| base rate | positives / all | the share of true positives, the chance level for precision |

Methods that output a score, not only a yes/no, also get:

| measure | plain meaning |
|---|---|
| ROC AUC | the chance a random positive gets a higher score than a random negative; 0.5 is chance, 1 is perfect |
| PR AUC (average precision) | the area under the precision-recall curve; compare it with the base rate |
| Brier score | the mean squared error of the predicted probabilities; lower is better |
| log loss | how surprised the model is by the true outcomes; lower is better |
| calibration | whether events predicted at 30% happen about 30% of the time |
| threshold | the score at which a case is flagged; raising it raises precision and lowers recall |

A threshold labelled "best F1 on test" is chosen on the data it is scored on. It is shown for
reference only, never as a headline.

## 3. The kinds of method used

| family | what it is | where used |
|---|---|---|
| **Logistic regression** | A generalised linear model (GLM) with a binomial family and logit link. It estimates how each input changes the log-odds of an outcome. Fitted by penalised maximum likelihood (L2 penalty), solved with lbfgs (quasi-Newton) or liblinear (coordinate descent). Outputs a probability. | DASU violation codes; who AMCU sanctions next; who wins a lot |
| **Poisson test with false-discovery control** | Counts of wins are compared with the count expected from the supplier's own record elsewhere, using the exact Poisson upper-tail probability, then Benjamini-Hochberg at 1%. No parameters are fitted. | favoured suppliers of a buyer or an officer |
| **Rules** | Fixed conditions, such as "the two bidders share a phone number". No parameters are fitted, so nothing can overfit, and every flag can be explained in one sentence. | review tiers; the company review flag; subcontract and successor links |
| **Statistical comparisons** | Fisher's exact test for two rates; the Mantel-Haenszel test for two rates within strata (so a confounder cannot drive the result) | most "X% vs Y%" results |
| **Compared, not used** | Random forest (400 bagged decision trees); gradient-boosted decision trees (LightGBM); neural networks (scikit-learn multi-layer perceptrons, 1×32 and 64-32 units, trained with Adam, a form of stochastic gradient descent) | tried on the AMCU forecast only; none beat logistic regression meaningfully |
| **Unsupervised** | NMF and k-means topic models of DASU texts, judged by split-half stability (ARI), because there are no labels | finding violation types (C6, C7) |
| **Deterministic joins** | Exact matches on a shared key, such as a court case number | naming convicted people (C18) |

No neural network and no gradient boosting is used in any dashboard tool.

## 4. The 10 November meeting notes: methods and performance

The notes asked four things:

1. a model of winning after a sanction;
2. war-critical industries;
3. a rule for "any dot bigger than this, look into it";
4. a measure of "how unusual is a company".

A fifth test followed from the first: do sanctioned firms come back under a new company code?
Section 4.6 then asks which models are good enough to become tools.

### 4.1 Does a sanction change a firm's chance of winning? (C19 A)

**Question.** Do companies AMCU has found guilty of bid rigging win less afterwards, and is
that because buyers stop choosing them?

**Method.** Logistic regression (GLM, binomial, logit link).

- **Unit:** one competitive bid on a lot where every bidder gave a price.
- **Outcome:** the bid won.
- **Inputs:**
  - the bidder's AMCU status on the day of the bid: never sanctioned; before its first
    decision; within 3 years after a decision; more than 3 years after;
  - whether it was the lowest price;
  - how many bidders were on the lot;
  - the firm's size (its earlier wins);
  - pre-war or wartime.
- **Fitting:** bids are grouped into cells with identical inputs, and the model is fitted
  with the number of bids as weights (identical to fitting every bid separately).

**Two different uses of the same model.**

- **The effect estimate.** The status coefficient, turned into an odds ratio, answers the
  question. Inside the 3-year window a sanctioned firm's odds of winning are **0.76** times
  those of a never-sanctioned firm in the same situation. Against the same kind of firms
  before their decision the ratio is **0.85**. In plain numbers, a cheapest bid wins **47.3%**
  of the time inside the window, against **74.7%** for never-sanctioned firms.
- **The prediction test.** Trained on pre-war bids and tested on 817,284 wartime bids
  (34.6% won), at threshold 0.5:

| | without AMCU status | with AMCU status |
|---|---|---|
| ROC AUC / PR AUC | 0.841 / 0.731 | 0.832 / 0.686 |
| precision / recall (TPR) / F1 | 73.0% / 73.2% / 0.731 | 73.0% / 73.2% / 0.731 |
| FPR / specificity / MCC | 14.3% / 85.7% / 0.589 | 14.3% / 85.7% / 0.589 |
| Brier / log loss | 0.145 / 0.463 | 0.148 / 0.471 |

**What this means.**

- **Sanctions have a real effect** (odds 0.76), but **knowing a bidder's sanction status
  does not help predict winners.** Only 753 priced bids fall inside a sanction window, among
  hundreds of thousands, so the status changes almost no individual prediction.
- **Price decides most awards.** Price position alone reaches AUC 0.795.
- These are different questions. A variable can matter for policy without mattering for
  prediction.

**A second, simple check.** Of 797 firms first sanctioned from January 2021 to April 2025
that bid in the year before:

- 29% still bid the year after;
- 17% still won;
- their wins fell from 14,539 to 818 (−94%).

### 4.2 Do sanctioned firms come back under a new company code? (C19 E)

**Question.** Is the 94% fall real, or do the same people carry on through a new company?

**Method.** Rules plus a statistical comparison. No fitted model. A **successor** of firm F is
a firm new to Prozorro (first bid from 90 days before to a year after F's date) and linked to
F by at least one of these:

- a shared founder or director in the company register (the name carried by 10 or fewer
  companies, so common names do not create false links);
- the same phone number or email on any bid (used by 2 to 5 bidders; a contact used by more
  is a tender agent or accountant and is ignored);
- the same distinctive name core, e.g. «ОЛТЕКС» and «ОЛТЕКС-2».

**Comparison.** People open new companies for ordinary reasons, so the test compares
sanctioned firms with every other firm that also stopped bidding. That is 419 firms
sanctioned around the time they stopped, against 19,250 never-sanctioned firms, with
Fisher's exact test and a comparison within size bands.

**Results.**

| | firms | with a successor | by shared founder/director |
|---|---|---|---|
| sanctioned when they stopped | 419 | 19.3% | 9.8% |
| never sanctioned | 19,250 | 8.2% | 2.3% |

- **2.4 times as often, p = 2e-12.** Within the same size bands it is 19.3% vs 9.0%.
- Of the 797 sanctioned firms, 14.2% have a successor. Successors won 2,602 lots in the year
  after, and with them the firms' wins recover to **23.5%** of the year before, instead of
  5.6% on their own.

**What this means.**

- Most of the fall is real. About a fifth of the lost business moves to linked new firms.
- The pattern is consistent with evading the Article 17 exclusion, but a new firm by the
  same people can be legitimate.
- This is a minimum: a nominee owner, new contacts and a new name are invisible to these
  links.

**Performance language.** This is a comparison of rates, not a classifier, so precision and
recall do not apply. The equivalent is the size of the gap (2.4x) and its certainty
(p = 2e-12).

### 4.3 War-critical industries (C19 B)

**Question.** Where, by industry, do the warning signs concentrate in wartime?

**Method.** Descriptive rates, with no model.

- Each lot is placed in an industry by its CPV code: defence and security; fuel and energy;
  food and agriculture; medical; construction and fortification; vehicles, repair and
  transport; communications and IT; clothing, kit and supplies.
- For each industry, before and during the war:
  - lots where two linked bidders both bid (shared owner, phone or email), per 1,000
    visible lots;
  - wins by sanctioned firms inside their exclusion window, per 1,000 visible lots;
  - the single-bidder share;
  - the share of lots masked under martial law.
- Each rate is divided by the rate for all industries.

**Results (wartime).**

- Linked bidders: clothing, kit and supplies **3.4x** the all-industry rate; food **2.2x**.
- Wins inside the exclusion window: defence and security **2.6x**.
- Single-bidder awards rose from 36.7% of awarded lots before the war to 51.0%.

**Limits.** These are rates, not tests of a model, so there is no precision or recall.
Pre-war, 4.7% of lots were masked (9.4% in defence). In wartime almost nothing is masked,
because sensitive defence purchases are not published at all, so the hidden share cannot be
measured from Prozorro.

### 4.4 "Any dot bigger than this, look into it": calibrated rules (C19 C)

**Question.** Is there a size of dot, or a pattern, that reliably marks a staged pair?

**Method.** Rules scored against an outside label.

- **Population:** all 150,994 pairs of firms that met on 3 or more lots.
- **Label:** AMCU decisions against both firms (1,821 pairs, 1.2%). AMCU never saw these rules.
- **Rules:** every combination of minimum shared lots (3, 5, 10, 20), minimum only-the-two
  share (0, 0.4, 0.6, 0.8), minimum win asymmetry (0, 0.5, 0.8, 0.95), and a tie (any; a
  shared owner, phone or email; a shared owner only).
- **Tiers:** "investigate first" needs 10x lift on 20 or more pairs, "investigate" 5x,
  "watch" 2x.

**Results.**

| rule | flagged | precision | recall (TPR) | F1 | FPR | lift |
|---|---|---|---|---|---|---|
| met on 20+ lots (size of dot alone) | 12,170 | 2.1% | | | | 1.7x |
| alone together on 40%+ of shared lots | 26,883 | 1.8% | | | | 1.5x |
| **INVESTIGATE FIRST**: 10+ lots and a tie | 105 | 12.4% | 0.7% | 0.013 | 0.06% | 10.3x |
| **INVESTIGATE**: a shared owner, phone or email | 492 | 10.4% | 2.8% | 0.044 | 0.30% | 8.6x |
| shared owner only (the 188 pairs) | 188 | 10.1% | 1.0% | 0.019 | 0.11% | 8.4x |
| **WATCH**: 10+ lots, alone together on 40%+ | 5,706 | 3.0% | 9.6% | 0.046 | 3.71% | 2.5x |

**What this means.**

- **The size and shape of a dot alone are weak:** at most 1.7x. A tie is what matters.
- So the rule is not "any dot bigger than this" but "any dot with a tie, and the big ones first".
- **High precision for a rare event, low recall by design.** The rules say where to look
  first. They do not find all collusion, because most sanctioned pairs leave no trace a
  register can see.

### 4.5 "How unusual is a company?": the review-priority flag (C19 D)

**Question.** Can one score per company show where an investigator should look first?

**Method.** A rule-based score, tested forward in time. There are no fitted parameters.

- **First version:** the average of two percentile signals and three ties:
  - winning far above "par" (what a firm no better than its rivals would win);
  - the share of wins with no competitor;
  - a shared-contact tie with a rival;
  - membership of a shared-owner pair;
  - a "quiet pair" (met a rival 10+ times, alone together 40%+).
- **Second version:** the ties only, counted. The published score adds a fourth tie,
  "favoured supplier"; that one is not part of the forward test.
- **Forward test:** signals from bids before 2023 only; the label is a first AMCU decision
  from January 2023 on. The test covers 46,562 firms with 5+ bids and no earlier decision,
  of which 1,627 (3.5%) were later sanctioned.

**Results.**

| | ties only (in use) | first version (failed) | firm size alone |
|---|---|---|---|
| ROC AUC | 0.590 | 0.558 | 0.634 |
| PR AUC | 0.049 | 0.051 | |
| operating point | 1+ ties | top 10% | |
| precision / recall (TPR) | 7.1% / 33.9% | 7.1% / 20.4% | |
| F1 / FPR | 0.118 / 16.0% | 0.106 / 9.6% | |
| lift / MCC | 2.0x / 0.088 | 2.0x / 0.066 | |
| TP / FP / FN / TN | 551 / 7,189 / 1,076 / 37,746 | 332 / 4,325 / 1,295 / 40,610 | |

**What this means.**

- **The first version failed:** it ranked worse than firm size alone. Two of its signals
  did not work. Winning far above par predicted nothing, and firms that mostly win alone
  were sanctioned *less* (1.2% vs 3.8%), probably because AMCU cases start from contested
  tenders and complaints.
- **The ties work as a flag.** Comparing firms of the same size, flagged firms were later
  sanctioned 6.5% of the time against 3.0%. With two or more ties: 13.2%, 3.9x.
- **It is weak as a ranking of every firm** (AUC 0.590 against 0.634 for size), because
  most firms have no tie at all.
- **The second version was chosen after the first failed on the same test,** so its
  numbers are optimistic. A clean check needs AMCU decisions from 2027.
- **It is never a probability of corruption.**

### 4.6 Turning the models into tools: the surprise-award test (C21, 11 November)

**Question.** Can the winner model, which predicts well (AUC 0.841), become a detector? The
idea: a lot won by a bidder the model gave a low chance should carry DASU's award findings
more often.

**Method.**

- The winner model (logistic regression on price position, track record, size and
  crowding) is written as SQL.
- It scores every bid on 347,259 fully priced competitive lots in Snowflake. A lot's chances
  sum to 1.
- The winner's chance is then compared with DASU findings on the 8,328 audited, coded
  tenders.

**Result: negative.**

| label | base rate | model ROC AUC | rule "cheapest bid lost" | model, within cheapest-lost lots |
|---|---|---|---|---|
| either award finding (as first specified) | 28.4% | **0.467** | 0.466 | 0.515 |
| unlawful rejection of a bid | 3.6% | 0.769 | 0.756 | 0.525 |
| a bid that should have been rejected won | 25.6% | 0.426 | 0.426 | 0.510 |

| flag, against unlawful rejection | flagged | precision | recall (TPR) | F1 | FPR | lift |
|---|---|---|---|---|---|---|
| winner's chance under 10% | 637 | 9.3% | 19.8% | 0.126 | 7.2% | 2.6x |
| winner's chance under 20% | 3,245 | 7.5% | 81.2% | 0.137 | 37.4% | 2.1x |
| the cheapest bid lost | 4,133 | 7.1% | **99.0%** | 0.133 | 47.8% | 2.0x |

**What this means.**

- **As specified, the detector fails.** The two findings point opposite ways:
  - when the cheapest bid loses, DASU finds unlawful rejection;
  - when it wins, DASU more often finds the winning bid should have been rejected
    (31.0% vs 20.7%).
- **The plain rule carries the whole signal.** 99% of unlawful-rejection findings had a
  cheaper bid that lost. Within those lots, nothing tested ranks findings further:
  - the model: AUC 0.525;
  - the price premium: 0.511;
  - the amount at stake: 0.468.
- **So the rule is deployed, not the model.** It runs as a queue ranked by amount at stake
  and labelled as ranking money, not likelihood.
- **Selection.** DASU audits suspected tenders, so the 2.0x holds among audited tenders,
  not all tenders.

**The tools built from what works.**

- **Tender X-ray (tab 10).** One tender id runs eight checks, each tile showing its own
  validation number:
  - cheapest bid lost;
  - linked bidders;
  - AMCU history;
  - successor firm;
  - buyer's favoured supplier;
  - officer's favoured supplier;
  - review priority;
  - DASU monitoring.
- **The cheapest-bid-lost queue (tab 10)** sits above it, ranked by amount at stake, with an
  adjustable "any dot bigger than this" line.
- **Batch DASU coding (tab 4).** The DASU code model codes every conclusion left uncoded
  since the end of 2024 (9,726 of 10,736 get a code at 0.5), or any uploaded CSV, with a
  download.

## 5. The work of 5 to 7 November

### 5.1 Who awards to the 188 pairs, and how spread out buyers are (C16 A, F)

**Methods.** Descriptive counts by buyer and region, with each region's share compared with
its normal share. For spread: the top supplier's share of each buyer's contested lots, for
buyers with 20+ such lots.

**Results.**

- Zhytomyr region had **4.3x** its normal share of lots where a pair bid together.
- The median buyer's top supplier holds 11.5% of its contested lots, and only 81 of 10,096
  buyers give half or more to one firm.
- Concentration follows market size: rank correlation −0.67 with the number of firms that
  bid.

**One test.** Within each concentration band, a tender won by the buyer's top supplier
more often carries the DASU finding "a bid that should have been rejected was not". The
Mantel-Haenszel test across bands gives an odds ratio of 1.32, p = 3e-9.

### 5.2 Favoured suppliers at a buyer and at an officer (C16 B, C18 A)

**Method.** Poisson test with false-discovery control.

- **Expected wins** of a supplier at a buyer, or under an officer, are its strength
  everywhere else multiplied by the "par" of its lots here. Par is the sum of 1 ÷ the number
  of bidders: the wins a firm no better than its rivals would get.
- **Flag:** wins at least twice the expected number, with a Benjamini-Hochberg q under 1%.
- **Testing:**
  - the label is AMCU decisions (bid rigging, between firms);
  - the label is DASU's finding that a bid which should have been rejected was not (a buyer
    failing), among audited, coded tenders at the same buyers or officers.

**Results.**

- 371 of 39,582 buyer-supplier relationships are favoured.
- 161 of 13,840 officer-supplier relationships are favoured; 43% of them are invisible at
  buyer level.
- **No link to AMCU** (buyer level 0.9% vs 0.9%, p = 0.71). This fits: favouritism is the
  buyer's behaviour, and AMCU judges firms.
- **Link to DASU:**

| | flagged | precision | recall (TPR) | F1 | FPR | lift | p |
|---|---|---|---|---|---|---|---|
| favoured at a buyer | 251 | 54.6% | 12.0% | 0.197 | 6.4% | 1.4x | 2e-7 |
| favoured by an officer | 121 | 54.5% | 17.6% | 0.266 | 11.3% | 1.3x | 0.01 |

The base rates are high (39% and 43%) because DASU audits tenders it already suspects, so
the lift is modest even at 54% precision.

**Suppliers following officers.** Officers who moved between buyers were confirmed as the
same person by the same name and phone at both. Their former suppliers started winning at
the new buyer 17.7% of the time, against 12.5% for the old buyer's other suppliers (Fisher's
exact test, p = 3e-4). Matching on name alone reverses the result (6.9% vs 10.6%), because
namesakes are different people.

### 5.3 Cheapest or familiar: who wins a lot (C16 C)

**Method.** Logistic regression (GLM, binomial) on grouped bids, trained on pre-war bids and
tested on wartime bids. The diagnostics are those in section 4.1.

**Results.** Price position alone reaches ROC AUC 0.795, track record alone 0.565, and both
with size and crowding 0.841. The cheapest newcomer loses about one time in three; the
cheapest familiar firm, 5 to 7%.

### 5.4 Sole traders, shared contacts and subcontract chains (C17)

**Methods.**

- **Sole traders** are recognised by their 10-digit personal tax code. They are matched to
  the state register of sole traders by full name, and only names on exactly one register
  record are used.
- **Shared contacts:** the same phone (last 9 digits) or email on two bids for the same lot,
  ignoring contacts used by more than 5 bidders.
- **Subcontract links:** the winner's declaration names a rival from the same lot, by code
  or name. Codes are counted only if they belong to a real company or bidder, because
  8-digit CPV product codes had first been miscounted as companies.

**Results** (pairs that met on 3+ lots, against AMCU decisions on both firms):

| contact-linked pairs | both sanctioned | not linked |
|---|---|---|
| company and company (142) | 20.4% | 1.1% (p = 3e-28) |
| company and sole trader (158) | 13.3% | 0.6% |
| sole trader and sole trader (211) | 9.5% | 0.8% |

### 5.5 Naming convicted people lawfully (C18 C)

**Method.** A deterministic join. NAZK's corruption register publishes each convicted
person's name with the court case number, and joining on that number names the defendant in
the court verdict. There is no prediction and no error rate: a match is exact or absent.

**Result.** 288 of the 1,157 procurement convictions are named.

## 6. The earlier models, scored the same way (C6, C12)

### 6.1 DASU violation codes (C6, and the dashboard version)

**Method.** One logistic regression per violation code, on TF-IDF text features. The full
model uses word and character n-grams; the dashboard version uses word n-grams only. Trained
on 9,264 conclusions before 1 October 2023 and tested on 2,038 later ones, scored per
(conclusion, code), at threshold 0.5.

| | full model | dashboard version |
|---|---|---|
| ROC AUC / PR AUC | 0.987 / 0.903 | 0.984 / 0.873 |
| precision / recall (TPR) | 82.1% / 85.6% | 77.7% / 86.5% |
| F1 micro / macro | 0.838 / 0.690 | 0.819 / 0.697 |
| FPR / MCC | 1.59% / 0.824 | 2.38% / 0.802 |
| Brier / log loss | 0.021 / 0.080 | 0.032 / 0.134 |
| exact label-set match / at least one code right | 0.648 / 0.926 | 0.586 / 0.932 |

This is the strongest model in the project.

### 6.2 Who AMCU sanctions next (C12)

**Method.** Logistic regression on 27 features of co-bidding pairs.

- **Data:** behaviour from 2019 to 2022; decisions from 2023 to 2026.
- **Split:** firm-partitioned 60/20/20, with the test set (3,956 firms, 17.6% later
  sanctioned) used once. A firm's score is its highest pair score.
- **Operating point:** the top 10% of firms.

| | logistic regression | gradient-boosted trees |
|---|---|---|
| ROC AUC / PR AUC | 0.752 / 0.382 | 0.718 / 0.308 |
| precision / recall (TPR) / F1 | 48.5% / 27.6% / 0.352 | 37.1% / 30.6% / 0.336 |
| FPR / MCC / lift | 6.3% / 0.271 / 2.8x | 11.1% / 0.212 / 2.1x |
| Brier / log loss | 0.209 / 0.603 | 0.144 / 0.461 |

**Seven learners on the same split** (firm AUC / average precision):

| learner | firm AUC / average precision |
|---|---|
| logistic regression | 0.752 / 0.382 |
| with all interactions | 0.751 / 0.382 |
| random forest | 0.762 / 0.409 |
| shallow boosting | 0.662 / 0.252 |
| deep boosting | 0.730 / 0.359 |
| neural net 1×32 | 0.754 / 0.402 |
| neural net 64-32 | 0.751 / 0.385 |

**What this means.**

- **The limit is the label, not the algorithm.** Five size features alone reach AUC 0.758.
- **The probabilities run high** (Brier 0.209), because the logistic model was fitted with
  class-balanced weights. It is used to rank, not to read off a probability.
- **A leak was found and fixed while scoring.** The saved score file had labelled the 83,012
  pairs that straddle two splits as "test". The numbers here use the true test set.

## 7. Which results are on the dashboard

| dashboard | method | performance shown |
|---|---|---|
| tab 1 Linked bidders | rules: shared owner, phone or email; industry filter | tiers and their precision (tab 3, tab 9) |
| tab 2 AMCU check | full history lookup; people and contacts behind each bidder; sanction effect; successor list | odds ratio 0.76; 2.4x successor comparison |
| tab 3 Quiet markets | calibrated tiers | precision, lift per tier |
| tab 4 DASU codes | logistic regression per code (dashboard version); one text or a batch (the uncoded backlog, or an upload) | full diagnostics on tab 9 |
| tab 5 Registers | joins; review and successor badges | |
| tab 6 Favouritism | Poisson test, buyer and officer level | DASU precision and lift |
| tab 8 Review priority | rule-based flag, forward-tested | AUC, precision, recall, lift |
| tab 9 Model performance | every model and rule | confusion matrix, all measures, ROC and precision-recall curves, calibration, per-code DASU results, the learner comparison |
| tab 10 Tender X-ray | every rule and test on one tender; the cheapest-bid-lost queue | each check's validation number on its tile; the queue's 99% recall, 2.0x (C21) |

## 8. Limits that apply throughout

- **The labels are enforcement and audit outcomes.** They are shaped by who complains and
  what gets audited. A method that predicts them well may be predicting enforcement, not
  wrongdoing. The AMCU forecast's dependence on firm size shows this most clearly.
- **Low recall is expected.** Careful actors use nominee owners, separate contacts and new
  names, and none of these leaves a trace these methods can see.
- **What is not published cannot be measured.** That covers masked tenders, secret defence
  purchases, and subcontracts after the award.
- **Post-hoc choices are labelled.** The review flag's second version, and every "best F1
  on test" threshold, are optimistic.

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
