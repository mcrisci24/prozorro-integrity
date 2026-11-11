# C13. Twelve GOLD signal columns are empty, and two of my recommendations were wrong

`reproduced`, `analysis/reports/gold_signal_audit.py`, 2026-10-22.
Query `01c7e79b-0103-9b86-001b-805b01be406a`, 1.4s.

## What happened

C8 inventoried `GOLD.GOLD_FEATURE_ENRICHED_TENDERS` **by reading its column names**. On
that basis it concluded that several pieces of this project had been redundant, because
GOLD already held an AMCU sanction flag and a set of collusion signals. C12 then
recommended `SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP` as *"the single most promising
unused feature in the warehouse"*, and C9 and DATA.md both told Matt and Peter that
`FLAG_BIDDER_SANCTIONED_BY_AMCU` was something Matt already had.

**A column name is not data.** Counting non-nulls takes 1.4 seconds and I did not do it.

## The audit

83 signal columns, 28,753,062 rows. **Twelve are NULL in every row:**

| empty column | why it mattered |
|---|---|
| **`FLAG_BIDDER_SANCTIONED_BY_AMCU`** | C8, C9 and DATA.md all said Matt had this |
| **`SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP`** | C12 called it the best unused feature |
| **`SIGNAL_SHORTEST_INITIAL_BID_GAP`** | the bid-timing signal, also had to be rebuilt |
| `FLAG_LATE_MODIFICATION` | |
| `FLAG_LIKELY_SPLIT_CONTRACT` | contract splitting, never computed |
| `FLAG_NEAR_THRESHOLD_CLUSTER` | |
| `SIGNAL_AMENDMENT_VALUE_PCT` | |
| `SIGNAL_AUCTION_ROUNDS_COUNT` | |
| `SIGNAL_NEAR_THRESHOLD_RATIO` | |
| `SIGNAL_NO_UPDATE_PAIRS_COUNT` | |
| `SIGNAL_PROCURER_CPV_NEAR_THRESHOLD_COUNT_30D` | |
| `SIGNAL_TENDER_MODIFICATIONS_COUNT` | |

Thinly populated, which is a softer version of the same trap:

| coverage | column |
|---|---|
| 8.6% | `SIGNAL_BID_SPREAD_RATIO` |
| 6.8% | `COMPOSITE_COLLUSION_SIGNALS`, `SIGNAL_CO_BIDDER_MAX_PAIR_FREQUENCY`, `STAT_TOP_COBIDDER_PAIR_HHI` |
| 5.2% | `FLAG_ISOLATED_WINNER` |
| 2.6% | `SIGNAL_BID_AMOUNT_LAST_DIGIT_PATTERN` |

36 columns are fully populated and 35 are partially populated. Full table in
`docs/reference/gold_signal_population.csv`.

## Three corrections

**1. C8 was wrong that the AMCU work was redundant.** It said `dasu_amcu_bridge.py`
spent 97.5 GB rebuilding something GOLD already held. GOLD holds an empty column where
that flag should be. **There is no AMCU data anywhere in the warehouse.** The locally
rebuilt AMCU register is not a duplicate of Matt's data; it is the only copy that
exists, which makes it more important rather than less.

**2. C9 and DATA.md overstated what Matt has.** Both said the only ownership-adjacent
object in Snowflake was this precomputed flag. Corrected: the warehouse contains
**nothing** linking firms to AMCU decisions or to ownership. The three-way join needs
all three sources, with no partial substitute available.

**3. C12's recommended next feature does not exist.** Document metadata overlap was the
best idea on the list precisely because it is not a size proxy and survives a firm
cleaning up the ownership register. It was never computed, and the raw document
metadata needed to compute it is not in BRONZE either, so it is not a quick rebuild.

## What this changes about the plan

The bid-timing idea survives, because the inputs are there even though GOLD's version
of the signal is not: `bids[].date` is present on 96.9% of bids in BRONZE and
`tenderPeriod.endDate` on 100%. It is rebuilt in `analysis/amcu/bid_timing.py`.

Document metadata overlap is **dropped from the roadmap** until someone establishes
that the underlying document metadata is obtainable at all.

## The lesson, stated so it is not repeated

Before building on a warehouse column, or before concluding that someone else's
pipeline made your work redundant, **count the non-nulls**. It costs 1.4 seconds. This
mistake produced one wrong claim of redundancy and one wrong recommendation that
appeared in three separate documents.

```
py -3.12 analysis/run.py gold_signal_audit
py -3.12 analysis/run.py gold_signal_audit --all-columns
```

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
