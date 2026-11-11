# Contribution 3, is the model learning collusion, or one regulator's house style?

**Date:** 2026-10-07 · **Status:** `reproduced`, local only, no warehouse access needed.
**Addresses referee issue R7** (enforcement selection untested, performance not broken out by
regional office, no leave-one-office-out).

Scripts: `data/amcu/per_office_test.py`. Output: `data/amcu/per_office_results.csv`.

---

## The objection

AMCU is not one body. It is a central committee plus regional inter-oblast territorial
departments, 58 raw spellings in the rebuilt register, 45 distinct offices after normalisation.
They do not investigate alike. If the model's ranking only works where the training labels came
from, it has learned an enforcement style, not coordination, and the referee is right that the
paper's outcome variable is contaminated.

## What is actually testable, and what is not

A true leave-one-office-out **retrain** needs `firm_features_<origin>.parquet`. Those are written
by the `build` stage into a cloud run directory and are **not in the repository**, so the retrain
cannot be run here. Stating otherwise would be fiction. `unavailable`.

What is on disk is the committed v3.4 score files and the rebuilt register with a normalised
office attached to every decision. That supports a test that does not need retraining at all:

1. per-office detection at the test origin;
2. each office's exposure in the **training** label windows;
3. the correlation between the two. If the model had learned office-specific style, offices that
   supplied many training positives would be detected much better than offices that supplied
   few. That is a directional prediction R7 makes and it can be checked;
4. offices with **zero** training exposure, which are a genuine held-out-office test.

Origins follow `config/study.yaml`: train on 2018-12-31, 2019-12-31, 2020-12-31 with 2-year label
windows; test origin 2022-12-31 with labels to 2026-09-21. Firms sanctioned on or before the test
origin are seeds and are dropped, as `build.py` does. Positives are attributed to the office that
issued the firm's **first** post-origin decision, matching the pipeline's `first_decision` logic.

## Result 0: "45 offices" is misleading, eight offices carry the whole label set

| | |
|---|---|
| Normalised offices in the register | 45 |
| Offices with any training exposure | 42 |
| Offices with **≥ 10 test positives inside the screened population** | **8** |
| Test positives covered by those 8 offices | 1,759 of 1,764 (99.7%) |

So the per-office analysis R7 asks for has eight cells, not 45, and 37 offices are too thin to
say anything about. That is a limit on the test, and it is also a finding: a leave-one-office-out
design over 45 offices would be reporting noise for 37 of them. The eight are six regional
inter-oblast departments plus two central-level bodies.

**And the eight are structural, not a threshold choice.** Lowering the floor from 10 positives to
5, and then to 3, returns **exactly the same eight offices** every time. The other 37 have zero,
one or two test positives inside the screened population. There is no floor at which a
leave-one-office-out design has more than eight usable folds.

## Result 1: detection does not track where the training labels came from

Lift here is the share of an office's positives landing in the model's top score decile, divided
by 0.10. A lift of 3.0x means that office's positives are three times more likely to be in the
top decile than chance.

| Model | Offices | Spearman(training positives, test lift) | p |
|---|---|---|---|
| `M2_identity` | 8 | **−0.762** | 0.028 |
| `M1c_cri` | 8 | −0.548 | 0.160 |
| `M3b_no_identity` | 8 | −0.452 | 0.260 |
| `M1_screens` | 8 | −0.190 | 0.651 |
| `M1_lr` | 8 | −0.190 | 0.651 |
| `M0_activity` | 8 | +0.357 | 0.385 |

Median ρ across models: **−0.321**.

Repeating the same test with **median percentile rank** as the outcome instead of top-decile lift
- a more stable statistic on small groups, gives a cleaner null: ρ of −0.50, −0.33, −0.17, −0.02,
+0.14 and +0.38 across the six models, **median −0.095**, and **not one of them significant**
(smallest p = 0.21). That is the number to quote. The top-decile-lift version above is noisier
because a share computed on 96 positives moves a lot for one firm.

R7's directional prediction is a **positive** correlation. Five of six models give a negative
one, and the pooled median is negative. There is no evidence here that the ranking works best
where the training labels were densest.

**Do not over-read the one significant cell.** `M2_identity` at p = 0.028 is one test out of six
on eight points; at that multiplicity a single p below 0.05 is close to what chance produces, and
a correlation over eight offices has very wide confidence. It also disappears under the more
stable outcome measure (ρ = −0.50, p = 0.21). The defensible statement is the null one:
**per-office detection is unrelated to that office's training volume**, which is what R7 needed
ruling out. Nothing here supports a claim in the opposite direction either.

## Result 2: the two central-level bodies are the best-detected, not the regional ones

Shares of positives in the top decile, `M1_lr`:

| Office (normalised) | Test positives | Training positives | Median pct rank | Top-decile share | Lift |
|---|---|---|---|---|---|
| так амку (central) | 114 | 76 | 0.888 | 0.491 | **4.91x** |
| амку (central) | 96 | 97 | 0.892 | 0.479 | **4.79x** |
| південно-східне | 221 | 73 | 0.834 | 0.344 | 3.44x |
| південне | 171 | 17 | 0.796 | 0.339 | 3.39x |
| північне | 312 | 114 | 0.799 | 0.298 | 2.98x |
| східне | 297 | 106 | 0.794 | 0.286 | 2.86x |
| західне | 364 | 134 | 0.787 | 0.277 | 2.77x |
| південно-західне | 184 | 30 | 0.786 | 0.277 | 2.77x |

The pattern holds in every model: the two central bodies sit at 3.5–4.9x and the six regional
departments cluster at 2.1–3.6x. The central committee takes the large, multi-firm, systematic
cases, and those are the ones the behavioural features find. This is a substantive result for the
paper, the screen is most useful for the cases that matter most, and it is the opposite of the
failure mode R7 describes.

Note also that the **spread across offices is narrow**: 2.77x to 4.91x in `M1_lr`, against an
overall 3.21x. No office is anywhere near chance. A model keyed to one office's style would show
one or two offices far above the rest and the remainder near 1.0x.

## Result 3: the zero-exposure held-out test does not exist in usable form

Of the eight offices with enough positives, **all eight have non-zero training exposure** (17 to
134 training positives). The three offices with zero training exposure are all below the 10-positive
floor. So the clean held-out-office test is `unavailable` on this label set, and the correlation in
Result 1 is the strongest available substitute.

## What this does and does not establish

- **Establishes:** per-office detection at the F1 origin is not a function of that office's
  training volume, and no office is poorly served. Both are necessary conditions for R7 to be
  answered, and both hold.
- **Does not establish:** that a model retrained without an office would still find that office's
  cartels. That is the sufficient test and it needs `firm_features_*.parquet`.
- **Eight cells.** Every statement above rests on eight offices. The correlation is weakly
  powered and is reported as a null, not as a positive finding in the other direction.
- **The office attribution is the first post-origin decision only.** Firms sanctioned by more than
  one office are attributed once.
- **Enforcement intensity collapsed during the invasion.** The rebuilt register carries 662
  decisions in 2021, **199 in 2022**, and 623 in 2023. The F1 test window opens on 2022-12-31 so
  this sits just outside the label window, but any origin inside 2022 is drawing on a year when
  the regulator issued a third of its normal volume. That belongs in the threats table.

## To close R7 properly

Ask Matt for the `build` stage output, `firm_features_2018-12-31.parquet` through
`firm_features_2023-12-31.parquet`, or just the F1 pair, and the leave-one-office-out retrain
becomes a few hours of work using the eight offices above as folds. Nothing else is missing.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
