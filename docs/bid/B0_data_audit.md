# B0. Bid-intelligence data audit (before any model)

30 November 2026. Checks run directly against the warehouse (query ids below). The reuse audit comes from the
`audit:infrastructure` investigator of workflow `wf_27b444ed-21f`; its other four investigators stopped at a usage
limit, and their questions were answered here instead. Tags: `reproduced` (queried), `inspected` (code read).

## 1. What the bid table is (`inspected`, `analysis/pipeline/warehouse/build_lot_bids.py`)

- **Source.** `PROZORRO.BRONZE.BRONZE_RAW_TENDERS` (28,779,842 rows, 97.5 GB), latest version per tender, until 23
  April 2026. After that, the nightly refresh rebuilds every tender that reappears in the feed (`MC_FEED_TENDERS`)
  with the same SQL, deleting the old rows and inserting the new ones (`refresh_live.py`).
- **`EVENT_DATE`.** `tenderPeriod.endDate` (the bid deadline); if that is missing, the auction start; if that is
  missing, `dateCreated`.
- **`AMOUNT`.**
  - It is `bids[].lotValues[].value.amount`, the minimum per bidder and lot.
  - **Tenders without a `lots` array** keep the price at `bids[].value` and get a NULL amount. **That drops every
    price quotation**, the largest single-lot procedure, from anything that needs a price. This includes:
    - the v1 bid dataset;
    - the newcomer-penalty figures;
    - the "cheapest bid lost" checks.
- **Bid statuses.** Bids with status `invalid` or `unsuccessful` are kept. Only `deleted` and `draft` are dropped.
- **`WINNER` and `AWARD_AMOUNT`.** From the active award.
  - Disqualified bidders cannot be told apart from ordinary losers in this table.
  - The raw `awards[]` can: each award has `status` (`unsuccessful` = rejected), `bid_id`, `date`, `qualified`,
    `eligible`.

## 2. What the prices mean (`reproduced`)

**Raw JSON fields** (query `01c8c025-0304-4249-001b-805b020936fa` and its neighbors):

- Bids carry `value` **and** `initialValue`, and also `date` and `submissionDate`.
- So do lot values.
- Tenders carry `noticePublicationDate`, `tenderPeriod`, `value`, `awardCriteria`, `guarantee` and `lots`, but **no
  revision history**.

**Final vs initial price** on completed single-lot tenders in the feed (`01c8c026-0304-4314-001b-805b0209a046`):

| procedure | bids | final < initial | median final / initial | active award = final | active award = initial |
|---|---|---|---|---|---|
| priceQuotation | 349,230 | 0 | 1.0 | 98,013 of 98,013 | 98,009 |
| aboveThreshold | 78,959 | 40,754 (52%) | 0.994 | 29,369 of 29,369 | 13,728 |
| belowThreshold | 36,448 | 18,673 (51%) | 0.995 | 12,462 of 12,462 | 5,667 |

- **`value` is the final price after the electronic auction, and the award always equals it. `initialValue` is the
  first submission.**
- Price quotations have no auction, so their `value` is the submission.

**Coverage by tender year** (2% block sample of BRONZE, `01c8c027-0304-4249-001b-805b0209370e`):

| years | bids with `initialValue` | bids with `submissionDate` |
|---|---|---|
| 2015-2023 | 0% | 0% |
| 2024 | 0% | 46% |
| 2025 | 75% | 100% |
| 2026 | 100% | 100% |

**Consequence:**
- A model of the **initial submission price** for auction procedures can only be trained on 2025-2026.
- Models on 2022-2026 must use the **final price**: the walk-away price in an auction, or the submission in a price
  quotation.
- The v1 dataset uses final prices, and 87% of its bids are aboveThreshold auctions (`01c8c029-0304-42a9-...64a6`).

## 3. Budget, VAT, currency, evaluation (`reproduced`)

From completed, unsuccessful and cancelled single-lot competitive tenders in the feed (`01c8c029-0304-4249-...3716`,
`01c8c029-0304-4314-...a08e`):

- **VAT.** Of 647,445 bids, **0** have a VAT flag that differs from the tender's. Prozorro enforces the match, so
  bid / budget needs no VAT adjustment.
- **Currency.** 137 bids are not in UAH. They are excluded.
- **Budget revisions.** The JSON has no revision history, so an original budget cannot be told apart from a revised
  one. Prozorro marks bids `invalid` when the tender changes after they came in. Using only bids with status
  `active` or `unsuccessful` keeps bids that were valid against the final budget.
- **Award criteria.** `lowestCost` for practically all single-lot lots; `lifeCycleCost` appears on 10 lots. No rated
  criteria were seen.
- **Multi-lot tenders.** Excluded. The single-lot budget is `lots[0].value` (or `value` when there are no lots).

## 4. Outcome stages (`reproduced`, same queries)

| procedure | lots | lots with a disqualification | no award | more than one active award | mean bids |
|---|---|---|---|---|---|
| priceQuotation | 173,327 | 12.5% | 3.4% | 0.06% | 2.46 |
| aboveThreshold | 113,533 | 16.7% | 9.9% | 0.06% | 1.47 |
| belowThreshold | 29,039 | 15.7% | 7.1% | 0.04% | 1.85 |

From `awards[]`, a bid can be labeled:
- **won:** it has an active award;
- **rejected:** it has an unsuccessful award, i.e. disqualified;
- **not reached:** its lot was awarded to another bid first.

A lot can also be labeled **no award**.

## 5. Timestamps (`reproduced`, `01c8c029-0304-4314-001b-805b0209a092`)

Days from the bid deadline to the first active award:

| procedure | lots | median | p90 | p99 | > 30 days | > 60 days | > 90 days |
|---|---|---|---|---|---|---|---|
| priceQuotation | 172,348 | 0 | 3 | 11 | 0.04% | 0.004% | 0 |
| aboveThreshold | 108,087 | 4 | 11 | 34 | 1.2% | 0.2% | 0.03% |
| belowThreshold | 28,618 | 2 | 7 | 21 | 0.3% | 0.05% | 0.02% |

Every award in the raw data has its own decision `date`. **Dataset v2 dates each historical outcome by its actual
award decision.** A bid list becomes public with the lot's first award decision; lots with no award fall back to the
deadline + 30 days. The fixed lags of 30, 60 and 90 days remain only as a sensitivity check.

## 6. Decisions for dataset v2 and the models

1. **Rebuild from raw JSON:**
   - prices: bid-level `value` / `initialValue` as well as lot values, which restores price quotations;
   - outcomes: won, rejected, not reached; no award per lot;
   - dates: actual award dates for availability; deadline, notice publication, submission date.
2. **Two prediction stages, never mixed:**
   - **Final price**, 2022-2026, all procedures: what you need to end at.
   - **Initial submission**, 2025-2026: what to enter before an auction.
   - For price quotations the two are the same, and that procedure is the cleanest case for a submission-price
     recommendation.
3. **Reuse plan** (from the infrastructure audit):
   - one shared engine in `analysis/lib/bidintel/`, called by both the dashboard and the API;
   - id-bearing files in parquet with string ids;
   - experiments that are never overwritten, with checksums;
   - a frozen protocol (`B1`) before any result;
   - the newcomer definition kept in one place.
4. **The bid table defect in section 1** also affects existing results that rely on priced lots (cheapest bid lost,
   newcomer penalty). They cover lots with a `lots` array only. This is noted in P11. A table fix is a separate task.
