# C19. Sanctions, war-critical industries, look-into-it rules, and a company score

`reproduced`, 2026-11-11, from Mark's meeting notes of 10 November. Research tables only (the
dated `MC_V_LOT_BIDS_UNMASKED` built from the April snapshot, never the live tables). Masked
tenders are excluded. Scripts are in `analysis/analyses/amcu/`, outputs in `data/gold/`.

## A. Does an AMCU sanction change a firm's chance of winning?

`sanction_effect.py` (queries `01c857a5-0203-f7d4`, `01c857a5-0203-fcb4`). Competitive bids where
every bidder gave a price, by the bidder's AMCU status on the day of the bid:

| status | bids | win rate | when cheapest | when not cheapest |
|---|---|---|---|---|
| never sanctioned | 915,148 | 35.3% | 74.7% | 13.6% |
| before its decision | 65,237 | 34.3% | 71.6% | 13.6% |
| **within 3 years after** | 753 | 20.6% | **47.3%** | 9.1% |
| over 3 years after | 4,068 | 38.1% | 62.9% | 18.2% |

- **A sanction costs a firm wins.** Holding price position, crowding, firm size and period
  fixed, the odds of winning are 0.76 times those of a never-sanctioned firm inside the
  3-year window (0.85 against the same firms before their decision). The cheapest bid from a
  firm inside its window wins only 47% of the time, against 75%. Buyers do reject some of
  these firms, which fits Article 17 being partly applied.
- **Most sanctioned firms leave Prozorro.** Of 797 firms first sanctioned from 2021 to April
  2025 that bid in the year before, 29% still bid the year after and 17% still won. Their wins
  fell from 14,539 to 818 (-94%).
- **Sanction status adds nothing to predicting winners** (wartime AUC 0.832 with and without
  it). Price and competition decide most awards.
- **Caveat.** "Leaving" may partly be firms re-registering under new codes. That is not tested
  here. The successor-firm checks in C5 are the starting point.

## B. War-critical industries

`critical_industries.py` (query `01c857a6-0203-fd53`). Industries by CPV code. Linked-bidder
lots are those where a shared-owner or shared-contact pair both bid; exclusion-window wins
are wins by a sanctioned firm within 3 years of its own decision. Both are per 1,000 visible lots.

| wartime | lots | single-bidder | linked /1k | vs all | excl. wins /1k | vs all |
|---|---|---|---|---|---|---|
| clothing, kit and supplies | 64,327 | 39.1% | **16.9** | **3.4x** | 1.0 | 1.6x |
| food and agriculture | 279,967 | 45.1% | 11.2 | 2.2x | 0.7 | 1.1x |
| medical | 264,946 | 52.3% | 6.0 | 1.2x | 1.3 | 2.0x |
| defence and security | 21,229 | 57.4% | 1.4 | 0.3x | **1.7** | **2.6x** |
| all industries | | 51.0% | 5.0 | | 0.6 | |

- **Linked bidders concentrate in army-supply goods during the war**: clothing and kit at
  3.4x the rate of all industries, food at 2.2x. Pre-war the leaders were vehicles and IT
  (1.4-1.5x).
- **Sanctioned firms keep winning in defence and security**: 2.6x the all-industry rate of
  wins inside their exclusion window.
- **Single-bidder awards rose from 36.7% of awarded lots before the war to 51.0% in wartime.**
- **Rule 3: these are results for what is visible.** Pre-war, 4.7% of lots were later masked
  (9.4% in defence). In wartime almost nothing is masked (0.0%), because sensitive defence
  purchases are not published at all. The size of that gap cannot be measured from Prozorro:
  `unavailable`.

## C. Where to draw the line: calibrated look-into-it rules

`triage_thresholds.py` (query `01c857a7-0203-fd53`). All 150,994 pairs that met on 3+ lots;
base rate of both firms sanctioned by AMCU: 1.21%.

| rule | pairs | both sanctioned | lift |
|---|---|---|---|
| met on 20+ lots | 12,170 | 2.1% | 1.7x |
| alone together on 40%+ of shared lots | 26,883 | 1.8% | 1.5x |
| lopsided wins (asymmetry 0.8+) | 73,653 | 1.2% | 1.0x |
| **a shared owner, phone or email** | 492 | 10.4% | **8.6x** |
| **met on 10+ lots and a shared owner, phone or email** | 105 | 12.4% | **10.3x** |

- **The shape of the dots alone is weak.** Meeting often, being alone together and lopsided
  wins each move the rate by at most 1.7x. The tie is what matters.
- **Recommended tiers:**
  - INVESTIGATE FIRST: met on 10+ lots with a shared owner, phone or email (10.3x).
  - INVESTIGATE: any shared owner, phone or email on 3+ lots (8.6x).
  - WATCH: met on 10+ lots and alone together on 40%+ of them (5,706 pairs, 2.5x).
- So "any dot bigger than this, look into it" is the wrong rule. The right one is "any dot
  with a tie, and first the big ones".

## D. How unusual is a company? A review-priority score

`review_score.py` (queries `01c857a8-0203-fb21`, `01c857a8-0203-fcb4`). Not a probability of
corruption (rule 1). Tested forward: signals from bids before 2023; outcome a first AMCU
decision from 2023 on. The test population is 46,562 firms with 5+ bids and no decision
before 2023, of which 1,627 (3.49%) were later sanctioned.

- **First version failed, and is reported.** It combined the strength-over-par percentile, the
  single-win share percentile and three ties: AUC 0.558, below size alone (0.634), and 0.493
  within size deciles. Strength predicted nothing (3.46% vs 3.50%). Firms that mostly win
  alone were sanctioned *less* (1.20% vs 3.75%), probably because AMCU cases start from
  contested tenders and complaints.
- **The ties work, each on its own:**
  - owner tie 13.25% vs 3.42%;
  - contact tie 9.85% vs 3.33%;
  - quiet pair 6.63% vs 2.98%.
- **Second version: ties only.** 1+ ties: 7.12% later sanctioned vs 2.77% (2.6x). 2+ ties:
  13.21% vs 3.42% (3.9x). Within size deciles: 6.54% vs 3.04%, so it is not just finding big
  firms. As a full ranking of every firm it still trails size (AUC 0.590 vs 0.634), because
  most firms have no tie. **It is a flag, not a fine-grained ranking.**
- **Selection caveat.** Version 2 was chosen after version 1 failed on the same test, so its
  numbers are optimistic. A clean check needs a later outcome window, for example decisions
  from 2027.
- **Published score.** All years, adding favoured supplier as a fourth tie, which is not part
  of the forward test. 66,026 firms with 5+ bids: 8,606 with 1+ ties, 623 with 2+, 24 with 3+.
  Saved in `data/gold/review_score.csv`.

## What changes

1. Recommendation 2 is supported. Sanctions cut winning and most firms leave, but
   sanctioned firms still win in their window, and most often in defence (2.6x).
2. Recommendations 1 and 3 should lead with ties, not shape. The dashboard's quiet-markets
   guide should state the tiers above. The dashboard is unchanged for now, by Mark's choice.
3. A war-specific focus: army-supply goods (clothing, kit, food) for linked bidders; defence
   for exclusion-window wins.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
