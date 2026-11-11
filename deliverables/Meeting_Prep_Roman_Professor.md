# Meeting prep: Roman and the professor

Every number below was read off a file this morning, and the file is named next to it.
Nothing here is from memory.

---

## 1. What the pipeline actually combines

Three sources. Until two weeks ago no single person on the team held all three, which
is why Matt's officer count and mine looked different.

```
  PROZORRO (Snowflake, Matt's warehouse)        who bid against whom
      28,779,842 raw tender records
          |  three passes over BRONZE, ~30 min each
          v
      150,994 pairs of firms that met on the same lot 3+ times, Dec 2019 - Dec 2022
          |
          |  + EDR company register (public, data.gov.ua, 6,262,548 owner records)
          |      -> who owns what
          |  + AMCU bid-rigging register (rebuilt from ~300 weekly snapshots)
          |      -> who has been ruled against
          v
      188 pairs that co-bid repeatedly AND share a rare registered owner
```

**The one thing to be clear about:** the warehouse has neither the company register nor
the AMCU data. Twelve of GOLD's 83 engineered columns are NULL in all 28.7 million
rows, including `FLAG_BIDDER_SANCTIONED_BY_AMCU`. Our rebuilt AMCU register is the only
copy the project has.

---

## 2. The findings, with where each one comes from

### A. Recurring co-bidders share owners 24x more often than chance

| | |
|---|---|
| number | 24x, p = 1.5e-91 |
| data | Prozorro (co-bidding) + EDR (ownership) |
| file | `data/gold/cobid_ownership_results.csv` |
| script | `analyses/amcu/cobid_ownership_test.py` |

**Two controls, and the second is the one that matters.** Control A pairs firms at
random from the whole bidding population. Control B re-pairs *the same firms* that
appear in real co-bidding pairs, shuffled so nobody is with their actual partner. B
answers "maybe firms that co-bid a lot are just unusual" by holding the population
fixed and varying only who met whom.

### B. Both firms in those pairs carry an AMCU ruling 8.4x more often

| | |
|---|---|
| number | 19 of 188 pairs, 10.11% vs a 1.21% base rate, p = 3.0e-12 |
| data | all three sources |
| file | `data/gold/cobid_pairs_cap10_DETAIL.csv` |

**This is the strongest result in the project.** It survives every test for name
collisions (next item).

### C. The shared names are real people, not coincidences

| | |
|---|---|
| numbers | 170 of 188 are full three-part names; median 2 variants; 9 pairs too common |
| data | EDR |
| file | `data/gold/name_collision_audit.csv` |

Ukrainian surnames concentrate heavily, so the obvious objection is that these are the
local equivalent of John Smith. **The 8.4x holds at 8.8x when restricted to the rarest
names.** If collisions were driving it, tightening would weaken it. It strengthens.

**Say this before anyone asks it:** 9 pairs of 188 do rest on a name too common to
carry the claim. They are flagged in the file.

### D. Proxy competition: one firm wins everything

| | |
|---|---|
| numbers | one firm takes every win in 56.4% of commonly-owned pairs vs 35.9% (p=7.1e-06); only two bidders on a median 60% of shared lots vs 15.4% (p=3.7e-18) |
| data | Prozorro + EDR |
| file | `data/gold/cover_bidding_compare.csv` |

**It is not bid rotation.** Rotation means taking turns. Commonly-owned pairs are
*less* likely to alternate (23.1% balanced vs 39.1%). One firm consistently wins. That
is the shape of cover bidding, where the loser exists to make the auction look
contested.

**n = 117 commonly-owned pairs.** Small. Niche markets genuinely have two or three
suppliers, which explains "only two bidders" innocently. It does not explain why one of
them wins every single time at a rate well above comparable pairs.

### E. Ukraine does not criminally prosecute bid rigging

| | |
|---|---|
| numbers | 110,933,994 court documents, 14 years, 17,746 procurement and anti-competitive cases, **0 criminal convictions** |
| data | Unified State Register of Court Decisions, data.gov.ua, 14 yearly archives |
| file | `data/gold/criminal_route_series.csv` |

