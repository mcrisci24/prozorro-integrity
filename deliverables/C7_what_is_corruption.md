# C7. What the violation codes actually mean, and how much of the market is adjudicated

Answers to the meeting notes of 15 October 2026, item by item.

| meeting item | answer | section |
|---|---|---|
| Verify what corruption is corruption; take 3 and read Matt's description | none of the 21 codes names a criminal act | 1 |
| Criminal corruption or administrative paperwork? | administrative; 59.3% gatekeeping, 27.6% paperwork, 13.2% access | 2 |
| Out of total bids, what percentage are corruption convictions? | 3.8% of firms, 9.3% of bids, 11.7% of money | 3 |
| Are 99% of Ukrainian companies corrupt, or is it structural? | no; floor of 3.8%, and the caught are large repeat incumbents | 4 |
| Check methods for clustering and proper methods | k=14 was arbitrary; k-means k=10 is the validated choice | 6 |
| Multi-label problem: more than one label per case | already handled, 1.56 codes per conclusion pre-break | 10 |
| Peter's forecasting idea: train, test, validate; precision and recall | done on DASU at 0.836 micro F1; three-way split still owed | 10 |
| Unlabelled: do not assume a code, infer the category from the description | done, fully blind, k-means k=10 | 6, 10 |


---

## 1. Take three codes and read what they mean

`reproduced` · `data/dasu/09_code_semantics.py` · `code_semantics.csv`

The authoritative source is the Prozorro standards repository, file
`monitorings/monitoring_violation_type.json`, which carries an official English and
Ukrainian title for each of the 21 keys. It is what the DASU cabinet writes against and
what the audit API validates against, it has 21 keys, and it has not changed since June
2024. Saved locally at `data/reference/monitoring_violation_type.json`.

| code | official English title | assignments |
|---|---|---|
| `corruptionAwarded` | "Rejection of bids that are subject to rejection in accordance with the law" | 15,425 |
| `corruptionBiddingDocuments` | "Tender documentation is not compiled in accordance with the requirements of the law" | 15,888 |
| `corruptionDescription` | "Violation of the procedure for determining the subject of procurement" | 1,025 |

**A translation warning on the first one.** The official English reads as though the
violation is *rejecting* bids. The Ukrainian is `Не відхилення тендерних пропозицій`, the
**failure** to reject bids that should have been rejected. The English title inverts the
meaning, and this is the second most common code in the corpus. Anyone working from the
English alone has it backwards.

The third is the plainest illustration of what these codes are. `corruptionDescription`,
1,025 assignments, is **a CPV classification error**: the buyer described the subject of
procurement at the wrong digit of the Common Procurement Vocabulary. That is a filing
mistake, and it sits in a field whose keys begin with the word "corruption".

---

## 2. Is this criminal corruption, or administrative paperwork?

**Administrative. All 21 of them.**

Reading every official title, **none names a criminal act.** No bribery, no kickback, no
embezzlement, no abuse of office. Each one describes a breach of the procurement law by
the contracting authority.

The `corruption` prefix is **a key-naming convention in the Prozorro API schema**. It is
not a legal characterisation and it is not DASU's word for what it found. Three
consequences follow, and they apply to every sentence written about this data:

- A DASU `violationType` attaches to **the buyer**, not the supplier. It says a
  contracting authority broke a rule. It says nothing about the firm that won.
- It is an **auditor's desk finding**, not a court judgment.
- **The AMCU register is a different instrument and must not be pooled with it.** An AMCU
  decision finds anti-competitive concerted actions between *firms* under competition
  law: substantive conduct, adjudicated, appealable to a court. That is the register for
  anything described as collusion. DASU codes are not evidence of collusion.

### The 21 classified by what kind of failure they describe

| class | what it means | assignments | share excluding `other` |
|---|---|---|---|
| **gatekeeping** | the authority applied, or failed to apply, a rule determining who stays in or who wins | 35,467 | **59.3%** |
| **paperwork** | a document missing, late, misformatted or misclassified; no decision about who wins | 16,512 | **27.6%** |
| **access** | the competitive procedure was avoided or misused, so the question is whether there was a contest at all | 7,874 | **13.2%** |

