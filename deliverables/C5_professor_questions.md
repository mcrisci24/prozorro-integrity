# Contribution 5 - the professor's shadow-bidding questions, answered against the registers

**Date:** 2026-10-13 · **Status:** `reproduced`.
Source of the questions: `Ukraine Project meeting 1_transcript.txt`.
Scripts: `data/edr/registry_existence_test.py`, `data/edr/registration_timing_test.py`,
`data/amcu/firm_entry_and_rings.py`.

---

## 0. The deduplication rule, stated once

The open-data register carries **one row per registration event, not per firm**. 24,928 of
1,992,471 codes (1.25%) appear more than once, up to 11 times; 19,814 of those disagree on legal
status and 8,515 on registration date. A `dict(zip(...))` keeps whichever row pandas saw last,
which is an arbitrary pick, and the first version of this analysis did exactly that.

Rule now applied and reported:

- **registration date**: the earliest, which is what "when was this company created" means;
- **dissolution**: reported **both ways**, `dead_any` (any row says terminated, cancelled or in
  liquidation) and `dead_all` (every row does), so the ambiguity is visible rather than resolved
  silently.

Fixing this roughly doubled the dissolution rates and changed no conclusion. The monotone
relationship got slightly stronger, Spearman -0.915 against -0.855.

## 1. Are the bidders real companies, or fictitious? Answered: they are real

> "I wonder if these other companies actually exist as legal entities ... Is there a way to find
> out whether or not a company is actually a real company? Are there fictitious companies that
> are actually bidding?"

| | Firms | Share |
|---|---|---|
| Scored firms | 60,466 | |
| 8-digit EDRPOU, legal entities | 37,832 | 62.6% |
| 10-digit RNOKPP, sole traders | 22,634 | 37.4% |
| **Legal entities found in the state register** | **37,386** | **98.82%** |
| Legal entities not found | 446 | 1.18% |
| Sole traders found | 1 | 0.00% |

**There is no population of fictitious unregistered companies bidding on Prozorro.** The central
shadow-bidding hypothesis, that the decoy bidders are phantoms, does not survive the register.

And the firms the model ranks highest are the **most** real, monotonically:

| Score decile | In the register | Dissolved (any row) | Dissolved (all rows) | Median age |
|---|---|---|---|---|
| 1 (lowest) | 98.09% | 9.36% | 3.89% | 13.3 y |
| 10 (highest) | **99.36%** | **3.81%** | **1.95%** | **8.6 y** |
| Spearman with decile | **+0.976** | **-0.915** | | **-1.000** |
| p | < 0.0001 | 0.0002 | | < 0.0001 |

If the model were locating paper companies this would run the other way. The one part of the
shadow-company picture that survives is that high scorers are **younger**, which section 3
follows up and then disposes of.

## 2. Is "unregistered" the same as "fictitious"? Answered: no, it means sole trader

> "Is unregistered automatically fictitious? Could you have a company that's not registered, they
> haven't done all their paperwork, but they're still a company?"

No. Absent from the company register means **is a sole trader**. A ФОП is a natural person
trading under their own name, exactly the sole-proprietorship case raised in the meeting.

- **29.5% of AMCU-sanctioned firms are sole traders**, 1,434 of 4,859.
- 37.4% of the scored population are sole traders.
- The ФОП open-data file **carries no identifier column**, because an RNOKPP is a person's tax
  number and the release strips personal data. They cannot be matched, dated, status-checked or
  linked by shared owner.
- Even with the identifier there would be no ownership to retrieve: the person *is* the business.

So for nearly a third of the known positives every registry test here is structurally
unavailable, and the excluded group is **not a random slice**. Behavioural tests from Prozorro
still cover 100% of bidders; registry tests cover about 63%; shared-owner linking covers 61.8%.

## 3. Did they register shortly before bidding? Answered: no, and the obvious analysis is a trap

> "If a company registered two months before the contract, or a month before, or a week before,
> we could see that, and that would indicate more likelihood of shadowing."

