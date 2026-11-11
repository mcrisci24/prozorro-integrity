# C11. Ukraine does not prosecute bid rigging as a crime

`reproduced`, `analysis/court/`, 2026-10-22. Scripts: `fetch_court.py`,
`court_enforcement_route.py`.

This document exists because of a question Mark asked about a claim I had made too
confidently. I had written that the project has no criminal label for any bidder and
that the reason is a field the state withholds, namely the RNOKPP that NAZK does not
publish (C10). **That explanation was too narrow and I had not checked the obvious
place.** The correction follows.

## The source

Єдиний державний реєстр судових рішень, the Unified State Register of Court Decisions,
is published on data.gov.ua as one archive per year, CC-BY. 2022 is 238 MB compressed
and 1.2 GB expanded. It is metadata rather than text: `doc_id`, court, judgment form,
justice kind, cause category, case number, dates, judge, and a URL to the full text.

2022 holds **5,823,307 documents**, of which 1,318,417 are criminal and **66,531 are
criminal verdicts** (вирок).

## The finding

Every case carries a justice kind and a cause category, and the category list includes
procurement and anti-competitive conduct. So we can ask directly which branch of the
courts hears a bid-rigging case.

**2022**

| category | criminal | commercial | administrative |
|---|---|---|---|
| Порушення законодавства про закупівлі | **0** | 0 | 436 |
| щодо антиконкурентних узгоджених дій | **0** | 423 | 0 |
| про антиконкурентні дії органів влади | **0** | 47 | 0 |
| **total** | **0** | 470 | 436 |

**2021**

| category | criminal | commercial | administrative |
|---|---|---|---|
| щодо антиконкурентних узгоджених дій | **0** | 771 | 0 |
| Порушення законодавства про закупівлі | **0** | 0 | 756 |
| про антиконкурентні дії органів влади | **0** | 62 | 0 |
| **total** | **0** | 833 | 756 |

**Zero criminal cases out of 2,495 across two years.**

## Extended to fourteen years

Two years is an anecdote. Every yearly archive from 2013 to 2026 was downloaded and
counted, `analysis/court/criminal_route_series.py`.

| year | all documents | criminal verdicts | procurement cases | criminal docs | **convictions** | commercial | admin |
|---|---|---|---|---|---|---|---|
| 2013 | 7,704,258 | 133,321 | 866 | 0 | **0** | 0 | 865 |
| 2014 | 5,714,427 | 115,866 | 853 | 2 | **0** | 0 | 851 |
| 2015 | 12,275,301 | 161,784 | 2,057 | 4 | **0** | 0 | 2,053 |
| 2016 | 8,773,262 | 101,290 | 935 | 0 | **0** | 0 | 935 |
| 2017 | 7,377,311 | 95,854 | 427 | 0 | **0** | 0 | 427 |
| 2018 | 7,474,808 | 92,348 | 440 | 0 | **0** | 0 | 440 |
| 2019 | 7,778,328 | 88,748 | 1,262 | 0 | **0** | 0 | 1,261 |
| 2020 | 7,192,348 | 79,758 | 1,563 | 0 | **0** | 798 | 765 |
| 2021 | 8,397,897 | 85,638 | 1,589 | 0 | **0** | 833 | 756 |
| 2022 | 5,823,307 | 66,531 | 906 | 0 | **0** | 470 | 436 |
| 2023 | 7,836,262 | 92,075 | 946 | 4 | **0** | 416 | 526 |
| 2024 | 8,106,511 | 84,929 | 1,801 | 0 | **0** | 1,300 | 501 |
| 2025 | 8,854,718 | 76,991 | 1,891 | 0 | **0** | 1,441 | 450 |
| 2026 | 7,625,256 | 51,525 | 2,210 | 0 | **0** | 1,737 | 473 |
| **total** | **110,933,994** | **1,326,658** | **17,746** | **10** | **0** | 6,995 | 10,739 |

**Across 110.9 million court documents spanning fourteen years, Ukraine's courts
recorded 17,746 procurement and anti-competitive cases and issued zero criminal
convictions in them.**

The ten criminal-branch documents are interim rulings and procedural orders, not
verdicts; inspected individually for 2015 and 2023. Over the same period the same
courts issued 1,326,658 criminal verdicts in total, 15,289 of them for offences
involving an undue advantage. **The courts are not failing to prosecute corruption.
They prosecute it in volume. Bid rigging specifically does not arrive as a criminal
charge.**

## Is this because the courts are captured?

A fair hypothesis, and partly testable. If firms were buying their way out, AMCU
decisions taken to court would be overturned at a high rate. They are not.

