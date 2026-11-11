# Contribution 6 - recovering the violation codes DASU stopped recording

**Date:** 2026-10-14 · **Status:** `reproduced`, except the LLM stage which is `unavailable`.
**Answers the professor's primary directive** from the meeting notes: categorise the types of
corruption, and label the data that has been unlabelled since 2024.

Scripts: `data/dasu/01_extract.py` through `06_prevalence_correction.py`.

---

## 1. What happens when a company is flagged, and is the type recorded?

Two separate enforcement bodies, and the answer differs.

| | AMCU | DASU |
|---|---|---|
| What it is | Antimonopoly Committee bid-rigging register | State Audit Service procurement monitorings |
| Records | 6,929 decision-firm rows, 4,859 firms | 76,000 monitorings |
| Violation type recorded? | **No, the register is a single type**: distortion of tender results, i.e. bid rigging | **Yes, until October 2024**: a multi-label array of 21 codes |
| Outcome recorded? | Yes: sanction, plus court challenge and its result on 424 rows | Yes: `violationOccurred`, elimination period, fines, appeals |
| Text? | Short `court_outcome` notes | **`conclusion.auditFinding`, now about 8,400 characters per record** |

So the answer to "did they indicate what type" is **yes, DASU did, and then stopped**. AMCU
never did, because its whole register is one offence.

## 2. The official dictionary: 21 codes

`conclusion.violationType` is a multi-label array. Measured across all 76,000 monitorings:
**85,234 code assignments, 21 distinct codes, 20 of them specific plus `other`.**

| Code | Assignments | Last used |
|---|---|---|
| other | 25,381 | 2026-05-18 |
| corruptionBiddingDocuments | 15,888 | 2024-12-27 |
| corruptionAwarded | 15,425 | 2025-08-26 |
| corruptionPublicDisclosure | 7,482 | 2025-08-26 |
| documentsForm | 5,533 | 2024-10-03 |
| corruptionCancelled | 5,366 | 2024-12-27 |
| corruptionProcurementMethodType | 2,214 | 2024-09-25 |
| corruptionFailureDocuments | 2,202 | 2024-12-17 |
| corruptionContracting | 1,857 | 2024-09-27 |
| corruptionChanges | 1,187 | 2024-09-30 |
| corruptionDescription | 1,025 | 2024-09-25 |
| rejectionOfBidsNotByLaw | 538 | 2024-10-03 |
| corruptionConsideration | 339 | 2024-09-30 |
| corruptionUntimely | 221 | 2025-09-24 |
| useProceduresNotByLaw | 142 | 2024-01-19 |
| corruptionBidSecurity | 125 | 2024-09-12 |
| notComplyDecisionACU | 108 | 2024-09-16 |
| contractsWithoutProcurement | 103 | 2024-10-03 |
| servicesWithoutProcurementProcedure | 49 | 2024-10-03 |
| deadlineForThePublicationDocumentation | 44 | 2024-09-30 |
| inaccuratePersonalData | 5 | 2023-05-02 |

The "last used" column is the break in one view: nearly every specific code stops within days of
early October 2024, while `other` carries on to the present.

## 3. The break, measured here

| Quarter | Monitorings | Found a violation | Carried a specific code | Share coded | Mean chars |
|---|---|---|---|---|---|
| 2024Q1 | 3,093 | 1,699 | 1,435 | 84.5% | 7,256 |
| 2024Q2 | 2,611 | 1,590 | 1,340 | 84.3% | 7,853 |
| **2024Q3** | 2,189 | 1,537 | 1,246 | **81.1%** | 7,715 |
| **2024Q4** | 2,530 | 1,427 | 49 | **3.4%** | 8,088 |
| 2025Q1 | 2,513 | 1,782 | 2 | 0.1% | 7,994 |
| 2025Q4 | 2,650 | 1,652 | 0 | **0%** | 9,193 |
| 2026Q1 | 2,546 | 1,665 | 0 | 0% | 8,975 |

