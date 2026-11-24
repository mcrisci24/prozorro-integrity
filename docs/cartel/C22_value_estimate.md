# C22. What the Integrity Console could save: by agency and for Ukraine

`reproduced`, 2026-11-19. Script: `analysis/studies/9_value_estimate/value_at_stake.py`
(`py -3.12 analysis/run.py value_at_stake`). Output: `data/gold/value_at_stake.json`.
Queries (all aggregates, read-only): `01c88498-0104-21b7-001b-805b01f85062` (by year and buyer kind),
`…21bc-001b-805b01f8604a` (DASU join), `…21c1-001b-805b01f81036` (confirmed cases),
`…21ba-001b-805b01f87052` (unaudited tenders), `…21bc-001b-805b01f86052` and `…86056` (monitoring stages),
`…21c8-001b-805b01f8406a` (DASU by year).

## Short answer

Only part of the value can be priced, and that part is smaller than a headline would suggest.

- **Only one of the eight X-ray checks has a price: "cheapest bid lost".** When the cheapest bid
  is rejected without legal grounds, the buyer overpays by the difference between the winning bid
  and the cheapest one. DASU records that finding (`rejectionOfBidsNotByLaw`), so the overpayment
  can be measured. The other seven checks are unpriced, and so is the time an auditor saves.
- **Ukraine.** The tool brings to an auditor's attention an estimated **0.14 to 0.67 billion ₴ a year** of
  overpayment from unlawful rejections in tenders DASU never monitored. At DASU's current rate of
  getting violations corrected, that is **0.04 to 0.18 billion ₴ a year** actually recovered or
  prevented. At the National Bank of Ukraine rate for 19 November 2026 (₴45.20 per dollar), that
  is $3 to 15 million identified and $0.8 to 3.9 million corrected a year. (The first draft
  of this note used 41 ₴ per dollar from memory, which was wrong.)
- **The range is wide for one reason:** DASU audits tenders it already suspects, so we do not know
  how often unlawful rejection happens in the flagged tenders nobody audited. A random audit of
  about 300 such tenders would narrow it (see "What would narrow it").

Every overpayment figure here is "found by DASU", a detected irregularity, not a conviction.
Unaudited tenders are unlabeled, not clean.

## Ukraine as a whole

### The money at stake

The data covers every competitive lot with 2+ bidders where every bid is priced and a winner is
named. The gap is counted only where the winner bid at most twice the cheapest; larger premiums
are mostly placeholder or erroneous bids.

| year | lots | cheapest bid lost | winning bids, bn ₴ | gap, bn ₴ | gap, no cap, bn ₴ | premium over 100% (lots) |
|---|---:|---:|---:|---:|---:|---:|
| 2020 | 29,095 | 18.5% | 38 | 0.91 | 1.00 | 255 |
| 2021 | 31,052 | 17.6% | 53 | 0.32 | 0.84 | 347 |
| 2022 | 20,943 | 20.0% | 49 | 1.30 | 1.78 | 130 |
| 2023 | 80,778 | 28.0% | 230 | 6.77 | 7.82 | 700 |
| 2024 | 81,011 | 27.0% | 314 | 8.39 | 10.71 | 623 |
| 2025 | 84,860 | 26.4% | 347 | 7.99 | 9.30 | 697 |

Coverage of the lot-bid view nearly triples in 2023. The reason was not checked, so the estimate
uses 2023 to 2025 only. In those years the average was **82,216 lots a year, 297 billion ₴ won,
and a 7.72 billion ₴ gap (2.6% of the winning value)**.

The gap is **not** a loss: the cheaper bid is often lawfully rejected. The lot total matches C21
(347,259 lots, 2019-12-31 to 2026-04-16).

### How much of the gap is overpayment

DASU monitorings opened in 2020 to 2024 are the only ones carrying the unlawful-rejection code.
They give the following results (tender level).

| | flagged (cheapest bid lost) | not flagged |
|---|---:|---:|
| share DASU monitored | 5.8% | 2.1% |
| any violation found | 57.9% | 65.8% |
| unlawful rejection, of coded conclusions | **11.1%** (295 of 2,667) | **0.1%** |

- **Unlawful rejection is confirmed in tenders holding 21.9% of the audited gap.** In the 295
  confirmed tenders the overpayment totals 549 million ₴: median 105,210 ₴, mean 1.90 million ₴.
