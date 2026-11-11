# C10. The NAZK corruption-offenders register: what it settles, and what it cannot

`reproduced`, `analysis/nazk/`, 2026-10-22. Scripts: `fetch_nazk.py`, `nazk_join.py`,
`nazk_offences.py`.

Єдиний державний реєстр осіб, які вчинили корупційні або пов'язані з корупцією
правопорушення. Dataset `560e5f5d-0b8b-491e-a0b1-72eb08602edc`, CC-BY, published by
NAZK with a bulk JSON download and a live API at `corruptinfo.nazk.gov.ua`.

**61,395 records** after taking the union of the 2024-11-05 snapshot (49,957) and the
live API (31,312) and deduplicating on the register's own id. Neither source alone is
complete: the live API returns 30,083 fewer records than the snapshot but carries
entries up to 2026-10-19. Use both.

Rule 8 is in force throughout. These are overwhelmingly public officials. **No
individual is named in any script output or in this document.**

---

## Part 1. The join to company ownership fails

### What the register carries

Checked rather than assumed: `id`, punishment type, entity type, three-part name at the
moment of the offence, offence name, punishment text, court case number, sentencing
date, court, and criminal-code articles.

**No EDRPOU. No RNOKPP. No tax number. No employer. No legal entities at all** (every
one of the 61,395 records is `Фізична особа`, a natural person). The only possible join
is on a name string.

### Why that is hard here, and how it was tested

55,105 distinct court-decision names against **1,899,463 distinct three-part owner
names**. At that scale chance collision is the default outcome, not a footnote.

The control is a **permutation null**: patronymics are reshuffled within surname, which
produces names exactly as common as the real ones but belonging to nobody in
particular, and the whole match is re-run. 10 trials.

| cohort | names | matched | expected by chance | lift |
|---|---|---|---|---|
| court decisions | 55,105 | 20,176 | 12,840 | 1.57x |
| disciplinary sanctions | 3,149 | 895 | 779 | 1.15x |

20,176 matches sounds like a result. **12,840 of them are chance.**

### The test that settles it

If the excess were real people, it would get *stronger* on rarer names, which is
exactly what happened with the AMCU ownership result in C9b. It does the opposite.

| cohort | pool cut | names | matched | expected | lift |
|---|---|---|---|---|---|
| court decisions | <= 20 | 33,342 | 17,211 | 11,644 | 1.48x |
| court decisions | <= 5 | 22,284 | 10,248 | 7,904 | 1.30x |
| court decisions | <= 1 | 10,429 | 5,134 | 4,729 | **1.09x** |
| disciplinary | <= 1 | 552 | 199 | 198 | **1.00x** |

**The lift collapses toward 1.00 precisely where the inference should be strongest.**
That is the signature of an artefact, not a finding. The direction is also conservative:
reshuffling breaks the real correlation between surname and patronymic, so permuted
names are slightly less plausible than real ones, the null is slightly too low, and the
true lift is therefore even closer to 1.00 than the table shows.

### The cohort test that closes it

One objection to the above deserved its own test. Most of this register is public
officials, and officials are largely barred from owning businesses in Ukraine, so a
weak overall signal might only mean the two populations genuinely barely overlap rather
than that the method is broken.

There is one cohort where overlap should exist if it exists anywhere: people convicted
of **offering** a bribe to an official under Art. 369. Those are private parties by
construction, not officials, and they are exactly the people who might own a company
bidding for contracts.

| cohort | names | matched | expected by chance | lift |
|---|---|---|---|---|
| **bribe givers** (offered to an official) | 11,479 | 3,352 | 2,876 | **1.17x** |
| bribe takers (officials) | 3,218 | 1,182 | 1,067 | 1.11x |
| declaration paperwork (officials) | 27,344 | 9,607 | 6,528 | **1.47x** |

**The result is backwards from any causal story.** The cohort that should overlap with
company owners shows the least excess. The cohort that should overlap least, officials
filing their asset declarations late, shows the most. No account of real people owning
real firms produces that ordering.

What it does show is that the residual lift tracks something about name structure and
population composition rather than person identity. Declaration filers are a large,
demographically broad slice of the civil service whose names are drawn from much the
same distribution as the general population; bribery convictions skew regionally in
ways a within-surname permutation does not reproduce. Whatever the residual is, it is
not people.

### Verdict

**`contradicted`. The NAZK register cannot be joined to company ownership by name
alone.** Any count produced that way is majority noise, and tightening the name filter
makes the signal worse rather than better.

For the record, the raw upper bounds, which should not be quoted without this caveat
attached: 20,176 matched names touch 68,043 firms, 1,081 of which appear in the 150,994
recurring co-bidding pairs and 18 in the 188 strict pairs. Applying the 1.09x figure
from the rarest stratum, essentially none of those 18 survive as evidence.