| AMCU decisions | n | share |
|---|---|---|
| in the register | 6,929 | |
| appealed to commercial court | 424 | 6.1% |
| of appeals decided either way | 392 | |
| **upheld** | **358** | **91.3%** |
| **annulled** | **34** | **8.7%** |

A 91.3% affirmance rate is not what systematic purchase of judges at the appeal stage
looks like. That is evidence against capture **at this specific stage only**. It says
nothing about whether AMCU opens cases, whether prosecutors charge, or what happens in
the 93.9% never appealed.

The simpler explanation for the zero fits the evidence better and requires no
conspiracy: **Ukraine treats bid rigging as a competition-law matter by design.** It is
handled administratively by AMCU with appeals to commercial courts, which is broadly
how the EU handles it too. An institutional routing decision, not a cover-up.

That distinction matters for how this is written up. The data supports "Ukraine does
not criminalise bid rigging in practice." It does not support "Ukraine's courts are
bought", and asserting the second from this evidence would be wrong and would be easy
for a critic to dismantle.

For contrast, Ukraine prosecutes corruption criminally in volume: 1,085 verdicts in
2022 for offering a bribe to an official, 319 for embezzlement by abuse of office, 160
for accepting a bribe.

**Procurement and bid-rigging cases are heard as commercial disputes, which are appeals
against AMCU, and as administrative cases. AMCU is the terminal enforcement action.**

## What this corrects

The absence of a criminal label on any bidder in this project is **not primarily a
data-access problem**. The convictions largely are not being produced. Even if NAZK
released the RNOKPP tomorrow, it would link officials to firms; it would not create
criminal bid-rigging convictions that the courts are not issuing.

## Could text mining find cases the category index misses?

Mark's question, and the right one: a criminal case charged as embezzlement or abuse of
office could factually be a procurement collusion case, categorised by the charged
article rather than by the conduct. The category index would miss it entirely.

**Tested by sampling.** 200 criminal corruption verdicts from 2022 drawn at random
(seed 11), full text fetched and parsed.

| | share of 200 | 95% CI |
|---|---|---|
| mentions procurement or a tender | **2.0%** | 0.1 to 3.9 |
| contains a parseable EDRPOU | 9.0% | 5.0 to 13.0 |
| names a company | 29.0% | 22.7 to 35.3 |
| **procurement AND an EDRPOU** | **0.5%** | 0.0 to 1.5 |
| person names redacted to ОСОБА_n | **100%** | |

Applied to the 1,842 criminal corruption verdicts of 2022:

- roughly **37 per year** touch procurement, with a wide interval of 1 to 73
- roughly **9 per year** are both about procurement and carry an EDRPOU you could join on

**A correction to my own working, in the open.** A first sample of 25 documents gave
12% and I said so mid-analysis. At n=200 it is 2.0%. The first figure was noise and the
difference matters: it is the difference between roughly 220 cases a year and roughly
37. Quote the second.

## So is it a real gap, and is it worth filling?

**It is a real gap.** The category index assigns zero criminal cases to procurement, and
text mining finds roughly 37 a year that mention it. Those cases exist and are invisible
to anyone searching the index. No one appears to have built this.

**It is technically easy.** The texts are free, CC-BY, about 1.6 seconds each and
parallelise fine at 8 threads. A full sweep of one year's 66,531 criminal verdicts is a
few hours; ten years is a weekend.

**It is small.** Ten years would yield on the order of 370 procurement-touching criminal
verdicts, of which perhaps 90 carry an EDRPOU. Against that, the AMCU register already
gives **6,929 adjudicated decisions attached to firms by EDRPOU with no text mining at
all**. The criminal corpus would add tens of firms where AMCU gives thousands.

**It cannot identify people, ever.** 100% of sampled criminal verdicts redact individual
names to ОСОБА_1. Whatever else this corpus is good for, it cannot name a person, and it
cannot be joined to the EDR owner register.

### The honest recommendation

Do it as a **separate, publishable contribution**, not as a dependency of the current
work. Its value is mostly the negative finding already in hand, which is cheap and
striking: *Ukraine's courts heard 17,746 procurement and bid-rigging cases across fourteen
years and issued not one criminal conviction.* That is a statement about enforcement policy, it
is directly relevant to the anti-corruption community, and it needed fourteen
downloads rather than a weekend of scraping.

The derived dataset of ~370 procurement-touching criminal verdicts is a reasonable
second paper. It is not the thing that makes the current analysis work, and it should
not block it.

## Reproducing

```
py -3.12 analysis/run.py fetch_court --list
py -3.12 analysis/run.py fetch_court --year 2022
py -3.12 analysis/run.py court_enforcement_route --year 2022
```

Needs `striprtf` for the text sampling. The archives are gitignored at 238 MB each.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
