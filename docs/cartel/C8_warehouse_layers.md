# C8. The SILVER layer, and what GOLD already contains

`reproduced` · `analysis/reports/warehouse_inventory.py`, `silver_gap_check.py`,
`inspect_violation_training_set.py`

Three questions, and the answers reorder some of the work already done.

---

## 1. Is SILVER broken, or empty?

**Empty, and deliberately so.** The schema exists, created 2026-04-23. Both
`INFORMATION_SCHEMA` and `SHOW OBJECTS` return zero, and those use different metadata
paths, so this is not a visibility problem. Our role holds `USAGE` on the schema, meaning
we can see into it and there is nothing there.

**It was never skipped.** `GOLD.GOLD_FEATURE_ENRICHED_TENDERS` holds **28,753,062 rows
against BRONZE's 28,779,842**, essentially one row per tender, across **103 columns of
which every single one is scalar and none is VARIANT, OBJECT or ARRAY**. A table that is
1:1 with raw and fully flattened *is* a silver layer, whatever it is called. Matt merged
the conform step and the feature step into one layer and named the result GOLD.

So SILVER is unused naming, not missing capability. **Building one would duplicate
GOLD.** The only semi-structured columns left in the warehouse are the two raw BRONZE
payloads, the raw DOZORRO payloads, and two PLATINUM checkpoint metadata fields, which
is exactly where raw JSON should be.

---

## 2. Could we fix it anyway?

**No, and not for policy reasons.** Checked directly:

| schema | privileges held by `PROZORRO_READ_DEV_ROLE` |
|---|---|
| SILVER | **none** |
| DEV | **none** |
| OPS | **none** |
| PUBLIC | **none** |

`CREATE TABLE` and `CREATE VIEW` on SILVER belong to `PROZORRO_RW_ROLE`, which we do not
have. There is no namespace in this database we can write to at all, so an instruction to
override the read-only convention cannot be carried out: the limit is a grant, not a
rule. Getting write access means asking whoever holds `ACCOUNTADMIN`, and since SILVER is
a canonical layer in Matt's architecture, what belongs in it is his call regardless.

**The good news is that nothing needs building.** The VARCHAR trap that would have
justified a SILVER view is already solved in GOLD, because GOLD carries no VARIANT
columns at all.

---

## 3. What GOLD already contains, which changes what was worth computing

This is the part that matters, and it is partly a correction to my own work. GOLD's 103
columns include, already computed across all 28.7 million tenders:

| GOLD column | what I computed from raw BRONZE instead |
|---|---|
| `FLAG_BIDDER_SANCTIONED_BY_AMCU` | the AMCU join, by hand |
| `WINNING_SUPPLIER_EDRPOU` | `dasu_amcu_bridge.py`, a 3,032,849-row query |
| `SIGNAL_CO_BIDDER_PAIR_COUNT` | part of `firm_entry_and_rings.py`, 1,859s |
| `SIGNAL_CO_BIDDER_MAX_PAIR_FREQUENCY`, `STAT_TOP_COBIDDER_PAIR_HHI` | pair recurrence |
| `SIGNAL_BID_SPREAD_RATIO` | the price-gap signature in `cover_bidding.py` |
| `SIGNAL_ROTATION_WINNER_PATTERN` | rotation, which I had listed as a type still to derive |
| `SIGNAL_PAIR_PRIOR_AWARD_COUNT`, `..._VALUE_UAH` | pair history |
| `FLAG_PRE_ARRANGED_WINNER_INDICATOR`, `FLAG_ISOLATED_WINNER` | award-stage flags |
| `SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP` | not computed at all, and a strong signal |
| `COMPOSITE_COLLUSION_SIGNALS` | a composite collusion score already exists |

**The honest consequence.** `dasu_amcu_bridge.py` scanned 97.5 GB of raw BRONZE over
about half an hour to produce a tender-to-winner-to-AMCU mapping that GOLD already held
in a 4.1 GB table. I should have inventoried the warehouse before writing it. The result
stands and the negative finding in C7 section 11 is unaffected, but it was expensive and
avoidable.