`other` adds a further 25,381 assignments, 29.8% of all of them, and is unclassifiable by
construction.

**What this means for the project.** Gatekeeping is where favouritism would show up if it
were present, and it is the majority of coded findings. But "where favouritism would show
up" is not "favouritism was found". The honest framing for every DASU-derived result is
*detected procedural irregularity by a buyer*, and the word corruption should not appear
in a sentence about these codes without that qualification.

It also narrows the modelling target usefully. A model predicting the paperwork class is
predicting administrative competence. Only gatekeeping and access are plausibly about who
gets public money and why.

---

## 3. What share of bidding is actually an adjudicated finding?

`reproduced` · `data/amcu/base_rates.py` · `base_rates.csv`

Using the AMCU register, the one that adjudicates conduct between firms:

| denominator | with an AMCU finding | total | share |
|---|---|---|---|
| firms | 2,237 | 58,675 | **3.8%** |
| lot-bids placed | 185,705 | 2,001,011 | **9.3%** |
| lots won | 70,833 | 814,175 | **8.7%** |
| UAH won | 160.1b | 1,364.1b | **11.7%** |

**The spread between those rows is the finding.** Sanctioned firms are 3.8% of firms but
11.7% of the money. They are larger and far more active than the median bidder: median 20
lot-bids against 9, and median 4.44m UAH won against 722k, a **6.1x gap in value**. A
count of firms and a share of spending are not interchangeable, and quoting whichever is
larger is how a modest number becomes a headline.

---

## 4. Are 99% of Ukrainian companies corrupt, or is this structural?

**On the only adjudicated evidence available, no.** 96.2% of firms in this population
have never had an AMCU finding, and 88.3% of the money went to firms that never have.

But that is a rate of **being caught**, not a rate of conduct, and the gap between them is
unmeasured. AMCU opens cases on complaint or referral, so the register is a sample of
collusion that was both detected and proven. DASU monitors a selected slice. The unaudited
remainder is unlabelled, not clean.

The defensible statement is therefore a floor: **at least 3.8% of bidding firms,
accounting for at least 11.7% of awarded value, have an adjudicated bid-rigging finding.**
Anything stronger needs an estimate of the detection rate, which this project does not
have.

**On the structural question**, the data supports a narrower and more interesting version
than "is everyone corrupt". Three things already measured point the same way:

- The firms that get caught are **large, active, repeat players**, not fly-by-night
  shells. 98.82% are real registered companies, and the highest-scoring firms are *more*
  likely to be properly registered, not less.
- **18.1% of sanctioned firms have more than one** AMCU decision, up to 11 against a
  single firm. Enforcement is not deterring the firms it reaches.
- Enforcement intensity moves **against** detection: DASU violations per monitoring fall
  as the model's signal rises, rank correlation -1.000 across 8 of 8 models.

That is a picture of rules enforced thinly and unevenly against established incumbents,
rather than a criminal fringe operating at the margin. It is a hypothesis the data is
consistent with, not one it proves. Testing it properly needs a measure of enforcement
capacity by region and year that we do not have.

---

## 5. Still open from the meeting

**Three-way train, test, validate.** The pipeline currently uses a two-way temporal
holdout, training before 2023-10-01 and testing after, reporting micro F1 0.836. A third
held-out slice is needed before any threshold or hyperparameter is tuned against the test
period, otherwise 0.836 is optimistic by an unknown amount. No tuning has been done
against it yet, so the number stands for now, but the split should be rebuilt before any
is.

**Anna's typology.** Still absent. Note that `typology_codes.yaml` in the research master
repo is **not** it: that file maps DASU codes onto five ledger routes for a different
paper and defines nothing.

---

## 6. Was 14 the right number of topics? No, and nothing is

`reproduced` · `data/dasu/10_cluster_validation.py`, `10b_cluster_selection.py` ·
`cluster_validation.csv`, `cluster_selection.csv`