- **Three tenders hold 67% of the confirmed money (366 million ₴).** All three are regional
  road-maintenance contracts. Each was checked against the public Prozorro API (`inspected`): the
  two to four cheapest bids were rejected, and the contract was signed above them.

  | tender | buyer | cheapest bid, ₴ | contract, ₴ | gap, ₴ |
  |---|---|---:|---:|---:|
  | UA-2024-07-04-010377-a | Infrastructure Restoration and Development Service, Chernivtsi oblast | 485,089,992 | 644,112,810 | 159,022,818 |
  | UA-2023-05-05-012616-a | Infrastructure Restoration and Development Service, Zhytomyr oblast | 560,588,418 | 681,279,433 | 120,691,015 |
  | UA-2023-05-01-012120-a | same Zhytomyr service | 675,800,000 | 762,039,000 | 86,239,000 |

### The estimate

For each buyer kind, the yearly gap is multiplied by the share of audited gap that DASU confirmed
as unlawful rejection. That product is then multiplied by a selection discount of 1, ½ or ¼,
because DASU audits tenders it already suspects. The low end also drops the largest single case.

| | low (¼ of the audited rate, largest case removed) | high (audited rate) |
|---|---:|---:|
| all flagged lots, million ₴ a year | 253 | 1,239 |
| **flagged lots DASU never monitored (new to an auditor)** | **140** | **674** |
| corrected at DASU's current rate (26% of the money) | 37 | 176 |

Of the 7.72 billion ₴ gap, 4.71 billion ₴ a year sits in tenders DASU never monitored (61%).

## By agency

### State Audit Service (DASU): choosing what to monitor

DASU opened 10,587 monitorings in 2024 (`reproduced`; DASU reports "over 10.4 thousand",
`reported`) and 10,000 to 12,200 a year in 2020 to 2025.

**The flag does not raise DASU's overall hit rate.** DASU finds some violation in 57.9% of
flagged tenders, against 65.8% of the others. What the flag does is aim monitoring at the one
violation that has a price.

Per 1,000 monitorings moved from unflagged to flagged tenders, at the audited rate:

- 110 more unlawful-rejection findings;
- 12 to 208 million ₴ of overpayment identified. The low figure uses the median case, the high
  one the mean, and the mean without the largest case gives 148 million ₴;
- about 26% of it corrected, at DASU's recorded rate: 3 to 54 million ₴;
- up to four times less if unaudited flagged tenders carry a quarter of the audited rate.

**Timing.** 87% of 2024 monitorings were opened at the contract stage (9,242 of 10,587). TI
Ukraine reports a similar 81.8% started after the contract (`reported`; the page refused automated
access, so it was not opened).

Earlier monitoring did not change how often a finding was corrected. DASU recorded unlawful
rejection as "completely eliminated" in:

- 30 of 99 findings (30%) when the monitoring opened before the contract;
- 129 of 439 (29%) when it opened at the contract stage.

Most findings have no recorded outcome. That means unrecorded, not uncorrected.

### The bodies that oversee buyers

These include ministries, the Restoration Agency over its regional services, defense command
over its units, and regional administrations.

**Sell to the overseer, not the buyer.** A buyer that rejects the cheapest bid on purpose will not
check itself. The estimate by buyer kind (OCDS `procuringEntity.kind`), 2023 to 2025, in million ₴
a year:

| buyer kind | gap | DASU-audited flagged tenders | unlawful rejection found | share of gap confirmed | overpayment estimate | of which never monitored |
|---|---:|---:|---:|---:|---:|---:|
| general (incl. regional road services, schools, hospitals) | 2,773 | 1,801 | 202 | 32.3% (24.0% without the largest case) | 166 to 894 | 84 to 449 |
| special (state and municipal utilities) | 2,112 | 328 | 34 | 6.5% | 35 to 138 | 25 to 100 |
| defense | 1,805 | 116 | 6 | 1.3% | 6 to 24 | 4 to 16 |
| authority (local self-government) | 696 | 389 | 50 | 15.8% | 27 to 110 | 14 to 55 |
| other | 168 | 0 | 0 | pooled 21.9% | 9 to 37 | 9 to 37 |
| central government | 154 | 28 | 3 | pooled 21.9% (under 30 audited) | 8 to 34 | 4 to 16 |
| social | 8 | 5 | 0 | pooled 21.9% | 0 to 2 | 0 to 1 |

### Defense buyers

The "cheapest bid lost" check finds little confirmed money in published defense tenders. Defense
buyers show a 1.8 billion ₴ gap a year, but DASU confirmed unlawful rejection in only 6 of the 116
flagged tenders it audited, which gives 6 to 24 million ₴ a year. By product code (CPV 35, 7971,
7972) the gap is 368 million ₴ a year on 14.4 billion ₴ won.