This needed the first in-scope bid date per firm, a 3,693-second warehouse query returning
60,998 firms (query id `01c7b4e4-0103-7f3f-001b-805b01adc0f6`), joined to the registration date.

### 3a. The result that looks like confirmation, and is an artefact

Across all legal entities, days from registration to first bid:

| | Sanctioned | Never sanctioned |
|---|---|---|
| Median | **2,215 d** | **2,977 d** |
| Mann-Whitney p | **1.8e-10** | |

Sanctioned firms start bidding two years sooner after registering. Highly significant. **It is an
artefact and must not be reported.**

The bid window opens 2019-12-31, so for any firm registered before then we observe its first bid
*inside the window*, not its first bid ever. Older firms therefore get mechanically larger gaps,
and sanctioned firms are younger (median 8.8 years against 10.6). The "finding" is the age
difference wearing a different hat.

### 3b. The uncensored test, which is the real one

Restricting to firms **registered after the window opened**, where the gap is exactly observed:

| | Sanctioned (n = 111) | Never sanctioned (n = 2,679) |
|---|---|---|
| p25 | 72 d | 66 d |
| **Median** | **133 d** | **145 d** |
| p75 | 229 d | 271 d |
| Mann-Whitney p | **0.78** | |

**No difference.** Firms that register and start bidding soon after are simply new entrants.

### 3c. Every threshold the professor named

Base rate among these firms: **3.41%**.

| Threshold | Sanctioned | Never | Ratio | Firms flagged | Precision | p |
|---|---|---|---|---|---|---|
| **1 week** | **0.00%** | 0.03% | **0.00x** | 12 | **0.00%** | 1.0 |
| **1 month** | 0.39% | 0.67% | **0.59x** | 246 | 2.03% | 0.29 |
| **2 months** | 1.96% | 1.72% | 1.14x | 646 | 3.87% | 0.51 |
| 6 months | 7.23% | 5.28% | **1.37x** | 1,997 | **4.61%** | **0.0035** |
| 1 year | 11.94% | 9.74% | 1.23x | 3,665 | 4.15% | 0.011 |
| 2 years | 20.50% | 18.18% | 1.13x | 6,816 | 3.83% | 0.039 |

- **Not one sanctioned firm registered within a week of its first bid.** Zero of the 12 flagged.
- At one month the effect runs **backwards**: sanctioned firms are *less* likely to be flagged.
- The only threshold that clears significance is **6 months**, at 1.37x and precision 4.61%
  against a 3.41% base. That is a lift of 1.35x, and six months is not "shortly before the
  contract".

### 3d. And it adds nothing the model does not already have

| | |
|---|---|
| Correlation between the 6-month flag and the model score | **r = +0.027** |
| Flagged but outside the model's top decile | 1,721 firms |
| Of those, sanctioned | **3.72%** against a 3.41% base rate |

**Verdict: the registration-timing red flag does not work.** Worth reporting precisely because it
is the kind of plausible rule that gets adopted without testing, and because the censored version
of the same analysis produces a p of 1.8e-10 that would have been believed.

### 3e. What the decile profile shows, and why it is the same trap

| Decile | Median gap | Under 1 year | Under 2 months | Sanctioned |
|---|---|---|---|---|
| 1 | 4,046 d | 8.4% | 1.31% | 0.31% |
| 5 | 3,082 d | 9.1% | 1.59% | 1.59% |
| 10 | 2,136 d | 12.3% | 2.23% | 10.71% |
| Spearman | **-0.988** | **+0.915** | +0.685 | |
| p | < 0.0001 | 0.0002 | 0.029 | |

The median gap falls almost perfectly with the score, which looks like a finding and is the same
censoring artefact: high-scoring firms are younger (8.6 years against 13.3), so their observed
gap to a first bid inside a fixed window is mechanically shorter. The uncensored test in 3b is
the one that decides, and it is null.