**The narrative did not stop. It got longer**, from about 6,100 characters per finding in early
2023 to about 9,000 now. The conduct is still described in full; it simply is not categorised.

**The labelling target: 10,736 conclusions** that found a violation after the break and carry no
specific code, totalling 91 million characters.

## 4. The pipeline, and why it is built this way

| Stage | What it does |
|---|---|
| 01 extract | Pulls the dictionary, the quarterly series, 11,302 labelled pre-break conclusions and all 10,736 unlabelled post-break ones from `BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS` |
| 02 redact + codebook | Strips personal data, then derives each code's distinctive Ukrainian vocabulary by log-odds |
| 03 classify | LLM multi-label classifier with a built-in validation mode. **Blocked, see §7** |
| 04 baseline | TF-IDF plus one-vs-rest logistic regression, evaluated two ways |
| 05 label + discover | Applies the model to all 10,736, and runs NMF topic modelling to find what the codes miss |
| 06 correction | Adjusts the recovered prevalences for the classifier's own measured error |

### Redaction is not optional

our data-handling rule 8 permits public EDRPOU identifiers and nothing else, and forbids naming
individual procurement officers. Measured on the corpus, the findings carry Ukrainian personal
names in 11.5% of documents in `Прізвище І.Б.` form and 13.9% in full patronymic form, phone
numbers in 2.1%, and 10-digit personal tax numbers in 1.5%. Redaction removed **11,886 spans
from the training set and 16,210 from the target set**, touching about a quarter of all
documents, with zero residual e-mail addresses. 8-digit EDRPOU codes are deliberately kept.

### The codebook is derived, not asserted

The 20 codes are camel-case API enum values, not definitions. Rather than guess what
`corruptionConsideration` means, stage 2 derives each code's distinctive terms from the labelled
corpus by log-odds against the rest. The results are legible and sane:

| Code | Distinctive Ukrainian terms |
|---|---|
| corruptionAwarded | відхилив, відхиляє, учасник, довідку, складі |
| corruptionBiddingDocuments | документація, тендерна, формується, учасниками |
| corruptionPublicDisclosure | оприлюднює, оприлюднив, безоплатно, майданчики |
| corruptionCancelled | відміняє, відміняється, неможливості, виявлені |
| corruptionProcurementMethodType | переговорна процедура, застосування, виняток |
| corruptionChanges | істотні, збільшення, коливання, додаткової |
| corruptionDescription | предмет, класифікатора, словник, показником |
| rejectionOfBidsNotByLaw | безпідставно, відхилена, економії, протоколі |

## 5. How well can the codes be recovered? Measured, two ways

The October 2024 break provides an unusually clean test. For every conclusion before it we know
the codes DASU itself assigned, so a method can be scored on the period where truth exists
before being trusted on the period where it does not.

Trained on 11,302 labelled conclusions, 19 codes with 5 or more examples:

| | Random 5-fold CV | **Temporal holdout** |
|---|---|---|
| | optimistic | **the honest number** |
| Micro F1 | 0.87 | **0.836** |
| Macro F1 (codes with 5+ examples) | 0.692 | **0.648** |
| Exact label-set match | - | **0.648** |
| At least one correct code | - | **0.925** |

The temporal split trains before 2023-10-01 and tests after, because applying the model to the
post-break period is exactly an extrapolation forward in time. **That is the number to quote.**

Per-code temporal F1, best and worst:

| Code | n | Precision | Recall | F1 |
|---|---|---|---|---|
| corruptionBiddingDocuments | 914 | 0.906 | 0.932 | **0.919** |
| corruptionAwarded | 847 | 0.837 | 0.979 | **0.902** |
| corruptionDescription | 37 | 0.829 | 0.919 | 0.872 |
| corruptionConsideration | 27 | 0.767 | 0.852 | 0.807 |
| corruptionPublicDisclosure | 353 | 0.880 | 0.666 | 0.758 |
| documentsForm | 65 | 0.806 | **0.385** | 0.521 |
| corruptionUntimely | 12 | 0.400 | 0.167 | 0.235 |
| servicesWithoutProcurementProcedure | 14 | - | 0.000 | 0.000 |