Stage 5 ran NMF with `n_components=14`. Nobody chose 14 for a reason, which is a fair
hit: a hand-picked cluster count is a free parameter that can be tuned until the story
looks good. The grid below compares NMF against k-means on identical features across k
from 4 to 24, each scored on split-half stability (fit on two disjoint halves, project
both onto the full set, compare with the adjusted Rand index), silhouette, and how
lopsided the partition is.

**The first verdict the script printed was wrong, and the way it was wrong is the
lesson.** It picked k=4 because its stability was the highest on the grid at 0.911. But
k=4 puts 67% of the documents in one cluster, and a clustering that is one blob plus
crumbs is trivially reproducible: almost any two fits agree about the blob. **Stability
on its own rewards degeneracy.** A rule excluding partitions whose largest cluster
exceeds 30% was added, stated before looking at which k then won.

| method | k | split-half stability | silhouette | largest cluster | |
|---|---|---|---|---|---|
| NMF | 4 | 0.911 | +0.150 | 67% | degenerate |
| NMF | 6 | 0.866 | +0.108 | 46% | degenerate |
| **KMeans** | **10** | **0.794** | +0.110 | 25% | **best admissible** |
| NMF | 16 | 0.684 | +0.100 | 18% | runner-up |
| KMeans | 8 | 0.691 | +0.106 | 41% | degenerate |
| **NMF** | **14** | **0.618** | +0.116 | 24% | **what was used** |
| NMF | 20 | 0.612 | +0.114 | 16% | |
| NMF | 8 | 0.598 | +0.075 | 21% | |
| NMF | 24 | 0.572 | +0.118 | 10% | |
| NMF | 12 | 0.556 | +0.104 | 28% | |
| NMF | 10 | 0.535 | +0.095 | 29% | |

**Three conclusions, none of them flattering and all of them usable.**

1. **k=14 is admissible but arbitrary.** It sits 0.065 below the best admissible NMF
   solution, k=16. Any k between 8 and 24 would have been about as defensible.
2. **The topic structure is soft.** Across the admissible grid, stability runs 0.535 to
   0.794. An adjusted Rand index around 0.6 means two fits on disjoint halves agree only
   moderately. There is signal, but there is no sharp number of clusters the data
   insists on, and any write-up claiming to have found *the* categories is overclaiming.
3. **k-means is the more stable method** over most of the admissible range, peaking at
   k=10 with ARI 0.794. NMF was kept because it is additive, so a document can load on
   several topics, which matches a multi-label problem. That is a defensible choice but
   it is a choice, and it costs stability.

**What this changes.** The 14 categories must be described as **one readable partition of
the corpus**, not as the number of kinds of violation that exist. Their value is in the
named definitions and the statute mapping, and neither of those depends on k being
optimal. The coverage figures derived from them, 10.7% on the reproducible test and 43.0%
on the judgement test, should be read as properties of this partition rather than of the
corpus.

---

## 7. Can we compare against non-Ukrainian or internationally owned businesses?

`reproduced` · `data/amcu/foreign_bidders.py` · `foreign_bidders.csv`

Before sourcing anything external, the obvious check is whether Prozorro already
identifies foreign bidders. It does: every bid carries
`tenderers[0].identifier.scheme`, which names the registry that issued the identifier.
`UA-EDR` is the Ukrainian state register; anything else is a foreign registry.

| | firms | lot-bids | win rate |
|---|---|---|---|
| UA-EDR, Ukrainian legal entity | 96,412 | 2,292,868 | 40.5% |
| **any other scheme, foreign** | **383** | **2,275** | **23.3%** |

**Foreign bidders are 0.099% of lot-bids.** One tenth of one percent, 383 firms across 57
registries, the largest single group being 28 Chinese firms with 240 bids. Switzerland,
Czechia, the Netherlands, Poland and Belarus follow, each with roughly 100 to 220 bids.

**There is no foreign comparison group inside Prozorro.** 383 firms spread over 57
countries cannot support a comparison of bidding behaviour, collusion rates or anything
else. The one thing the slice does show is that foreign bidders win far less often when
they do bid, 23.3% against 40.5%, which is interesting but rests on 2,275 bids and could
be composition, sector or language as easily as anything else.