Over the same period the same courts issued 1,326,658 criminal verdicts including
15,289 for bribery. **So corruption is prosecuted, in volume. Bid rigging specifically
is routed to AMCU as a competition-law matter**, the way the EU handles cartels, with
appeals to commercial courts.

**This is probably the most publishable thing we have** and it cost fourteen downloads.

### F. "Corruption" in Ukrainian practice is mostly paperwork

| | |
|---|---|
| numbers | NAZK register, 61,395 records: 44% late asset-declaration filings, 30.0% Criminal Code, 53.8% administrative, **0.06% mention procurement** |
| file | `data/silver/nazk_offences.csv` |

Independently confirms what the DASU codes showed, from a different agency with a
different legal instrument. Two sources, same shape.

---

## 3. What we do NOT have, said first rather than extracted

- **No criminal conviction label for any bidder.** Three independent attempts: the NAZK
  name join failed its own permutation null, the court texts redact all individual
  names, and the convictions largely do not exist (finding E).
- **A prediction model that mostly predicts firm size.** Five size features reach AUC
  0.758; all 27 reach 0.752. Seven learners including two neural nets land within 0.01
  of each other. It ranks candidates for review at 3.5x; it does not detect collusion.
- **Absence is not innocence.** A firm with no AMCU ruling has not been cleared, it has
  not been investigated. Anything modelled on this label is positive-unlabelled.
- **Our screen only catches the careless.** 146 of 188 pairs openly share a name token.
  Anyone who reads the register once puts a different name on the second company. The
  188 is a floor, not an estimate.
- **Wartime defence procurement is redacted.** Every defence result stays conditional.

---

## 4. Questions for Roman, who is the only one who can answer these

1. **Is there any route by which a bid-rigging case becomes criminal in Ukraine?** We
   find zero in 14 years. Is that correct as a matter of law, or are we looking in the
   wrong register?
2. **Does Prozorro or DASU formally refer cases to AMCU?** It was stated in our last
   meeting that it does. We tested the DASU-to-AMCU link and it failed (0.93x,
   p = 0.281, pointing the wrong way). Is there a referral channel we are not seeing?
3. **Who actually triggers an AMCU investigation?** Our model predicts enforcement
   rather than conduct, and sanctioned firms bid in *more* competitive lots than
   matched controls. That looks like complaint-driven enforcement. Is it?
4. **Would AMCU release fine amounts and the reasoned decision texts** on a Law 2939-VI
   request? The register has no fine column and the PDFs are behind bot protection.
5. **Does NAZK publish RNOKPP to researchers?** It is the one field that would make the
   corruption register joinable to companies.
6. **Is the three-year publication window a policy or a technical limit?** We worked
   around it by stacking weekly snapshots, but it is worth knowing.

---

## 5. Likely challenges, and the short answer

**"If AMCU is only administrative, is any of this worth anything?"**
It is an adjudicated finding that named firms colluded, fined, and upheld in 91% of 424
appeals. The EU enforces cartels the same way. Requiring a criminal conviction defines
an outcome variable that nothing in Ukraine can satisfy.

**"Couldn't the courts just be bought?"**
Testable at one stage, and the evidence does not support it there: 358 of 392 decided
appeals upheld AMCU. A 91% affirmance rate is not purchased judges. It says nothing
about whether AMCU opens cases in the first place.

**"Your officer count differed from Matt's."**
It did not. Both are about 188 to 195 strict pairs. The thousands was a context graph
on a chart of mine, mislabelled. Fixed.

**"Why should I believe the 8.4x?"**
Because the same machinery reported failure four times in the same session: the NAZK
join, the DASU-AMCU link, bid timing and the capacity sweep all came back negative and
are written up as carefully as the positive results.

**"What is the deliverable?"**
Two papers. One: Ukraine produces no criminal record of bid rigging, so any screen must
be built on administrative adjudication. Two: here is such a screen, at 8.4x, with its
floor stated.

---

## 6. If you show one thing

`deliverables/methods_tree.html` — the whole project as one diagram, 56 steps across
five tracks, colour-coded by finding, negative result and withdrawn claim. Click any
box for what was done and why.

Everything is pushed to `mark/audit` on the GitHub repo. Clone, then
`py -3.12 analysis/run.py --check` tells you what is missing and how to get it.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