**Scale matters.** On the first pass with 1,425 training documents the temporal micro F1 was
0.753 and macro 0.448, and six codes scored exactly zero. Going to 11,302 documents moved micro
to 0.836 and macro to 0.648, and rescued `notComplyDecisionACU` (0 to 0.759),
`rejectionOfBidsNotByLaw` (0 to 0.760) and `corruptionBidSecurity` (0 to 0.600). The full
labelled corpus is larger still, so this is a floor rather than a ceiling.

## 6. The labels, and a finding nobody was looking for

Applying the model to all 10,736 uncoded conclusions:

- **9,347 (87.1%) receive at least one code**
- 1,389 (12.9%) the model declines to code
- 1.44 codes per coded document, against 1.56 actual before the break

That is a direct answer to the directive: the post-2024 data is now labelled, with a stated and
measured accuracy rather than an assumed one.

### The mix changed, and that is the interesting part

The Vanishing Vocabulary paper established that about 74.5% of post-break findings still
describe code-worthy conduct. It did not say **which** codes. Now we can, and the composition is
not the same as before.

Raw classify-and-count is a biased prevalence estimator when the classifier is imperfect, so
stage 6 applies adjusted classify-and-count, `p = (p_obs - FPR) / (TPR - FPR)`, with TPR and FPR
from the temporal holdout. The correction matters: `corruptionPublicDisclosure` looks flat at
23.0% raw and is **32.6% corrected**, because its recall is only 0.67.

| Code | Pre-break | Raw recovered | **Corrected** | Change |
|---|---|---|---|---|
| corruptionBiddingDocuments | 42.4% | 26.1% | **21.4%** | **-21.0 pp** |
| corruptionAwarded | 39.4% | 44.5% | 36.7% | -2.7 pp |
| corruptionPublicDisclosure | 20.1% | 23.0% | **32.6%** | **+12.4 pp** |
| documentsForm | 14.4% | 2.0% | **4.4%** | **-10.0 pp** |
| corruptionCancelled | 13.9% | 3.1% | **2.0%** | **-11.9 pp** |
| rejectionOfBidsNotByLaw | 1.7% | 4.8% | 4.9% | +3.2 pp |

Rank correlation between the pre-break and corrected post-break distributions, over the 11 codes
above 1%: **+0.636, p = 0.035.** Related, but far from identical.

**Four codes move more than 5 points after correcting for model error.** So this is not only a
recording change. What DASU finds has shifted: away from defects in the tender documentation and
in cancellations, towards disclosure failures.

**Two caveats, stated rather than buried.** The correction is unstable where recall is low, and
`contractsWithoutProcurement` (TPR 0.27, adjusted 0.3% to 7.7%) and `corruptionUntimely`
(TPR 0.17) should not be read as estimates at all. Three codes are not estimable.

## 7. The inductive half: categories the 2018 dictionary has no word for

The directive also asked whether a model could derive categories rather than apply the official
ones. NMF topic modelling over the post-break text, 14 topics, then each topic scored against
the recovered codes. **Two topics have no official code covering even 40% of their documents**,
and both correspond to law that postdates the dictionary:

| Topic | Docs | Distinctive terms | Best official code |
|---|---|---|---|
| **2** | 546 | рамкової угоди, європейського союзу, **Ukraine Facility** | corruptionAwarded, 31% |
| **5** | 601 | договорів підряду, фінансування, будівництва, Resolution 668 | corruptionBiddingDocuments, 24% |

Two more are coherent regimes the dictionary predates, even though an existing code partly
covers them:

| Topic | Docs | Terms | Note |
|---|---|---|---|
| 12 | 417 | **локалізації виробництва**, ISO 9001 | local-content rules, in force from 2022 |
| 11 | 369 | **електронного каталогу**, вартість становить | e-catalogue procurement |
| 1 | 971 | **машинозчитувальному форматі** | machine-readable publication duty |

