# C21. From models to tools: the surprise-award test, the Tender X-ray and batch DASU coding

`reproduced`, 2026-11-12. Script: `analysis/studies/6_models/surprise_awards.py`. Outputs:
`PROZORRO.DEV.MC_SURPRISE_AWARDS_V20261112` (query `01c8591c-0203-f7d4-001b-805b01e59d76`),
`data/gold/surprise_awards.txt`, `surprise_validation.csv`, `surprise_operating_points.csv`.
On the dashboard: tab **10 Tender X-ray** (new) and the batch coder in tab **4 DASU codes**.

## The question

Which of the project's models are good enough to become tools an oversight body does not
already have? The best two candidates were the DASU code model (C6, ROC AUC 0.987) and the
winner model (C16 C, AUC 0.841, well calibrated).

## A. The winner model as a "surprise award" detector: a negative result

**Idea.** Score every bidder on every lot with the winner model. A lot won by a bidder the model
gave a low chance, usually because a cheaper bid lost, should carry DASU's two award findings
more often:

- `rejectionOfBidsNotByLaw`: a bid rejected without legal grounds;
- `corruptionAwarded`: a bid that should have been rejected was not.

**Scoring.**

- Fitted on all bid cells (four categorical inputs).
- Applied in Snowflake to 347,259 fully priced competitive lots on 295,151 tenders (2019-12-31 to
  2026-04-16). Each lot's chances sum to 1.
- 18.3% of lots were won by a bidder given under 20%; on 24.9% the cheapest bid lost.

**Validation.** 8,328 of these tenders have DASU conclusions with violation codes.

| winner's chance | tenders | either finding | unlawful rejection | should have rejected |
|---|---|---|---|---|
| under 10% | 637 | 28.7% | 9.3% | 20.7% |
| 10-20% | 2,608 | 25.5% | 7.0% | 20.1% |
| 20-35% | 896 | 24.0% | 5.9% | 19.2% |
| 35-50% | 36 | 44.4% | 0.0% | 44.4% |
| 50%+ | 4,151 | 31.0% | 0.1% | 31.0% |

| label | base rate | model ROC AUC | rule "cheapest bid lost" ROC AUC | model, within cheapest-lost lots |
|---|---|---|---|---|
| either finding (as first specified) | 28.4% | **0.467** | 0.466 | 0.515 |
| unlawful rejection | 3.6% | 0.769 | 0.756 | 0.525 |
| should have been rejected | 25.6% | 0.426 | 0.426 | 0.510 |

Operating points against unlawful rejection:

| flag | flagged | precision | recall (TPR) | F1 | FPR | lift |
|---|---|---|---|---|---|---|
| winner's chance under 10% | 637 | 9.3% | 19.8% | 0.126 | 7.2% | 2.6x |
| winner's chance under 20% | 3,245 | 7.5% | 81.2% | 0.137 | 37.4% | 2.1x |
| cheapest bid lost | 4,133 | 7.1% | **99.0%** | 0.133 | 47.8% | 2.0x |

**What it shows.**

1. **As first specified, the detector fails** (AUC 0.467 on either finding).
2. **The two findings are mirror images.**
   - When the cheapest bid loses, DASU finds unlawful rejection.
   - When the cheapest bid wins, DASU more often finds the winning bid should have been
     rejected: 31.0% vs 20.7%.
   - Price position cannot say which wrong was done, only which kind to check for.
3. **The model adds nothing beyond the plain rule.** "The cheapest bid lost" carries the whole
   signal: 99% of unlawful-rejection findings had it, 2.0x the base rate.
   - Within cheapest-lost tenders, nothing tested ranks findings further:
     - the model's score: AUC 0.525;
     - the price premium: 0.511;
     - the amount at stake: 0.468.
   - Scratch check: query `01c8591f-0203-fc9f-001b-805b01e7340a`.
4. **Selection.** DASU audits tenders it already suspects, often after a complaint about a
   rejection. The 2.0x is among audited tenders, not all tenders.

**Decision.** The winner model is not deployed as a detector. The rule is deployed as a queue,
ranked by amount at stake and labelled as ranking money, not likelihood.