## 4. Have they ever done anything? Answered for procurement, blocked for revenue

> "You might ask whether or not some of these other shadow companies have ever done anything.
> Like if they've ever built anything. Do they have any revenues ever?"

Revenue is in none of our data and would need Ukraine's financial-statements register. The
procurement analogue, firms that bid repeatedly and never win, is testable and close to a dead
end:

| | Firms | Sanctioned |
|---|---|---|
| Never won in the window (of 58,156) | 9,289 (16.0%) | |
| Persistent losers: 10+ bids, zero wins | 1,282 (2.20%) | **3.35%** |
| Base rate | | 2.98% |

99.0% of persistent losers are properly registered and 2.6% dissolved. They look like real,
uncompetitive firms rather than decoys. The share of firms that never win **falls** as the
model's score rises.

## 5. Still open

- **Recurring co-bidding rings** (the professor's "same companies over and over"). The pair
  extraction is the second half of the warehouse job and is still running. The test is whether
  pairs that co-bid 3 or more times share owners at a higher rate than pairs that meet once,
  which is what separates his "fierce competitors" explanation from collusion.
- **Why shadow bidders do it.** Institutional, not a data question. Needs the Prozorro rules on
  single-bid tenders, or Anna.
- **Whether you can bid without being a registered company.** Empirically yes, sole traders do it
  constantly. The formal rule needs the documentation.

## 6. What this means for the paper

Three of the professor's hypotheses are now closed as negatives, and all three are worth a
sentence each in the text rather than being dropped:

1. the decoy bidders are not phantom companies, they are registered firms;
2. registering shortly before bidding is not a red flag at any threshold he named;
3. bidding repeatedly without ever winning is barely elevated above the base rate.

What survives is that **sanctioned firms are younger** (8.8 years against 10.6) and **1.6 times
more likely to be under two years old** at the test date (4.31% against 2.72%). That is a real
but weak age effect, and it is not a timing effect.

---

## Q7 answered: do repeat co-bidders share owners? Yes, by a factor of 24

`reproduced` · `data/amcu/cobid_ownership_test.py` · `cobid_ownership_results.csv`

The warehouse half finished on 14 Oct 2026 (qid `01c7baf7-0103-7f3f-001b-805b01aeedfa`,
1,859.3s). Across the screen window there are **775,076 pairs of in-scope firms that bid on
at least one of the same lots**, 265,882 that met on 2 or more, and **150,994 that met on 3
or more**, spanning 38,691 distinct firms. Those 150,994 are the recurring pairs.

Joining them to the 6,262,548-row EDR owner register:

| national cap on the owner name | recurring pairs | share an owner | random pairs, same firms | ratio |
|---|---|---|---|---|
| none | 90,085 usable | **0.546%** | 0.022% | **24.3x** |
| name on <= 50 firms | 80,592 | **0.342%** | 0.002% | 195x |
| name on <= 10 firms | 73,083 | **0.257%** | 0.000% | no control hits |

Two controls were run, and the second is the one to quote. Control A is random pairs from
all 60,996 firms that cleared the screen. Control B is a random **re-pairing of the ring
firms themselves**, which holds the firm population fixed and breaks only the co-bidding
structure, so it cannot be explained by ring firms simply being busier and better
documented. The effect survives it: 0.546% against 0.022%, Fisher p = 1.5e-91.

The name-collision control from C2 Result 3 was applied throughout, and it cuts the
numerator roughly in half (492 pairs to 188) while cutting the control to zero. That is the
expected direction: common names were inflating both sides, and removing them sharpens
rather than dissolves the result.

**Four caveats, all of which belong in any write-up of this.**

1. **The absolute rate is low.** Even uncapped, 99.45% of recurring co-bidding pairs show
   no shared owner in the register. A shared owner is a strong signal when present, not a
   common feature of repeat co-bidding. Co-bidding on the same lots three times is mostly
   just what firms in a narrow sector do.
2. **Only 60% of pairs are usable.** 90,085 of 150,994 have both firms present in the owner
   register. Sole traders (10-digit RNOKPP) have no founder records, so the pairs that drop
   out are not a random subset.
3. **The dose response is weak and not monotonic.** 0.48% at exactly 3 shared lots rising
   to 0.64% at 6 to 9, then falling back to 0.54% at 10 or more. If shared ownership drove
   repeat co-bidding you would expect it to keep climbing. It does not.
4. **Pairs are not independent and the tail is implausible.** The maximum is 12,162 shared
   lots for a single pair, which is framework-agreement or lot-splitting structure rather
   than 12,162 separate competitive encounters. Treat pair counts as a ranking device, not
   as a count of independent events.

**What this does and does not say.** It says that recurring co-bidding and shared ownership
are strongly associated, which is the mechanical precondition for the bid-rotation story.
It does not say these pairs colluded. Common ownership between two bidders on the same lot
is a disclosure and competition-law question in its own right, independent of whether
anything was rigged, and the register cannot distinguish a holding structure from a
cartel. The right next step is to take the 188 cap-10 pairs, which is a small enough set to
read by hand, and check them against the AMCU register for any adjudicated overlap.

---

## Q7 follow-up: reading the 188 pairs by hand

`reproduced` · `data/amcu/cobid_pairs_review.py` · `cobid_pairs_cap10_DETAIL.csv`

The 24x result said recurring co-bidders share owners more often than chance. It did not
say whether those pairs are anything. 188 pairs survive the strictest national name cap,
which is small enough to read one at a time, so I did.

### The validation: AMCU has already adjudicated a tenth of them

| | this set of 188 | all 150,994 recurring pairs | ratio | p |
|---|---|---|---|---|
| **both firms sanctioned** | **10.11%** | 1.21% | **8.4x** | 2.8e-12 |
| either firm sanctioned | 20.21% | 16.63% | 1.2x | 0.20 |

The comparison is against all recurring pairs rather than against all firms, because those
are the pairs this set was drawn from. The two lines say different things and only the
first is a result.

**Either firm being sanctioned is not enrichment.** 20.21% against a 16.63% base rate, p =
0.20. That is what you would expect from sanctioned firms simply being active bidders.

**Both firms being sanctioned is.** 10.11% against 1.21%, an 8.4-fold enrichment at
p = 2.8e-12. AMCU adjudicating *both* members of a pair is what a bid-rigging case between
two parties actually looks like, and the ownership screen selects those pairs at eight
times the base rate. That is independent confirmation from a source the screen never saw:
the screen is built from Prozorro bidding and the state ownership register, and the AMCU
register is a separate adjudicated record.

### What the pairs actually are

**78% are not concealment.** 146 of 188 pairs have firm names sharing a token, for example
ATIS+1 and ATYSBUD, or ETALON-BUDPROEKT and ETALON-BUDINZHYNIRYNH. Two firms in an openly
named group bidding on the same lots is a competition-law question, but nobody is hiding
anything. **42 pairs look unrelated on their face**, and those are the ones worth reading.

**They are pairs, not rings.** This matters because the professor's question was about
rings. Over the pair graph there are 179 connected groups: **172 are a single pair of
firms**, five are groups of three, two are groups of four. The largest cluster in the whole
set is four firms. At this threshold the structure in the data is dyadic, and the "same
ring of companies always submitting bids together" picture is not what shared ownership
produces. One firm appears in three pairs, the maximum.

**Ten pairs put a public body opposite a private firm**, nine of them with unrelated names.
That group includes two regional state road enterprises (oblavtodor) each sharing a person
with a private road builder, a state expert organisation with a private design firm, a
district hospital with a private diagnostic laboratory, a municipal heat utility with a
private energy firm, and a municipal "single customer service", which is a body whose
function is to run procurement, sharing a person with a private firm it co-bids against.
This is a different and more serious category than two private firms in one group, and it
was not visible in any summary statistic. It came out of reading the rows.

**Other structure.** The link is a shared natural person in 179 pairs, a corporate parent
in 4, and both in 5. No pair involves a sole trader, so the RNOKPP coverage gap does not
affect this set. 24 pairs include a firm that has since been dissolved. Median 5 shared
lots, p90 17, maximum 175. The strongest single case by volume is a 1993-registered
commercial firm and a 2009-registered construction company that met on **61 lots** while
sharing an owner whose name appears on only four firms nationally.

### What this is not

**188 is 0.12% of 150,994 recurring pairs.** This is a small, high-purity set, not a map of
the market. The 8.4x enrichment says the screen is selecting something real; it says
nothing about the other 99.88% of recurring pairs, and it is not a basis for any claim
about how common this is.

**Shared ownership is not proof of rigging.** Even in the 19 pairs AMCU has adjudicated,
the register cannot tell you whether the common owner caused the conduct. And in the 78%
with related names, common ownership is disclosed rather than concealed.

### Three bugs found while doing this

The name-relatedness tokeniser did not split on hyphens, so ETALON-BUDPROEKT and
ETALON-BUDINZHYNIRYNH came out as one token each and scored as unrelated. Owner rows that
are companies rather than people were being counted as shared individuals. And the register
repeats some people with a role word appended, so the same human counted twice. All three
are fixed and the figures above are post-fix.

### What I would do next with this

Take the 42 unrelated-name pairs and the 10 public-private ones, which overlap heavily, and
check each against the Prozorro record for the specific lots they met on: who won, at what
margin, and whether the pattern looks like rotation or cover bidding. That is a reviewable
list of about 45 cases rather than a statistic.

---

## Enforcement labels, reincorporation, and the two interactive views

`reproduced` · `enforcement_status.py`, `successor_control.py`, `build_network_data.py`,
`build_pairs_data.py` · `enforcement_status.csv`, `successor_candidates.csv`,
`successor_control.csv`

The professor asked for the companies in the data to be labelled by what happened to them:
found liable or cleared, still allowed to bid or not, and if barred whether the same people
are bidding through other companies. All four are now produced per firm.

### Labels, 4,859 sanctioned firms

| outcome of the AMCU finding | firms | share |
|---|---|---|
| not appealed | 4,523 | 93.1% |
| upheld on appeal | 280 | 5.8% |
| annulled on appeal | 32 | 0.7% |
| appealed, unclear | 22 | 0.5% |
| remanded | 2 | 0.0% |

**878 firms (18.1%) have more than one decision**, the maximum against a single firm being
11. 268 have since been dissolved. 69.9% are findable in the state register by EDRPOU.

Two cautions. An AMCU decision is a regulator's competition-law finding, **not a criminal
conviction**, and nothing here should be written as one. And the annulled count rests on
the same free-text field where two independent classifiers agree at Jaccard 0.27, so 32 is
a point estimate on a quantity whose honest range is roughly 11 to 41.

### Eligibility: there is no ban field and there does not need to be one

Article 17 makes a finding of anti-competitive concerted actions in the previous three
years a mandatory ground for refusing a bidder, so eligibility is derivable rather than
looked up: a firm is inside its exclusion window for three years from its decision date.
`enforcement_status.csv` carries `exclusion_until` for every firm.

Whether they kept bidding is then an observation. Of the 1,758 firms whose decision
predates the end of the bidding extract, 370 appear in the co-bidding data at all and
**76 entered a new co-bidding relationship after their own decision date**. That is a
floor and a bad one: the extract ends 2022-12-31 while decisions run to 2026, and it only
sees a firm when it shares a lot with another firm.

### Reincorporation: the answer is no, and the naive version says yes

556 sanctioned firms have owners who registered 802 new companies after the decision date,
median 490 days after, 40% within the first year. Presented alone that looks damning. It
is not a result, because people register companies all the time and the owners of firms
active enough to be caught are exactly the people who start more of them.

The control is the same person before and after their own decision, which holds their
general appetite for starting companies fixed. It also has to respect the register
snapshot: a firm sanctioned in 2025 has one year of observable "after" against a complete
"before", and counting both as equal windows guarantees a fall. Restricting to decisions
old enough for the full window to be observable:

| window | decisions on or before | firms | registered before | registered after | ratio | sign test |
|---|---|---|---|---|---|---|
| 2 years | 2024-09-20 | 1,592 | 516 | 454 | **0.88x** | p = 0.044 |
| 3 years | 2023-09-20 | 1,157 | 634 | 458 | **0.72x** | p = 6.7e-06 |
| 5 years | 2021-09-20 | 856 | 809 | 474 | **0.59x** | p = 5.2e-14 |

**Owners register fewer companies after being sanctioned, not more.** The successor list
is a prompt to look at individual cases, not evidence of systematic evasion, and the 556
must not be presented as such.

One confound to state with it. The ratio falls as the window lengthens, and the longer
windows straddle February 2022. At five years the "after" period is almost entirely
wartime and the "before" period almost entirely pre-war, so the 0.59x is partly a
collapse in company formation generally. **The two-year window is the cleanest comparison
because both halves sit inside the war, and it reads 0.88x.** Flat to slightly down is the
defensible reading.

### The two interactive views

`ownership_network.html` is the bipartite graph: 1,618 companies on the left, 740 owners
and parent companies on the right, 2,376 register links between them, seeded from the 367
firms in the 188 pairs and extended to every other company those people own. Companies
carry a size tier from money won, a decision count, court outcome, public-body flag and
post-sanction registration flag, with a shortlist panel and CSV export.

`cobidding_pairs.html` is the pair view. Drawing company-to-company lines inside the
bipartite plot was a mistake: they land in the gutter behind the labels and nothing is
readable. A pair is a relationship between exactly two firms, so a pair is a row. Each row
shows both firms with size tier and decision count, the win split as a bar, the lots they
met on, and the owner that links them.

Reading it, the size-mismatch pattern is immediate and was invisible in the aggregate.
**49 of 188 pairs span two or more size tiers.** Among them: a large firm entering 62 lots
at a 69% win rate paired with a small firm entering 18 at **0%**, met on 23 lots; a large
firm on 217 lots at 43% paired with one on 16 at **0%**, met on 13; a large firm on 265
lots at 73% paired with one on 13 at **0%**, met on 12. The sharpest is a pair of
near-identically named firms, both sanctioned, one of them twice, where the smaller has
entered 11 lots and won none.

A small firm losing to a large one is ordinary, which is exactly why the size tier sits on
the row next to the win rate rather than being hidden in a filter. What is not ordinary is
winning nothing across a dozen or more encounters with the same partner you share an owner
with. The decisive test is per-lot rather than firm-level and the query for it is running.

---

## Proxy competition: the per-lot test, and the answer

`reproduced` · `cover_bidding.py`, `cover_bidding_compare.py` ·
`cover_bidding_pairs.csv`, `cover_bidding_compare.csv`

The question was whether a group runs a second company so a lot has two bidders on paper
and one real one. The warehouse returned the per-lot outcome for **all 150,994 recurring
pairs** (qid `01c7bfb0-0103-877d-001b-805b01b2906a`, 1,803s), so each part of the
signature can be measured against a base rate instead of asserted.

**The base rate is the warning.** Among pairs that won three or more of their shared lots
between them, **35.9% are fully one-sided**, one firm having taken every single one.
One-sidedness is ordinary. The only question that matters is whether commonly-owned pairs
are more one-sided than comparable pairs that are not.

### Signature 1: one firm takes everything

| comparison | shares an owner | does not | ratio | p |
|---|---|---|---|---|
| raw, all other pairs | **56.4%** | 35.9% | **1.57x** | 7.1e-06 |
| met on 3 to 5 lots | 71.8% | 53.4% | 1.34x | 0.024 |
| met on 6 to 12 lots | 59.6% | 35.5% | 1.68x | 0.0011 |
| met on 13 or more lots | 32.3% | 15.5% | 2.08x | 0.021 |
| same size tier | 37.1% | 28.0% | 1.33x | 0.258 |
| one tier apart | 54.0% | 42.5% | 1.27x | 0.115 |
| **two or more tiers apart** | **85.7%** | 56.8% | **1.51x** | 0.0018 |

Read the bottom three rows before quoting the first. The raw 1.57x is partly a
composition effect: 49 of the 188 pairs span two or more size tiers and a large firm beats
a small one whether or not they are connected. Matched on size, the effect reaches
significance only where the gap is widest. The same-tier and one-tier strata point the
same way at 1.33x and 1.27x but do not clear significance on 35 and 50 pairs, which is
underpowered rather than null. Matched on how often the pair met, the other obvious
confound, it holds in every band.

### Signature 2: they are frequently the only two in the room

This is the strongest result and it needs no matching. Across the lots each pair bid on
together, the share with **exactly two bidders** is a **median of 60% for pairs sharing an
owner against 15.4% for everyone else** (means 0.562 and 0.286, Mann-Whitney p = 7.5e-18).

Commonly-owned pairs are usually the only two bidders on the lot. That is precisely the
arrangement that converts a would-be single-bidder procurement into a competitive-looking
one, and it is the part of the pattern a contracting authority would see.

### Signature 3: their prices sit closer together

Median ratio between the two firms' bid amounts: **1.022 for pairs sharing an owner
against 1.066 for everyone else**, Mann-Whitney p = 0.018. A 2.2% gap rather than 6.6%.

This is the weakest of the three. It rests on 43 pairs with usable amounts on both sides,
and the direction needs care: bids close together can mean genuine competition as easily
as a cover bid placed just above the intended winner. Alone it proves nothing.

### What the three together say

Pairs sharing a rare owner are usually the only two bidders on their shared lots, one of
them wins nearly all of those lots, and their prices are close. That is the shape of
staged competition.

It remains a shape. The register cannot see intent, and a holding group whose two
subsidiaries genuinely both bid would look the same from outside. The 19 pairs AMCU has
already adjudicated are the subset where someone with subpoena power reached a conclusion,
and the 8.4-fold enrichment of those among the 188 is the reason to take the rest
seriously.

**One number to keep attached to all of it.** 188 pairs is 0.12% of 150,994. Everything
above describes a small, high-purity set and says nothing about the other 99.88%.

## 5 November: the professor's two buyer questions, answered

`reproduced`. Full write-up in C16 (sections B and F).

**Does a contracting officer favour one company beyond what you would expect?** Done at the
level of the buyer (the government body or state company), and since 7 November per named officer (C18); see the
work. Baseline: the supplier's own record at every other buyer, adjusted for how many
bidders each lot had. 371 of 39,582 buyer-supplier relationships (0.9%, at 291 buyers) are
favoured. Not linked to AMCU decisions (0.9% vs 0.9%, p = 0.71). Linked to DASU: among
audits with codes, a tender won by the favoured supplier carries `corruptionAwarded` (a bid
that should have been rejected was not) in 54.6% of cases vs 37.6% for other winners at the
same buyers (1.45x, p = 2e-7).

**How spread out is each buyer's business?** Of 10,096 buyers with 20+ contested awarded
lots, the top supplier holds a median 11.5%; 81 (0.8%) give it half or more. Concentration
mostly tracks small markets (36.8% where 6-20 firms ever bid, 8.3% where over 100 do;
rank correlation -0.67), and 279 of the 290 buyers with a favoured supplier are not
concentrated, so the raw share is a poor screen and the favouritism test is the useful one.
Tenders won by a buyer's biggest supplier more often carry `corruptionAwarded` when audited
(Mantel-Haenszel odds ratio 1.32, p = 3e-9).

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