**The Ukraine Facility is the clearest case.** It is the EU's 2024 financing instrument for
Ukraine. 546 post-break conclusions concern procurement under it, and the 2018 code list
physically could not contain a category for it. A taxonomy frozen in 2018 cannot describe
procurement governed by law written in 2024, which is an argument for periodic re-derivation
rather than a one-off relabelling.

## 8. The LLM stage: written, validated by design, blocked on billing

`03_classify.py` is complete. It carries the 20 codes with their derived Ukrainian terms, runs
multi-label with structured JSON output, caches every response by content hash so reruns are
free, logs tokens and cost, and has the same `validate` mode against known pre-break codes so it
is scored on the identical metric as the baseline.

It cannot run. The `OPENAI_API_KEY` on this machine returns
`429 insufficient_quota: You have no credits remaining`. That is the only blocker.

An early version of this stage reported a table of zeros because it swallowed the API errors and
scored 88 empty predictions. That is fixed: the runner now prints the first error and aborts if
more than 20% of calls fail, because metrics computed on failed calls are worse than no metrics.

**What the LLM is actually for.** The baseline already reaches 0.836 micro F1 on the four
high-volume codes, so the LLM is not needed for the bulk of the work. It is worth money in three
places:

1. **the long tail**, where there is too little training signal: `corruptionUntimely` at 0.235
   F1, `servicesWithoutProcurementProcedure` at 0.000, and the three codes the correction cannot
   estimate;
2. **naming the inductive topics**, which is about 14 calls, not 10,736;
3. **translating a review sample** into English so the team can read the evidence.

**Cost estimate for the full run:** 10,736 documents at roughly 3,500 tokens each is about 38M
input tokens, which on `gpt-4.1-mini` at $0.40/M is roughly **$15**, plus output. A 400-document
validation pass first would cost under a dollar and settle whether the LLM beats 0.836 at all.

## 9. On translating Ukrainian to English

The directive asked for a translation step. Doing it first, for the whole corpus, would be a
mistake: 91 million characters is roughly 30M tokens, the classifier works on Ukrainian directly,
and translation loses the legal register the codes turn on. Verbs like `відхилив` (rejected) and
`відміняє` (cancels) are the signal, and they survive tokenisation intact.

The useful translation is targeted, and is already partly built: every LLM prediction carries a
one-sentence English `rationale_en`, so a reader who does not read Ukrainian can audit any
individual label. Translating the 14 topic descriptions and a 100-document review sample makes
the output usable by the team for a few dollars rather than a few hundred.

## 10. What to do next

1. **Add credits to the OpenAI account** and run `03_classify.py validate --n 400` first. That is
   the honest comparison against the 0.836 baseline, and it costs under a dollar.
2. **Train on the full labelled corpus**, not the 11,302 sample. Scale moved macro F1 from 0.448
   to 0.648 once already.
3. **Have Anna check 100 recovered labels.** Her typology is the other reason to do this, and
   mapping the 20 official codes onto her five families is a one-afternoon job that would let the
   whole programme speak one language.
4. **Decide whether the mix shift in §6 is a paper.** "What the auditor stopped finding, not just
   stopped recording" is a different claim from Vanishing Vocabulary's, and the data now supports
   it.

---

## 11. Anna's typology: what exists, and what is still missing

The directive asked whether Anna's typology could be used with an LLM to label corruption. Two
findings, and they point different ways.

### What exists: a DASU-to-route mapping, already made

`papers/rules-not-war/config/typology_codes.yaml` maps DASU violation codes onto that paper's
behavioural routes, pre-registered on 2026-09-25 before the route-specific rates were seen:

| Route | DASU codes it should flag |
|---|---|
| R4 made-single | corruptionAwarded, rejectionOfBidsNotByLaw, corruptionConsideration |
| R1 | corruptionProcurementMethodType, useProceduresNotByLaw, contractsWithoutProcurement, servicesWithoutProcurementProcedure |
| R2 | the R1 codes plus corruptionCancelled |
| R6a | corruptionChanges, corruptionContracting |
| bunching | corruptionProcurementMethodType, useProceduresNotByLaw |