**What would unblock it:** the RNOKPP, which NAZK holds and does not publish. That is a
concrete, narrow ask, and a better subject for a Law 2939-VI request than the AMCU
decision texts, because it is a single field rather than 324 documents.

**What already works, and is the thing not to lose sight of:** the AMCU register gives
adjudicated findings **against firms, by EDRPOU**, with no name matching needed
anywhere. That is why the 8.4x in C9b stands and this does not. For attaching an
adjudicated label to a company, AMCU is the instrument this project has; NAZK is a
person-level register about officials and was never going to be a substitute.

---

## Part 2. What the register settles without any join

This is the part that matters, and it needs no join at all. It answers the question
asked in the first meeting: **are corruption labels criminal corruption, or
administrative paperwork?**

### The register's own label is misleading

| punishment type | records | share |
|---|---|---|
| Судове рішення (court decision) | 58,175 | 94.8% |
| Дисциплінарне стягнення (disciplinary sanction) | 3,220 | 5.2% |

Read naively that is 95% criminal. **It is not.** A Ukrainian court also hears
administrative offences under the Code of Administrative Offences (КУпАП), and a КУпАП
ruling is a court decision without being a criminal conviction. Recovering the code
actually applied, from the punishment text and the cited articles:

| code applied | records | share |
|---|---|---|
| Criminal Code (КК) only | 18,405 | **30.0%** |
| Administrative Offences Code (КУпАП) only | 33,004 | **53.8%** |
| both | 1 | 0.0% |
| not identifiable from the text | 9,985 | 16.3% |

**Under a third of the national corruption register is criminal.**

### What the offences actually are

| family | records | share | of which Criminal Code |
|---|---|---|---|
| declaration paperwork | 27,069 | **44.1%** | 405 |
| bribery: offering or giving | 14,189 | 23.1% | 13,857 |
| failure to report a conflict of interest | 6,485 | 10.6% | 1 |
| other | 4,641 | 7.6% | 188 |
| embezzlement or misappropriation | 4,246 | 6.9% | 2,931 |
| bribery: accepting | 2,372 | 3.9% | 985 |
| restrictions on gifts, business, employment | 1,169 | 1.9% | 0 |
| conflict of interest, acting on it | 694 | 1.1% | 0 |
| abuse of office | 512 | 0.8% | 27 |
| illicit enrichment | 12 | 0.0% | 6 |
| trading in influence | 6 | 0.0% | 5 |

Collapsed:

- **paperwork and disclosure failures: 56.6%**
- bribery and influence: 27.0%
- embezzlement or abuse of office: 7.7%

**The single commonest entry in Ukraine's national corruption-offenders register is
late filing of an asset declaration.**

### Almost none of it is about procurement

**37 records out of 61,395, or 0.06%**, mention procurement anywhere in the offence
name, punishment text or cited articles. 26 of those are accepting a bribe.

---

## Part 3. What this changes

1. **It independently confirms C7.** C7 established from the DASU codes that what gets
   recorded as a violation is gatekeeping and paperwork rather than theft, and that
   finding rested on one agency's coding practice. Here is a different agency, a
   different register, a different legal instrument and a different purpose, producing
   the same shape: 56.6% paperwork. Two independent sources now say the same thing, so
   this is a property of how Ukraine records corruption, not an artefact of DASU.

2. **It sharpens how every number in this project must be described.** If the state's
   own corruption register is 44% late declaration filings and under a third criminal,
   then "corruption" in Ukrainian administrative practice is a far broader category
   than the English word implies. No DASU code, no AMCU decision and no model output in
   this work should be described as corruption without saying which of these it is.

3. **It does not give us a criminal label for procurement.** 0.06% procurement overlap,
   and the join that might have reached company owners does not survive its own null.
   The honest position is that this project still has **no criminal corruption label**
   it can attach to a firm or a tender, and the NAZK register does not supply one.

4. **It makes the AMCU result look better by contrast.** The 8.4x in C9b held up as
   names got rarer. This one collapsed. Same analyst, same machinery, same country,
   same kind of name join. That the method reports a failure when the data cannot
   support the claim is the reason to believe it when it reports a result.

---

## Reproducing

```
py -3.12 analysis/run.py fetch_nazk        # both snapshots, ~134 MB
py -3.12 analysis/run.py nazk_offences     # Part 2, no join, fast
py -3.12 analysis/run.py nazk_join         # Part 1, needs edr_owners.csv
```

`nazk_join.py` needs the EDR owner register, so run `fetch_edr` and the two parse
scripts first. `nazk_offences.py` needs neither and runs on a fresh clone.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
