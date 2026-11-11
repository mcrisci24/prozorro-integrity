# Class update — Mark Crisci, 22 Oct 2026

## The headline

**Ukraine does not criminally prosecute bid rigging. At all.** I pulled all 14 years of
the Unified State Register of Court Decisions (data.gov.ua, free, CC-BY):

- 110,933,994 court documents, 2013 to 2026
- 17,746 procurement and anti-competitive cases
- **0 criminal convictions in any of them**
- same courts, same period: 1,326,658 criminal verdicts including 15,289 for bribery

So corruption *is* prosecuted, in volume. Bid rigging specifically is routed to the
Anti-Monopoly Committee (AMCU) as competition law, the way the EU handles it. This
answers the "criminal vs administrative" question from meeting 4 definitively.

## What this changes about our labels

Three things were being collapsed into one word:

| | what it actually is |
|---|---|
| DASU finding | an auditor says a buyer broke a procedure rule. Often genuinely paperwork. |
| **AMCU decision** | **adjudicated finding that firms colluded on a tender**, fined, upheld in 91% of 424 appeals |
| criminal conviction | does not exist for this conduct in Ukraine |

**We should describe our target as "adjudicated bid rigging," not "corruption."**

## Supporting finding

NAZK's state register of corruption offenders (61,395 records) independently confirms
how loosely "corruption" is used here:

- 44% of it is **late filing of an asset declaration**
- only 30% is Criminal Code; 54% is administrative
- **0.06%** mentions procurement at all

Two different agencies, two registers, same conclusion. Confirms what I found in the
DASU codes.

## Results that still stand

- recurring co-bidders share an owner **24x** more often than chance (p=1.5e-91)
- in the strict set of 188 pairs, **both** firms carry an AMCU decision 10.1% of the
  time vs a 1.2% base rate: **8.4x** (p=3.0e-12)
- that survives every test for common-name collisions, holding at **8.8x** on the
  rarest names
- commonly-owned pairs are the **only two bidders** on a median 60% of shared lots vs
  15.4% (p=7.5e-18)

## Negative results (reported, not buried)

- the DASU↔AMCU join fails a pre-registered test (0.93x, p=0.281)
- the NAZK name join fails its own permutation null: 20,176 raw matches, 12,840 expected
  by chance, and the signal gets *worse* on rarer names
- sanctioned owners reincorporate **less**, not more (0.88x)
- 3.8% of firms and 11.7% of money are adjudicated, so not "99% corrupt"

---

## Questions I expect, and short answers

**"If AMCU is only administrative, is it worth anything?"**
Yes. It's an adjudicated finding of collusion against named firms, upheld on appeal 91%
of the time. The EU enforces cartels the same way. Requiring a criminal conviction
defines an outcome variable nothing can satisfy.

**"Couldn't the courts just be bought?"**
Partly testable, and the evidence doesn't support it at the appeal stage: of 424 AMCU
appeals, 358 upheld and 34 annulled. A 91% affirmance rate isn't purchased judges. It
says nothing about whether AMCU opens cases in the first place.

**"Why did your officer count differ from Matt's?"**
It didn't. Both are ~188–195 strict pairs. The "thousands" was a mislabelled chart on my
end — a context graph, not a finding count. Fixed.

**"Could media reports give us conviction labels?"**
They'd measure media attention, not conviction, and would skew to large and political
cases. Also there are no bid-rigging convictions to find. Useful for generating
candidates, not as ground truth.

**"What about the redacted part of wartime procurement?"**
Still a selected sample. Every defense result stays conditional. Unquantified so far.

**"What's the three-way join?"**
Snowflake (who bid against whom) + EDR company register (who owns what) + AMCU (who was
adjudicated). No single person on the team held all three until this week.

## Open items

- three-way train/test/validate split (currently two-way, so 0.836 F1 is optimistic)
- `SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP` sits unused in the warehouse and is the
  best signal for collusion that a registered-ownership screen cannot see
- AMCU records request drafted, not sent

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