That is a real precedent and it covers 9 of the 20 specific codes. **The recovered labels can be
pushed straight through it**, which extends every route-matched analysis in *Rules, Not War*
past October 2024 for the first time. Worth saying to that paper's author.

### What is missing: the typology itself

Anna's typology is described as 25 manipulation mechanisms in six categories, I to VI, and it is
cited throughout the programme. **It is not written down anywhere in the repository.** Searching
every markdown, YAML, Python and text file finds **14 distinct mechanism codes referenced**
(I.a-d, II.a, II.b, II.d, III.b, IV.a, IV.d, V.b, VI.a, VI.b) and **no file that defines any of
them**. What meaning exists is reconstructed from usage:

| Code | Meaning, inferred from how it is used |
|---|---|
| I.b | brand named without "або еквівалент" (or equivalent) |
| I.c, V.b | vague or unverifiable specification wording |
| II.b | excessive documentation demands |
| II.d | late amendments to the tender |
| VI.a | CPV code mismatched to the items |
| VI.b | sub-threshold fragmentation |

Eleven of the twenty-five are never mentioned at all.

**So the answer to "can we use Anna's typology with an LLM" is: not yet, and the blocker is not
the LLM.** We need the document. Once we have it the mapping is an afternoon, because the DASU
side is now fully characterised: 20 codes, each with derived Ukrainian vocabulary and between
49 and 15,888 labelled examples.

**This is the single cheapest unblock in the project.** One file from Anna or Matt converts a
scattered set of citations into a usable label schema, and it is the thing that would let the
cartel work, the NLP screens, the DASU relabelling and *Rules, Not War* all speak one language.

## 12. Where the investigative reports actually are

The directive asked the pipeline to find them. They are in the monitoring records, and there are
two per monitoring:

| Field | Present on | What it is |
|---|---|---|
| `conclusion.documents[0].url` | 75,134 | the signed conclusion, PDF |
| `decision.documents[0].url` | 76,000 | the monitoring decision, PDF |
| `conclusion.auditFinding` | 75,134 | the full finding as text, ~8,400 chars |
| `posts[].description` | 59,043 | the auditee's responses and subsequent exchange |

**The text field is what this pipeline uses, and it is enough.** At around 8,400 characters per
record it already contains the full reasoning; the PDF is the same content with a signature
block. Nothing here has been downloaded, because 75,134 PDFs would be a large fetch for content
we already hold as text.

The one reason to fetch them is the attachments the text does not carry: tables of disputed
prices, and annexes. That is a targeted job on a few hundred documents, not a bulk harvest, and
it should wait until someone needs a specific figure.

---

## 13. Correction: names are the signal, not contamination

I had this backwards and Mark was right to push back.

Redaction was built for one narrow purpose, not shipping personal data to a third-party API in
the LLM step, where names genuinely add nothing: the classifier does not need to know who signed
a late publication to know it was late. **It was never destructive.** The raw `finding` column
survives untouched in both extracts, so nothing had to be re-pulled.

But for **linkage** the names are the whole point, and treating them as contamination throws
away the signal. The ownership validation in `C2` is built on person-name matching and it is the
strongest external result the project has.

The constraint that actually applies is narrower than I was treating it. our data-handling rule 8
forbids **naming individual procurement officers in deliverables**. That is a publishing rule,
not an analysis rule. Names as join keys are fine, and already in use. So: extract everything,
join on everything, and keep names out of the paper.

### What is in the text, once you look for it

`data/dasu/07_entities_and_links.py`, over all 22,038 conclusions.

A first version extracted only `Прізвище Ім'я По-батькові` and missed the `Прізвище І.Б.`
initials form, which is about as common. Fixing that roughly doubled every number below.

| | Full names only | **Both forms** |
|---|---|---|
| Findings naming a person | 11.4% | **22.3%** |
| Distinct person keys | 2,754 | **7,585** |
| Findings with a person linked to a company position | 6.1% | **14.5%** |
| People appearing in 2+ monitorings | 342 | **1,039** |
| Monitoring pairs joined by a shared person | 922 | **4,198** |