**A data-quality warning that matters beyond this question.** Do not use the bidder
country field. It is free text and it is dirty: five rows carrying the values `0000000`,
`1` and `УКРАИНА`, the Russian spelling of Ukraine, together account for **62,385
lot-bids, 2.72% of the whole corpus**, and they are not all Ukrainian-scheme rows. Any
analysis that filters on `countryName` will silently pick up tens of thousands of
misfiled domestic bids. The identifier scheme is structured and is the field to use.

### On external databases

Given 0.099%, acquiring a foreign procurement dataset to compare against is not worth it.
A cross-national comparison would be comparing two different procurement systems, not
two groups within one, and the Ukrainian side of it would be 383 firms.

The useful version of the international question is different and is worth doing:
**which Ukrainian-registered firms have foreign parents.** That is a property of the
domestic population, not a separate population, and it is answerable. The state register
carries foreign owners, though the match is harder than it looks because names are
transliterated into Cyrillic: Latin-letter matching alone finds 8,955 owner rows, and
adding the Cyrillic renderings of foreign legal forms brings it to 31,294 rows over
26,641 firms, about 0.5% of owner records. That regex is currently noisy, false-positiving
on strings like `ЛІЦЕНЗІЯ АБ`, and needs tightening before use.

The cheapest external source worth adding is **GLEIF**, the global LEI register, which is
free, open, and carries direct and ultimate parent relationships. That would turn
"this owner name looks foreign" into "this firm has a parent in this jurisdiction".
OpenOwnership is worth a coverage check for Ukraine. EU TED is the real cross-country
comparator but is a project rather than a task, and on these numbers it would not answer
the question that was asked.

---

## 8. The two registers are different instruments, and only one is about corruption

`reproduced` · `data/reference/monitoring_violation_type.json`,
`data/amcu/amcu_decisions_court.csv`

This section exists because the project has been treating two datasets as if they
measured the same thing. They do not, and almost every claim in the work depends on
which one is underneath it.

### Nobody calls the DASU codes corruption. Not even in English.

Checked against all 21 entries of the official dictionary:

| | count |
|---|---|
| codes whose **Ukrainian** title contains `корупц` | **0 of 21** |
| codes whose **English** title contains `corrupt` | **0 of 21** |
| codes whose **JSON key** begins with `corruption` | **12 of 21** |

So this is not a Ukrainian usage, and it is not a translation artefact. Both
human-readable titles, in both languages, avoid the word entirely. It survives only in
the variable names a Prozorro developer chose. `corruptionDescription` is titled
"Violation of the procedure for determining the subject of procurement" in English and
the equivalent in Ukrainian; the only place the word corruption appears is the key.

Anyone who built an analysis by reading the key names, as this project did at the start,
inherited a claim that neither the regulator nor the schema's own documentation makes.

### What each register actually records

| | **DASU** `violationType` | **AMCU** bid-rigging register |
|---|---|---|
| legal instrument | procurement law, Art 8 monitoring | competition law, anti-competitive concerted actions |
| who is found at fault | **the buyer**, a contracting authority | **the firms**, two or more of them |
| what is alleged | a rule was broken | firms coordinated to distort a tender |
| is intent part of the finding | no | **yes, concerted action is the offence** |
| decided by | an auditor, at a desk | an adjudicating collegium, appealable to court |
| appealable | in practice rarely | 424 of 6,929 rows carry a court outcome |
| violation types recorded | 21, until Oct 2024 | **none, there is only one offence** |
| scale | 76,000 monitorings | 1,774 decisions, 4,859 firms |

**The asymmetry that matters.** A DASU finding says an authority failed to follow a
procedure. It attaches to the buyer, it says nothing about the supplier who won, and it
makes no claim about why. An AMCU decision says specific firms coordinated with each
other to rig a tender. Coordination is the offence, so intent is not an inference laid on
top of the finding, it is the finding.

That is why the DASU codes cannot carry the word corruption and the AMCU register can.

### So can we label types of corruption on the AMCU data?