**What genuinely did need BRONZE.** GOLD is tender-level. The pair-level work needed one
row per bidder per lot, which only exists in the raw payload, so
`firm_entry_and_rings.py` and `cover_bidding.py` were not redundant. The ownership
results, the 24x and the 8.4x, are unaffected.

**What to do with this.** Three things worth checking before any further warehouse work:

1. **Validate GOLD's collusion signals against ours.** `SIGNAL_CO_BIDDER_PAIR_COUNT` and
   `SIGNAL_BID_SPREAD_RATIO` should reproduce what `cover_bidding.py` measured. If they
   agree, use GOLD and stop scanning BRONZE. If they disagree, one of us has a bug and
   that is worth knowing.
2. **`SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP` is a signal we do not have.** Shared
   document metadata between two bidders, the same author or printer or timestamp in two
   supposedly independent bids, is among the strongest evidence of joint preparation in
   the cartel-screening literature. It belongs in the pair-level work immediately.
3. **`COMPOSITE_COLLUSION_SIGNALS` needs provenance.** A composite score already exists,
   and nobody on our side knows what goes into it or how it was validated. That has to be
   established before it is used or cited.

---

## 4. `DOZORRO.VIOLATION_TRAINING_SET`: complementary, not duplicative

75,210 rows keyed on `TENDER_HASH_ID`, 2016-05 to 2026-04, **71.2% positive**
(53,559 with `HAS_VIOLATION`), 13,549 distinct procurers.

**It answers a different question from our DASU pipeline.** It predicts *whether a
monitoring will find a violation* from tender metadata. Ours classifies *which of the 21
official codes* the written conclusion carries. One is selection, the other is labelling,
and they compose rather than compete.

Three observations:

- **V1 carries a four-way violation split that V2 drops.** V1 has `VIOL_BIDDING_DOCS`
  (15,884), `VIOL_PUBLIC_DISCLOSURE` (7,473), `VIOL_CANCELLED` (5,354) and `VIOL_OTHER`
  (25,306). V2 keeps only binary `HAS_VIOLATION` and adds `PROCURER_EDRPOU`. Same rows,
  same key, identical label total, so V2 is a deliberate simplification. Worth asking
  why, because that four-way split is a coarse version of our 21-code work and
  `VIOL_OTHER` is the largest bucket in it.
- **One feature is broken.** `SIGNAL_ENQUIRY_PERIOD_BELOW_LEGAL_MIN` is NULL on 73,986 of
  75,210 rows and `True` on exactly one. It carries no information.
- **The 71.2% positive rate is a selection artefact.** These are monitored tenders and
  DASU monitors where it suspects something. It does not contradict the 3.8% AMCU figure
  in C7 section 3; the denominators are unrelated.


---

## Correction, 2026-10-22: this section was wrong

Section 3 above concluded that much of the AMCU and co-bidding work had been redundant
because GOLD already held the equivalent columns. **That conclusion was reached by
reading column NAMES and never checking whether they contain data.**

They do not. `analysis/reports/gold_signal_audit.py` counts non-nulls over all
28,753,062 rows in 1.4 seconds. **Twelve of GOLD's 83 signal columns are NULL in every
row**, including the two this section leaned on hardest:

- `FLAG_BIDDER_SANCTIONED_BY_AMCU` is **100% empty**. There is no AMCU data anywhere in
  the warehouse. The locally rebuilt register is not a duplicate; it is the only copy.
- `SIGNAL_SUPPLIER_DOCUMENT_METADATA_OVERLAP` is **100% empty**, so the feature this
  document and C12 both recommended does not exist.
- `SIGNAL_SHORTEST_INITIAL_BID_GAP` is **100% empty** too.

Several more are thin rather than absent: `COMPOSITE_COLLUSION_SIGNALS` 6.8%,
`SIGNAL_CO_BIDDER_MAX_PAIR_FREQUENCY` 6.8%, `SIGNAL_BID_SPREAD_RATIO` 8.6%.

So `dasu_amcu_bridge.py` was **not** redundant work, and the apology in section 3 for
having scanned 97.5 GB was misplaced. Full detail and the other nine empty columns in
**C13**.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