Matching against the 6,262,548 EDR owner records: **45.3% of full names and 44.2% of initials
keys hold a position in some registered company.** Of the 1,039 people who appear in more than
one monitoring, **858 hold a registered position**, and 259 hold positions in five or more
companies.

### But the company route is three times denser

| Route into a finding | Coverage |
|---|---|
| Names a person, any form | 22.3% |
| Quotes an 8-digit EDRPOU | 17.0% |
| **Names a company** | **68.4%** |

12,214 distinct companies are named and 2,453 distinct EDRPOU codes are quoted, giving 5,944
direct finding-to-company edges in `finding_edrpou_edges.csv`. An EDRPOU joins straight into the
owner table, so **finding → company → owners → other companies** reaches far more of the corpus
than direct person mentions do. That two-hop route is where the linkage effort should go, and
the person mentions are a useful supplement rather than the backbone.

### One trap, already met once

Companies per linked recurring person: median 1, p90 30, **max 585**. Nobody controls 585
companies. That is the same common-name collision that made my first ownership number wrong in
`C2` Result 3, where decile-1 pairs turned out to come from names attached to a median of 376
firms nationally. **Cap by national name frequency before using any of this**, exactly as the
corrected ownership test does. The 585 is a warning, not a finding.

## 14. LLM provider: Gemini instead of OpenAI

The OpenAI key has no credits. Gemini is the better route anyway and the classifier now supports
both: `03_classify.py --provider gemini` (default) or `--provider openai`, same prompt, same
cache, same validation mode, so the two are directly comparable.

`google-genai` is installed and verified not to have broken pandas, scikit-learn or mlflow.

**What is still needed: one free API key** from `https://aistudio.google.com/apikey`, set as
`GEMINI_API_KEY`. Gemini's free tier is generous enough that the 400-document validation pass
costs nothing, and the full 10,736-document run is roughly 38M input tokens, about **$11 on
gemini-2.5-flash** or free if it fits the daily free quota spread over a few days.

The alternative, Vertex AI on the `zorro-493007` project, would work but needs
`gcloud auth application-default login`, the Vertex API enabled, and it bills Matt's project.
The AI Studio key is simpler and does not spend anyone else's money.

---

## 15. No API key: running the LLM stage with the assistant as the model

`reproduced` · `data/dasu/08_llm_offline.py` · `topic_catalog.csv`

Both hosted routes are shut. The OpenAI key on this machine returns 429
insufficient_quota, and Google AI Studio will not issue a Gemini key to an .edu
Workspace account. Neither is a research problem. They are billing and tenancy problems,
and the project should not stall on them.

The work does not need a hosted endpoint. It needs a model to read Ukrainian text and
return structured labels, and there is one already reading this repository. Stage 8 turns
the LLM call into a file exchange:

    export  ->  a self-contained prompt file plus a machine-readable manifest
                (a model reads the prompt and writes an answers file)
    ingest  ->  validates the answers against the manifest and scores them

The manifest is the point. It is written at export time and holds the gold labels and the
baseline's predictions, so the comparison cannot be adjusted after the answers are seen.
The same two files would work unchanged against a hosted API later.

### 15.1 Five bugs found and fixed before any result was quoted

**The excerpt was the wrong part of the document.** Every conclusion opens with the same
recital, a list of the questions examined and the files read, near-identical across all
76,000 documents. Taking the first N characters showed the model the one part of the text
that carries no signal. The exporter now anchors the window on the first violation marker
and falls back to the tail. Compare the two versions of topic 1: before the fix, the
excerpt was a list of procurement questions; after it, the sentence stating that the price
data was published as a photocopy.

**The stop-word list was missing, and that silently renumbered the topics.** Stage 8
re-fits the NMF to pick representative excerpts. I omitted the Ukrainian stop-word list
stage 5 uses, which changed the vocabulary, which changed the factorisation, which
reordered the components. Topic 12 was being shown topic 13's text. Stage 8 now imports
the list from stage 5 rather than keeping a copy, and the fix is verified rather than
assumed: all 14 topic sizes reproduce stage 5 exactly, 1,419, 971, 546, 389, 897, 601,
356, 1,040, 503, 2,540, 242, 369, 417, 446, summing to 10,736.