**Not from the register as it stands.** I checked its structure: ten columns, being
decision number, date, AMCU body, firm name, EDRPOU, court case, court outcome, source
file, normalised body, and derived court status. **There is no type field, and there is
no text field.** There is nothing to classify.

This is not an oversight in our extract. The register is a list of firms found to have
committed one offence, so a type column would have one value. Where DASU had 21 codes and
stopped filling them in, AMCU never had any.

**Three routes to a typology exist, in increasing order of effort and value.**

1. **Fetch the decision texts.** AMCU publishes reasoned decisions, and they describe the
   mechanism: rotation, cover bidding, market allocation, shared preparation of bids. We
   hold only the parsed summary tables, not the documents. 1,774 decisions is a small
   enough corpus to fetch and read, and it is the only route that yields types the
   regulator itself asserted.
2. **Derive the type from behaviour instead of from a label.** We have already done this
   once. The cover-bidding work took 150,994 pairs and measured three signatures, and
   found that commonly-owned pairs are the only two bidders on a median 60% of their
   shared lots against 15.4% for everyone else. That is a mechanism identified without
   any label naming it. It is weaker evidence than a regulator's finding and stronger
   evidence than a code someone typed into a form.
3. **Ask Anna.** Her typology is still the missing document and would give a structure to
   map both of the above onto.

### Can we build the predictive model on AMCU instead?

**A screen, yes, and it is the right foundation. A corruption predictor, no.**

**Why AMCU is the better base.** The label means what you want it to mean: adjudicated
coordination between firms. It attaches to the firm, which is the unit you want to score.
It is appealable, so there is a check on it. And the screening approach already works
against it: pairs sharing a rare owner contain two AMCU-sanctioned firms at **10.1%
against a 1.2% base rate, an 8.4-fold enrichment at p = 2.8e-12**. That is a screen with
a measured hit rate, validated against a register the screen never saw.

**Four limits, and none of them is fatal to a screen.**

- **Positive-unlabelled, not positive-negative.** 96.2% of firms have no AMCU finding and
  almost all of them are innocent, but some are undetected. Train a plain classifier on
  this and it learns to separate caught from everyone, which is not the target. PU
  learning methods exist and should be used explicitly rather than ignored.
- **Selection on detection.** AMCU opens cases on complaint or referral, so the positives
  over-represent sectors with active complainants and regions with capacity. A model
  trained on them inherits that geography.
- **Timing.** Decisions run 2018 to 2026 while the bidding extract ends in 2022. Any
  model must be trained and scored with an explicit date boundary or it will use the
  future to predict the past, which is the failure mode that produced the earlier
  registration-timing artefact.
- **The known ceiling.** Pair-level ROC is 0.573 and only 50.7% of positives are
  reachable at pair level at all. The ownership and cover-bidding features are new and
  should lift this, but nobody should promise a large lift before measuring it.

**What to build, concretely.** Score firm pairs, not firms, because the offence is
between parties and the strongest features we have are pairwise: shared rare owner,
recurring co-bidding, the win split over shared lots, the share of those lots with
exactly two bidders. Train with a date cut, hold out a validation slice before tuning
anything, and report **precision at the top of the ranking** rather than AUC, because the
only question a government user asks is whether the first hundred cases are worth opening.

**What not to promise.** Not a probability that a firm is corrupt. The label is
adjudicated detection, not conduct, so the output is "resembles pairs that were caught
and proven", and the honest name for it is a referral queue.

### What to say about all this in one line

The DASU data measures whether buyers followed procedure and the word corruption in it is
a developer's variable name; the AMCU data measures whether firms colluded and is the only
one of the two that can support a model about collusion, as a ranked referral queue with a
measured hit rate rather than a corruption probability.

---

## 9. Where each dataset came from

| | DASU monitorings | AMCU bid-rigging register |
|---|---|---|
| source | `PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS` | data.gov.ua open data portal |
| how we got it | Matt's Snowflake warehouse | downloaded by `analysis/amcu/fetch_amcu.py` |
| form on arrival | 76,000 JSON documents, one per monitoring | 264 Excel snapshots, 144 retrieved |
| what we did to it | extracted, redacted, modelled | parsed, deduplicated, court outcomes classified |

