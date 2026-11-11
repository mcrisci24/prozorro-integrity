# Corrections and follow-ups from the 22 Oct meeting

Five things said in the meeting are wrong or incomplete, and three of them would change
what the group does next. Worth sending round before they harden.

---

## 1. "The data isn't listing names, it's listing firm names" — this is wrong

Said about the common-name problem, on the basis of an LLM answer. **The LLM was
wrong.**

`data/edr/edr_owners.csv` has 6,262,548 rows and three columns: `edrpou`, `role`,
`party_norm`. `party_norm` is a **person**, as a full three-part Ukrainian name:

```
КОВАЛЬЧУК РУСЛАНА МИКОЛАЇВНА
СОТНІЧЕНКО ОЛЕКСАНДР ОЛЕКСІЙОВИЧ
АБРАМЯН САРКІС ЮРІЙОВИЧ
```

The entire shared-ownership result is built on matching **individual people** across
firms. So the John Smith problem is real and it applies directly.

**The good news is it was already tested and the result survives.** From C9b:

- 170 of the 188 pairs are linked by a full three-part name, not a bare surname
- the median shared name has only **2** distinct variants in the whole register
- **9 pairs of 188** rest on a name too common to carry the claim; they are flagged
- the 8.4x AMCU enrichment **holds at 8.8x** when restricted to the rarest names

So the right answer to the professor is not "names aren't in the data." It is: *"yes,
and here is the collision audit, and the result survives it."* That is a much stronger
position than the one given in the meeting.

---

## 2. "AMCU only publishes the most recent three years, which really screws us"

True of what AMCU publishes **today**. **Already solved, three weeks ago.**

The register was rebuilt by stacking roughly 300 weekly snapshots from data.gov.ua, each
a rolling window. Stacked, they recover the history:

| | |
|---|---|
| span | **2018-04-24 to 2026-09-24** |
| distinct decisions | 1,774 |
| firm-decision rows | 6,929 |
| firms with a joinable 8-digit EDRPOU | 3,409 |

Every URL and SHA-256 is in `data/amcu/manifest.json`. Nobody needs to request older
data from AMCU, and the three-year limit is not a constraint on this project.

---

## 3. "AMCU's data comes from the Prozorro audit data, that's why our numbers matched"

**Two separate claims, and both are wrong in a way that matters.**

**The DASU to AMCU link was tested and it failed.** It was pre-registered before the
numbers were seen, which is exactly why it is worth reporting. If audit findings fed
AMCU prosecutions, gatekeeping-type violations should precede AMCU action more often
than paperwork ones. Result:

> **23.70% vs 25.36%, ratio 0.93x, p = 0.281.** Not significant, and pointing the
> *wrong way*. (C7 §12)

**DASU and AMCU are different legal instruments, not two views of one pipeline:**

| | DASU | AMCU |
|---|---|---|
| what it is | state audit of a **buyer's** procedure | competition ruling on **bidders'** conduct |
| law | procurement law | competition law |
| who is named | the procuring entity | the colluding firms |
| outcome | a finding | a fine, appealable to commercial court |

**And "our numbers matched" was about something else entirely.** Matt's count and mine
agreed on **shared-owner pairs** (~188–195 each). That tells us two analysts counting
ownership links agree. It says nothing about DASU feeding AMCU.

**"Prozorro recommends specific cases to AMCU"** was also stated. I have found no
evidence for it in the data or the documentation. Flagging it as unverified rather than
contradicting it — but it should not be repeated as fact, and it is a good question for
Roman.

---

## 4. "30% were found guilty and fined, 54% was administrative stuff"

Those are **NAZK** numbers, not AMCU. From C10, on the national corruption-offenders
register: 30.0% Criminal Code, 53.8% administrative code, 44% late asset-declaration
filings.

**AMCU's register is 100% bid rigging.** Every row is a *спотворення результатів торгів*
decision. There is no administrative-versus-real split inside it.

---

## 5. "Out of the top 100, 94 are repeating companies"

Correct, and it was a **bug in my model evaluation**, now fixed. Ranking *pairs* let one
prolific sanctioned firm occupy 94 of the top 100 and report it as 98% precision.
Scoring is now per **firm**. Honest number: **62% precision in the top 50** against a
17.6% base rate.

Related: the split was also broken — 9,667 firms appeared in both train and test. Fixed,
and the code now asserts zero overlap.

---

# The professor's actual asks, and where each stands

**"Make it multi-class — predict the type of corruption, not just binary."**
Doable on DASU, which is Peter's half: 14 named categories recovered at 0.836 micro F1
(C6). **Not doable on AMCU**: the register has no type field, and the reasoned decision
texts that would carry one are the 324 PDFs behind Akamai returning 403. So the
multi-class target has to be the DASU violation type, and it must not be described as
corruption type.

**"Come up with categories for action — identify the types of groups that exist."**
This is the strongest suggestion in the meeting and it is mostly unbuilt. Partly done:
k=10 unsupervised clustering of violation text (C7), fully blind to the codes. Not done:
clustering the **firm pairs** by behaviour. That would give a typology, not a score, and
it sidesteps the whole problem that the binary model mostly predicts enforcement.

**"Do exploratory analysis to nail down features, then dimensionality reduction."**
Feature audit is done and it is the uncomfortable part. Five size and activity features
alone reach firm AUC **0.758**; all 27 features reach 0.752 (C12). Seven learners,
including two neural nets, land within 0.01 of each other. **Dimensionality reduction
will not help** — the problem is not too many features, it is that the label is
enforcement.

**"The size features seem to be driving it, I'm worried they skew things."**
Correct, and now quantified. Size-matched test (C12 addendum): with size held constant,
behaviour still separates (AUC 0.678), but **five of seven theory-signed features point
the wrong way** — sanctioned firms are *less* often the only two bidders and bid in
*more* competitive lots. That is enforcement, not collusion.

---

# One new result since the meeting

Bid-submission timing, computed from BRONZE because GOLD's version of the signal is
empty. 531,536 co-bidding pairs:

| | mean | pairs doing it on **every** shared lot |
|---|---|---|
| filed within an hour of each other | 28.5% | 21,991 |
| within ten minutes | 16.6% | **6,723** |
| within one minute | 0.7% | 3 |

Median gap is about 17 hours, so most co-bidders are not synchronised. **6,723 pairs
file within ten minutes of each other on every single shared lot.** That is hard to do
by accident and, unlike every other feature tried, it is not a size proxy. Next step is
putting it through the size-matched test.

---

# Also worth telling the professor

Twelve of GOLD's 83 engineered signal columns are **NULL in all 28,753,062 rows** (C13),
including `FLAG_BIDDER_SANCTIONED_BY_AMCU` and `SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP`.
I had previously told the group that the first of those meant Matt already had AMCU data
in Snowflake. He does not. **There is no AMCU data in the warehouse at all**, which makes
the locally rebuilt register the only copy in the project.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