**A third, in the validation task: the prompt offered a code the manifest forbids.** It
told the model that `other` was usable. It is not in the 19-code list, because stage 1
keeps it in a separate column, so any document labelled `other` would have been filtered
to an empty prediction and scored as a miss caused by the prompt. The rule is now
generated from the data and ingest fails loudly rather than charging an empty prediction
to the model.

**Two more were leaks of the answer key, and both cost a whole run.** The prompt quoted
the mean label count of the sample being scored, which is computed from the gold labels
being withheld; it now quotes the training mean instead. Worse, a sanity check on the
manifest printed the sample's full gold label distribution to the screen before the
labelling, which contaminates any score from that sample. The run was discarded and
redone blind on a fresh seed. Section 15.5 reports only the clean run.

A sixth, smaller point, found while checking the coverage calls rather than the code: the
pipeline's dominant code for the e-catalogue topic is wrong, and section 15.3 says which
codes should carry it.

### 15.2 The 14 inductive categories, named

Stage 5 produced 14 topics and their distinctive Ukrainian terms. A term list is not a
category, so this names and defines each one, identifies the statute it turns on, and
judges whether the 2018 dictionary covers it.

| category | docs | share | best code | covered | proximity |
|---|---|---|---|---|---|
| Tender documentation non-compliant | 2,540 | 23.7% | 45% | yes | indirect |
| Discrepancy notice not issued | 1,419 | 13.2% | 68% | no | direct |
| Construction price build-up wrong | 1,040 | 9.7% | 82% | no | direct |
| Prices published unreadably | 971 | 9.0% | 97% | yes | indirect |
| Winner not disqualified | 897 | 8.4% | 93% | yes | direct |
| Construction contract terms defective | 601 | 5.6% | 24% | no | formal |
| Ukraine Facility conditions breached | 546 | 5.1% | 31% | no | direct |
| Announcement data inaccurate | 503 | 4.7% | 52% | yes | indirect |
| Auditor request unanswered | 446 | 4.2% | 51% | yes | indirect |
| Localisation requirement unverified | 417 | 3.9% | 70% | no | direct |
| Unjustified off-system contracting | 389 | 3.6% | 90% | yes | direct |
| E-catalogue threshold avoided | 369 | 3.4% | 80% | yes | direct |
| Expected value justification missing | 356 | 3.3% | 41% | no | indirect |
| Invalid electronic signature | 242 | 2.3% | 51% | no | formal |

### 15.3 Coverage, measured two ways, and why the two numbers differ

This is the professor's question, whether a taxonomy frozen in 2018 can describe
procurement governed by law written since. There are two defensible answers and they are
far apart, so both are reported and neither is quoted alone.

**(a) The reproducible test, pre-registered in stage 5: no official code reaches 40% of
the topic's documents.** Two topics, 1,147 documents, **10.7%** of the corpus. Those are
Ukraine Facility conditions at 31% and construction contract terms at 24%.

**(b) The judgement test: no code's distinctive terms refer to this subject matter, so a
stage-level code absorbs the topic without naming the mechanism.** Seven topics, 4,621
documents, **43.0%**. The seven are discrepancy notice, construction price build-up,
construction contract terms, Ukraine Facility, localisation, expected-value justification
and electronic signature.

Test (a) is reproducible and conservative. Test (b) is a reading of the dictionary against
the printed term lists, so it is checkable but it is still a judgement. The gap between
10.7% and 43.0% is the difference between asking whether a code is *assigned* and asking
whether a code *exists*. The clearest single case is the electronic-signature topic: 242
conclusions about whether a signature met the standard in Law 2155, and the pipeline's
best available label is corruptionAwarded, a code about who won the tender.