Two things worth noting. The DASU table is named `INCOMPLETE_RAW`, which is the
warehouse's own warning and should be treated as one. And the AMCU download lost **84 of
264 snapshots to data.gov.ua throttling**, so the register we hold is a large subset
rather than the whole thing; `fetch_amcu.py` is resumable and the gap is recoverable.

---

## 10. Labelling types of corruption: why DASU worked and AMCU cannot, yet

This is the professor's actual request, so it is worth separating what was already done
from what is being asked for now.

### What was already done, and why it worked

The DASU relabelling is exactly this task, completed. 11,301 conclusions from before
October 2024 carry official violation codes. 10,736 from after carry none. A model
trained on the labelled period and applied to the unlabelled one recovers codes at
**0.836 micro F1** on a temporal holdout, and 87.1% of the unlabelled set now carries at
least one code.

**It worked because the labels existed in the past.** DASU recorded types for six years
and then stopped. That is label *recovery*: the answer key exists, it just stops partway
through, so you can train on the part that has it and score yourself honestly on the part
you held back.

**Multi-label was not the obstacle.** The pipeline is multi-label throughout: the
pre-break mean is 1.56 codes per conclusion and the recovered mean is 1.44. A document
can carry documentation defects and a failure to reject at the same time, and the model
handles that with one-vs-rest classification. The meeting note about firms carrying
several types is a real property of the data and is already accommodated.

### Why the same method cannot be transplanted to AMCU

**The AMCU register has no types, and has never had any.** I checked its structure and
its raw source:

- the parsed register has **ten columns**: decision number, date, AMCU body, firm name,
  EDRPOU, court case, court outcome, source file, normalised body, derived court status.
  None is a violation type.
- the **raw Excel** adds `numberTV`, `structuralUnit`, court fields and a `notes` column.
  Across a 12-snapshot sample of 20,318 rows, `notes` is filled on **12 rows, 0.1%**, and
  those contain the header word repeated. **There is no free text describing the
  conduct.**

So this is not label recovery. There is no labelled past to learn from and no text to
classify. **A supervised model cannot be trained on zero labelled examples.** That is the
whole blocker, and it is a data-availability problem rather than a modelling one.

### Three ways to create the labels that do not exist

**1. Fetch the reasoned decisions.** AMCU publishes decisions that describe the
mechanism: rotation, cover bidding, market allocation, joint preparation of bids. The
open-data register is a summary table and does not include them. 1,774 decisions is a
small corpus to retrieve and the only route that produces types the regulator itself
asserted. This is the highest-value next step and the one to put to Anna, who will know
where the texts live.

**2. Hand-label a sample, then train.** Once texts exist, read 200 to 400 of them against
an agreed typology, train on those, and apply to the rest. This is exactly the DASU
architecture with a manufactured training set instead of an inherited one, and the
validation design carries over unchanged: hold out a slice, report micro and macro F1,
treat multi-label as the default.

**3. Derive the type from behaviour instead of from a label.** This needs nothing from
anyone and has already produced one type. The cover-bidding work measured three
signatures across all 150,994 recurring pairs and found that commonly-owned pairs are the
only two bidders on a median 60% of their shared lots against 15.4% for everyone else,
with one firm taking every win in 56.4% of cases. That is **staged competition,
identified as a mechanism with a measured base rate and no label anywhere naming it.**

### How many types are there?

Route 3 answers this empirically and it is the same question the clustering work already
tackled, so the method is settled. Build a feature vector per pair from the behavioural
signatures we now have: win asymmetry, share of shared lots with exactly two bidders, bid
amount ratio, shared ownership, recurrence, size gap. Then cluster, select k by
split-half stability with degenerate partitions excluded, and read the clusters.

The DASU clustering is the cautionary precedent. Stability across the admissible grid ran
0.535 to 0.794, which is moderate, and the honest conclusion was that the corpus has no
sharp number of categories it insists on. Expect the same here. **The defensible output
is a small number of named, reproducible mechanisms, not a claim about how many types of
corruption exist.**