Classified wartime defense procurement is not in the data. The New York Times reported about
$1.2 billion lost in 2024 defense procurement, based on audits that were not published
(`reported`). That spending is out of the tool's reach. For defense customers the value would
come from the unpriced checks, such as linked bidders and AMCU history.

### Antimonopoly Committee (AMCU)

What the tool gives AMCU is leads, not money. In linked-bidder pairs, both firms were later found
guilty by AMCU in 20.4% of cases, against 1.1% of unlinked pairs (C17).

- **Money: `unavailable`.** A fine is not a saving. AMCU imposed 1.02 billion ₴ in fines in 2024
  and 59.2 million ₴ was paid (Accounting Chamber via Mind, `reported`).
- The saving is the cartel overcharge on future tenders. That needs case-level overcharge
  estimates, which the data does not have.

### Others

None of the following has a money estimate from this data.

- **NABU, SAP, NACP and the police:** the X-ray saves time assembling a case; that time is not
  measured.
- **Accounting Chamber and donors** (for example, the EU Ukraine Facility's audit function): the
  same calculation, restricted to the tenders they fund, needs their tender list.
- **Civil-society monitors and journalists:** time only.

## What is not priced

- **Time saved.** Not measured. A timed trial would price it: two auditors, 25 tenders each, with
  and without the X-ray. Hours saved = tenders screened × (minutes by hand − minutes with the
  X-ray) / 60 × the cost of an auditor-hour.
- **The other seven checks.** No outcome in the data has a price for them.
- **Deterrence.** A buyer who knows rejections are watched may stop. This is not measurable from
  this data.

## What would narrow it

1. **A random audit sample.** About 300 flagged tenders that DASU never monitored, audited at
   random, would replace the ¼-to-1 discount with a measured rate. At a 10% rate, the 95%
   interval is about ±3.4 points.
2. **DASU's outcome data:** contracts terminated, amounts returned. It would replace the 26%
   correction rate, which rests on the minority of findings with a recorded outcome.
3. **Currency.** The lot-bid view has no currency column, so the few non-hryvnia lots are counted
   as ₴.

## What this changes

- **Pitch materials.** They make no savings claim today. If one is added, use: an estimated 0.14
  to 0.67 billion ₴ a year of overpayment that no auditor has looked at, from one check; three
  verified cases alone came to 366 million ₴. Do not compare it with DASU's reported 22.4 billion ₴
  of "violations prevented" in 2024 (`reported`): that covers every violation type and is a
  different measure.
- **Customers.** Oversight bodies (DASU, parent ministries and agencies, donors) are the buyers.
  Procuring entities are not.
- **Defense.** The priced check is weakest there. Present defense value as conditional on the
  published share and on the unpriced checks.

## Sources (`reported`)

- DASU 2024 results: [kmu.gov.ua](https://www.kmu.gov.ua/news/alla-basalaieva-v-2024-rotsi-derzhaudytsluzhba-za-rezultatamy-kontrolnykh-zakhodiv-povernula-62-mlrd-hrn),
  [ligazakon.net](https://biz.ligazakon.net/news/233818_derzhauditsluzhba-u-2024-rots-poperedila-porushennya-u-sfer-publchnikh-zakupvel-na-sumu-224-mlrd-grn)
- AMCU fines 2024 (Accounting Chamber): [mind.ua](https://mind.ua/news/20292338-amku-naklav-shtrafiv-na-ponad-milyard-griven-porushniki-splatili-menshe-60-mln-rahunkova-palata)
- Monitoring after the contract (TI Ukraine, via search summary): [ti-ukraine.org](https://ti-ukraine.org/en/news/public-procurement-without-the-hype-key-industry-changes-over-the-past-year/)
- Defense procurement losses (NYT, via Ukrainska Pravda): [pravda.com.ua](https://www.pravda.com.ua/eng/news/2026/09/07/8052251/)

## Correction, 24 November 2026

This write-up is kept as published. Its figures are corrected as follows: the denominator was audits with a violation, not all concluded audits, which overstated the money about twofold, and the 26% "recovery" is DASU's record of remediation (completely eliminated), mostly unrecorded, not money returned. Corrected figures: price gap in never-audited flagged tenders ₴4.71bn a year; confirmed share 10.8% (buyer-clustered 3.1-20.8%); scenario ₴97-510M a year; avoidable and recovered amounts unavailable (P11 part 2, S6). Full history: `docs/CORRECTIONS.md`.