Two codes are being mislabelled by the pipeline in a way worth fixing. The e-catalogue
topic is assigned corruptionProcurementMethodType, whose distinctive terms are all about
the negotiated procedure; the codes that actually carry that subject matter are
contractsWithoutProcurement and servicesWithoutProcurementProcedure.

### 15.4 Proximity to favouritism

An earlier version of this stage asked only whether each category was "corruption
relevant" and the answer came back yes for 12 of 14, which is useless. Almost every
procurement violation could in principle conceal favouritism. The field was replaced with
a graded one:

- **direct**, the violation determines who wins or what they are paid: 7 categories,
  5,077 documents, 47.3%
- **indirect**, it obscures the record oversight would rely on: 5 categories, 4,816
  documents, 44.9%
- **formal**, neither: 2 categories, 843 documents, 7.9%

Only the first group should feed a screening model. The second is still worth keeping,
because an authority that reliably publishes prices as photocopies is choosing to be hard
to audit, but it is evidence about the authority rather than about a specific award.

### 15.5 Does the LLM beat the TF-IDF baseline? No, and that settles the spending question

`reproduced` · `llm_validation.csv` · `llm_validation_scores.json`

60 documents drawn from the temporal holdout, where DASU's own codes exist, labelled with
the codes hidden. The baseline's predictions on the same 60 were computed at export time
and stored in the manifest, so the comparison could not be adjusted afterwards.

| metric | LLM | TF-IDF baseline | diff |
|---|---|---|---|
| micro F1 | 0.857 | 0.878 | -0.021 |
| macro F1 | 0.639 | 0.719 | -0.080 |
| precision | **0.904** | 0.867 | +0.037 |
| recall | 0.815 | **0.889** | -0.074 |
| exact label set | 0.733 | 0.733 | 0.000 |
| at least one code right | **0.950** | 0.900 | +0.050 |
| labels per document | 1.217 | 1.383 | -0.167 |

Gold carries 1.350 labels per document. At n=60 a micro F1 gap of 0.021 is noise, so the
honest reading is that **the LLM does not beat the baseline on the bulk task**. That
settles the spending question: there is no case for paying for 10,736 API calls when a
TF-IDF model trained on 9,263 labelled conclusions matches it.

The two differ in character rather than quality. The LLM is more precise and more
conservative, assigning 1.22 codes where gold has 1.35; the baseline is more complete and
over-assigns at 1.38. They agree on at least one code for 90% of documents. Notably the
LLM is never wrong where the baseline is right, zero documents, while the reverse happens
three times, so a union of the two would reach 100% on the "at least one right" measure.
Both miss the same three documents.

**The one systematic LLM failure is learnable.** The code it missed most often is
`corruptionCancelled`, four times. I read those documents as describing an authority that
did cancel the procedure, and treated that as the remedy rather than the violation. DASU
codes them `corruptionCancelled` regardless, because the finding recites the pt 50 duty.
Telling the model that in the prompt would probably close most of the recall gap. **It is
deliberately not being done on this sample**, because tuning the prompt against the test
set and then quoting the improved number is exactly the error the manifest exists to
prevent. A new seed would be needed.

**Part of the remaining gap is DASU, not the model.** On document 4 both the LLM and the
baseline answered `corruptionUntimely` for an authority that answered requests for
clarification late. The codebook's distinctive terms for that code are literally
"zvernennya", "yasnen" and "perevyshchennyam", which is this conduct. DASU recorded
`corruptionPublicDisclosure`. Two independent methods agreeing on a code the register
does not use is evidence about the register's own consistency, and it puts a ceiling on
what any classifier can score here.

One caveat on the baseline number. It reaches 0.878 micro F1 on these 60 documents against
0.836 on the full 2,038-document holdout. That is sampling variation, and 0.836 remains
the figure to quote for the pipeline.

**Where an LLM is still worth paying for.** Not the bulk labelling. The three things it
did that the baseline cannot are naming the 14 inductive categories, tying each to its
statute, and writing the English rationale that makes a Ukrainian finding reviewable by
someone who does not read Ukrainian. Those are tens of calls, not tens of thousands.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