## B. The tools built

### Tender X-ray (dashboard tab 10)

Every check in the console run together on one tender id. Each check's tile carries its own
validation number:

| check | source | evidence on the tile |
|---|---|---|
| cheapest bid lost | lot bids, fully priced lots | DASU unlawful rejection 11.1% with the sign vs 0.1% without; 99% had the sign (C22; was 7.1% vs 3.6%, see below the table) |
| linked bidders | shared owner (person on ≤25 companies), shared phone or email (contacts on >5 bidders excluded as agents), register pairs, C17 links | shared phone: both sanctioned 20.4% vs 1.1% (C17) |
| AMCU history | AMCU decisions by code | wins fall 94% after a decision; 29% keep bidding (C19 A) |
| successor firm | C19 E successor list | sanctioned firms reopen 19.3% vs 8.2% (2.4x) |
| buyer's favoured supplier | Poisson flags (C16 B) | DASU should-have-rejected 54.6% vs 37.6% |
| officer's favoured supplier | officer flags (C18 A), matched by the tender's officer | DASU 54.5% vs 41.7% |
| review priority | C19 D ties | 2+ ties: later sanctioned 13.2% vs 3.4% (3.9x) |
| DASU monitoring | DASU monitorings by tender | "found by DASU, not a conviction"; "unaudited is not clean" |

**Correction, 19 November 2026 (C22).** The first tile read "7.1% vs 3.6%".

- **The old denominator.** It counted every coded DASU conclusion, including those from 2025 and
  2026. DASU no longer recorded the unlawful-rejection code then, so those conclusions could not
  carry the finding, and the rates were diluted.
- **The new figure.** Counting only monitorings opened in 2020 to 2024, unlawful rejection is
  found in 11.1% of audited tenders where the cheapest bid lost (295 of 2,667), against 0.1%
  where it won (3 of 3,088).
- **Unchanged.** The 99% recall stands (295 of 298). Part A's tables keep their original
  denominators.

Above it, a **queue** lists lots where the cheapest bid lost:

- filters: last 30 to 180 days, industry;
- an adjustable "any dot bigger than this" line on the price difference.

Last 60 days at build time: 2,864 of 12,825 fully priced lots; 1,009 million ₴ difference to
the cheapest bid. This is not a loss: the cheaper bid is often lawfully rejected. Every tile
summary says "a list of reasons to look closer, not a probability of corruption".

Tested in the browser:

- a queue tender: 1 of 8 checks raised;
- `7f4d1620e6b24fe580266f0537d003f3` (2023, Poltava): 3 of 8 raised (a register pair, two
  bidders with AMCU decisions, a DASU finding), and the link graph drew.

### Batch DASU coding (dashboard tab 4)

- **Input.** With no upload, the coder runs on every DASU conclusion without a violation code:
  10,736 conclusions since DASU stopped coding at the end of 2024. Or upload a CSV with a text
  column.
- **Output.** For each conclusion: the top code, its score, every code at 0.5, and a CSV
  download.
- **Result.** 9,726 of 10,736 (90.6%) got at least one code at 0.5.
- **The headline differs.** It is 87% in C6 for the full model. The dashboard version uses word
  n-grams only and is a little less precise: precision 77.7%, recall 86.5% (C20).

## Why the other models are not tools

- **Random forest, boosting, neural networks.** None beat logistic regression on the one task
  where they were tried (C12). They are harder to explain to an auditor, and they would be new
  infrastructure (rule 7).
- **The AMCU forecast** (AUC 0.752) mostly ranks firms by size. Five size features alone reach
  0.758, so as a tool it would mostly point at big firms. Its useful part, the tie signal, is
  already in the review flag.
- **The winner model** is explanatory (part A).

## Correction, 24 November 2026

This write-up is kept as published. Its figures are corrected as follows: the queue's headline "99% of DASU unlawful-rejection findings had this sign (2.0x)" is recall, which is partly mechanical. The product now leads with precision: 6.4% of concluded audits with the sign found an unlawful rejection (295 of 4,604), against 0.07% without (3 of 4,518), 2020-24 audits. Full history: `docs/CORRECTIONS.md`.