### What to tell the professor

Labelling unlabelled data with types of corruption is done, on DASU, at 0.836 F1, and
multi-label is handled. The same thing cannot be done on AMCU because AMCU never recorded
types and holds no text to classify, so the labels have to be created before a model can
learn them. Of the three ways to create them, the behavioural route needs nothing from
anyone and has already produced one mechanism with a measured base rate, and the
decision-text route needs a source we do not currently have and would produce types the
regulator itself stands behind.

---

## 11. The join, run: the two registers are not related, they are just looking at the same tenders

`reproduced` · `analysis/amcu/dasu_amcu_bridge.py`, `dasu_amcu_compare.py` ·
`dasu_amcu_join.csv`

The bridge query returned the bidder list and winner for **3,032,849 tenders** with at
least one bid. Joined to the 22,018 monitored tenders and the 4,859 AMCU-sanctioned
firms, 17,981 monitored tenders matched into the bidding data.

### Monitored against unmonitored

| | tenders | a bidder is sanctioned | the winner is | mean bidders |
|---|---|---|---|---|
| not monitored | 3,014,868 | 15.14% | 6.56% | 2.18 |
| monitored | 17,981 | 15.82% | 6.99% | 2.10 |

Ratio 1.04x for a sanctioned bidder and 1.06x for a sanctioned winner. Both clear
significance, p = 0.012 and p = 0.024, **and both are meaningless**. At three million
tenders a 0.7 point difference will be significant whatever it means. The effect size is
the number to read and it is almost nothing.

### Split by what the auditor actually found

This is the test that was supposed to separate a real relationship from two registers
looking at the same tenders, and it was specified before the query ran.

| violation class | tenders | a bidder is sanctioned | the winner is | vs unmonitored |
|---|---|---|---|---|
| gatekeeping | 7,664 | 23.70% | 10.03% | 1.57x |
| paperwork | 895 | 25.36% | 11.73% | **1.68x** |
| access | 117 | 17.95% | 4.27% | 1.19x |
| other or none | 9,305 | 8.38% | 4.05% | 0.55x |
| not monitored | 3,014,868 | 15.14% | 6.56% | 1.00x |

**The hypothesis fails.** Gatekeeping against paperwork, a sanctioned bidder present:
**23.70% against 25.36%, ratio 0.93x, p = 0.281.** Not significant, and pointing the
wrong way.

If procedural breaches were a mechanism of collusion, sanctioned firms should cluster in
tenders where the auditor found a failure to reject or a groundless rejection, decisions
that determine who wins. They do not. They are if anything slightly more common where the
violation was a filing error, and the difference is noise either way.

### What the join does show

Two things survive, and neither is the thing we were looking for.

**A coded violation of any kind is associated with a sanctioned bidder.** 23.7% and 25.4%
against a 15.1% baseline, roughly 1.6x. But since the type does not matter, the natural
reading is the one pre-registered as this design's main threat: **both registers
concentrate on the same tenders.** Large, contested, complained-about procurements draw
DASU monitoring and AMCU complaints alike. The association is attention, not mechanism.

**Monitorings that found nothing look cleaner than the market.** The "other or none"
class sits at 8.38%, well *below* the 15.14% unmonitored baseline. DASU opening a file
and coding no specific violation is mildly informative that nothing was wrong, which is a
small point in favour of the monitoring process.

### What this means for the project

**The DASU material cannot be upgraded into corruption evidence by joining it to AMCU.**
That was the last route by which the 76,000 monitorings might have become something more
than a record of procedural compliance, and it is closed. The honest framing for DASU
work stays what section 2 set out: detected procedural irregularity by a buyer.

**The AMCU-side results are untouched.** The 24x ownership result and the 8.4x enrichment
of adjudicated pairs come from AMCU and Prozorro bidding, with no DASU input. Nothing
here weakens them.

**This is a negative result and it is worth as much as a positive one**, because the test
was specified in advance and the design's main threat was named before the numbers
existed. Had the gatekeeping split come out at 2x we would now be writing that procedural
failures are how collusion is executed. It came out at 0.93x, so we are not.

---

## 12. Does the DASU work still stand? Yes. What changes is how we talk about it

The findings above raise an obvious worry: if the codes are not corruption, and joining
AMCU does not make them corruption, is a year of work on the DASU corpus wasted?

**No.** Checked against the papers rather than assumed.

### The data is right for the question being asked of it

A DASU finding is an adjudicated determination by a state audit body that a buyer broke
procurement law. That is a real outcome variable with a real regulator behind it. It is
not a proxy for criminal corruption, and nothing in the existing work treats it as one.

### The papers already use precise language

Counting across all ten papers in the research repository, "violation", "irregularity"
and "non-compliance" outnumber "corrupt" by roughly two to one: 162 against 90 in
*Vanishing Vocabulary*, 66 against 33 in *Red Flags*, 41 against 8 in *Rules Not War*.

More to the point is *how* the word appears. *Vanishing Vocabulary* writes
"**corruption-coded** findings" and "the **corruption-prefixed** codes". That is
describing the key prefix, which is exactly what section 2 establishes it to be. In *Red
Flags* nearly every instance sits in the literature review, citing Ferraz and Finan on
Brazilian audits and Olken on Indonesia as motivation, not as a claim about this data.

The project's own standing rules said it too, before any of this analysis:
*"A DASU audit finding = detected irregularity, not conviction."*

### What the new findings actually change

**Not the published work.** Three things, all of them additive:

1. **Section 2 answers the professor's question with evidence** rather than assumption.
   "Criminal or administrative?" now has a checked answer: 0 of 21 official titles names
   a criminal act, and the split is 59.3% gatekeeping, 27.6% paperwork, 13.2% access.
2. **Section 11 closes a route nobody had taken.** If the join had come back at 2x,
   someone would eventually have claimed the DASU corpus shows collusion. It came back
   at 0.93x, so that claim is now foreclosed. This protects the existing work rather
   than undermining it.
3. ***Vanishing Vocabulary* is complemented, not contradicted.** That paper is about the
   October 2024 coding collapse. The recovery pipeline, the 14 categories and the
   validated clustering all extend it.

### The one real risk, and it is conversational

The danger is not in the papers. It is in how the corpus gets described in a meeting, to
a funder, or to a journalist. "We have 76,000 corruption records" overstates it. The
accurate sentence is:

> 76,000 state audit findings of procurement-law violations by buyers, of which about
> 59% concern decisions that determine who wins.

### And the collusion work is untouched

The 24x ownership result, the 8.4x enrichment of adjudicated pairs, and the
cover-bidding signatures all come from the AMCU register and Prozorro bidding, with no
DASU input anywhere. AMCU adjudicates substantive conduct between firms. **That is where
claims about collusion belong, and they are unaffected by anything in this document.**

---

## Addendum, 2026-10-22: an independent register says the same thing

The central claim of this document is that what Ukraine records as a procurement
violation is dominated by paperwork and gatekeeping rather than theft. That rested
entirely on DASU's coding practice, which is a single agency's behaviour and could have
been an artefact of it.

It is not. The NAZK register of persons who committed corruption or corruption-related
offences (C10, 61,395 records) is a different agency, a different legal instrument and
a different purpose, and it has the same shape:

| | NAZK register |
|---|---|
| paperwork and disclosure failures | **56.6%** |
| bribery and influence | 27.0% |
| embezzlement or abuse of office | 7.7% |
| Criminal Code rather than administrative | **30.0%** |
| mentions procurement at all | **0.06%** (37 of 61,395) |

The single commonest entry in the state's national corruption-offenders register is
late filing of an asset declaration.

Two consequences for this document. First, section 2's conclusion is strengthened from
a claim about DASU to a claim about how Ukraine records corruption generally. Second,
the answer to the professor's criminal-versus-administrative question is now direct
rather than inferred: even in the register explicitly built for corruption offences,
under a third is criminal, and almost none of it touches procurement. This project
still holds **no criminal corruption label** that can be attached to a firm or a
tender, and NAZK does not supply one.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
