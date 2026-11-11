# Where every dataset lives, and how to get it

Written 2026-10-22 for Matt and Peter. Status of each claim: `reproduced` from the files
on Mark's machine and from `docs/reference/warehouse_inventory.csv`.

## The short version

There are **three** sources, and no single person currently holds all three.

| source | where it lives | size | who has it |
|---|---|---|---|
| Prozorro tenders | Snowflake, `PROZORRO.BRONZE` / `GOLD` | 110 GB | Matt, Mark |
| EDR company register | local files only, from data.gov.ua | 1.5 GB | Mark |
| AMCU bid-rigging register | local files only, rebuilt from data.gov.ua | 432 MB | Mark |

**The headline result is a join across all three**, which is why neither Mark nor Matt
can reproduce it alone:

```
Snowflake BRONZE_RAW_TENDERS          who bid against whom
    |  firm_entry_and_rings.py [SF]
    v
cobid_rings.csv  (150,994 recurring pairs)
    |
    |  + edr_owners.csv        (EDR, local)      who owns what
    |  + amcu_decisions_court.csv (AMCU, local)  who was adjudicated
    |  cobid_pairs_review.py
    v
cobid_pairs_cap10_DETAIL.csv  (the 188 pairs, the 24x and the 8.4x)
```

## 1. Prozorro tenders: in Snowflake, Matt already has it

`PROZORRO.BRONZE.BRONZE_RAW_TENDERS`, 28,779,842 rows, 105.6 GB, plus
`GOLD.GOLD_FEATURE_ENRICHED_TENDERS`, 28,753,062 rows across 103 columns. 92 tables over
6 schemas in total: BRONZE, GOLD, PLATINUM, DETECTION, BUNCHING, DOZORRO.

Access is a `connections.toml` profile named `prozorro` with key-pair auth, role
`PROZORRO_READ_DEV_ROLE`. **Read-only.** Nothing in this work writes to the warehouse.

Peter needs his own credentials for this. Ask Matt.

**There is no company register in the warehouse, and no AMCU data either.** No table
in any schema has a name containing owner, officer, founder, director, contact, person,
beneficial or EDR. The one ownership-adjacent column, `FLAG_BIDDER_SANCTIONED_BY_AMCU`,
is **NULL in all 28,753,062 rows** (C13). Twelve GOLD signal columns are empty in the
same way. Nothing in Snowflake substitutes for the EDR or the AMCU register. This is the reason
Matt's own linked-officer test and Mark's could not have been the same test.

## 2. EDR company register: public, free, not in any database

Ukraine's Unified State Register of legal entities and sole traders. Bulk download,
updated regularly, CC-BY 4.0.

| file | size | what it is |
|---|---|---|
| `UO.zip` | 319 MB | legal entities, as downloaded |
| `FOP.zip` | 453 MB | sole traders, as downloaded |
| `edr_entities.csv` | 314 MB | parsed by `analysis/edr/parse_edr.py` |
| `edr_owners.csv` | 452 MB | parsed by `analysis/edr/parse_owners.py`, 6,262,548 rows |

Downloaded 2026-09-28 from data.gov.ua. The resource URL was not recorded at the time;
it was resolved on 2026-10-22 and is now in `analysis/edr/fetch_edr.py`:

| | |
|---|---|
| dataset | Єдиний державний реєстр юридичних осіб, фізичних осіб-підприємців та громадських формувань |
| id | `03cc1239-3988-4451-aa0d-aadb77448714` |
| licence | Creative Commons Attribution |

```
py -3.12 analysis/run.py fetch_edr        # downloads UO.zip and FOP.zip
py -3.12 analysis/edr/parse_edr.py        # -> edr_entities.csv
py -3.12 analysis/edr/parse_owners.py     # -> edr_owners.csv
```

The fetcher writes `data/edr/SOURCE.json` with the resource ids, byte counts and the
upstream modification date, so the next person does not inherit the same gap. The
register is republished regularly, so a fresh download will not be byte-identical to
Mark's 2026-09-28 copy and counts will drift slightly. Re-run end to end rather than
comparing figures across vintages.

This register holds `edrpou`, `role` and `party_norm` and **nothing else**. No RNOKPP, no
date of birth, no address on the ownership row, which is why identity has to be inferred
from the name string. See C9b.

**Matt and Peter do not need Mark to ship 766 MB.** The zips are public. The two parse
scripts turn them into the CSVs in a few minutes.

## 3. AMCU bid-rigging register: public, but had to be reconstructed

The Anti-Monopoly Committee publishes a weekly spreadsheet of decisions on distortion of
tender results. **There is no single historical file.** The register was rebuilt by
fetching roughly 300 weekly snapshots from data.gov.ua and merging them; every URL, byte
count and SHA-256 is recorded in `data/amcu/manifest.json`.

| file | size | what it is |
|---|---|---|
| `data/amcu/snapshots/` | ~400 MB | the raw weekly spreadsheets |
| `amcu_decisions.csv` | 1.5 MB | the merged register |
| `amcu_decisions_court.csv` | 1.6 MB | plus court-outcome annotation |

Rebuild with `analysis/amcu/fetch_amcu.py`, which needs `amcu_resources.json` (the
data.gov.ua resource listing) in the scratch directory first.

**The reasoned decision texts are not obtainable.** 324 were located and their PDF links
resolved, but amcu.gov.ua sits behind Akamai Bot Manager and returns 403 to scripted
requests. A formal data request under Law 2939-VI is drafted at
`deliverables/AMCU_data_request_draft.md` and has **not been sent**.

## 4. DASU monitorings: in Snowflake

`PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS`, about 76,000 rows, extracted by
`analysis/dasu/01_extract.py` into `data/dasu/` (803 MB locally). Matt has the source.

Worth repeating because it is the thing most easily misread: **a DASU finding is an
auditor saying a buyer broke a procurement rule. It is not a corruption conviction, and
it is not the same instrument as an AMCU decision.** See C7.

## 5. What is going to GitHub, and what is not

GitHub has a 100 MB hard limit per file, and the repo is already 1.44 GB. The bulk
registers cannot go, and do not need to.

**Pushed** (about 46 MB): all 78 analysis scripts, the write-ups, the visuals, and the
derived tables that are small enough to carry the results:

| file | size |
|---|---|
| `cover_bidding_pairs.csv` | 8.6 MB |
| `firm_econ_single_lot.csv` | 8.1 MB |
| `cobid_rings.csv` | 4.8 MB |
| `foreign_owned_firms.csv` | 1.8 MB |
| `amcu_decisions_court.csv` | 1.6 MB |
| `amcu_decisions.csv` | 1.5 MB |
| `cobid_pairs_cap10_DETAIL.csv` | 0.1 MB |
| `name_collision_audit.csv`, `shared_officer_counts.csv`, `base_rates.csv` | small |

**Not pushed**, and how to get each:

| not pushed | size | how to obtain |
|---|---|---|
| `edr_owners.csv`, `edr_entities.csv` | 766 MB | download the zips from data.gov.ua, run the two parse scripts |
| `UO.zip`, `FOP.zip` | 772 MB | public download |
| `tender_bidders.csv` | 268 MB | re-run `firm_entry_and_rings.py` against Snowflake |
| `data/amcu/snapshots/` | ~400 MB | re-run `fetch_amcu.py` |
| `data/dasu/` | 803 MB | re-run `analysis/dasu/01_extract.py` against Snowflake |

If Peter wants the EDR CSVs without rebuilding them, they are 766 MB and belong on
Drive or a shared folder, not in git.

## 6. Known gaps in reproducibility, stated rather than hidden

1. **Eight scripts depend on a scratch directory that is now empty.**
   `r9_analysis.py`, `per_office_test.py`, `recompute_metrics.py`, `gap_query.py`,
   `national_cap_test.py`, `never_sanctioned_test.py`, `decile1_collisions.py`,
   `decile1_composition.py` and `v34_test.py` read model snapshot parquet files from
   `SCRATCH / "v34"`. Their **outputs are committed** and the numbers in the write-ups
   stand, but the scripts will not re-run until that extract is rebuilt. They used to
   carry absolute paths into a local temp directory; those are now `SCRATCH`
   constants, so the failure is at least legible.
2. ~~The EDR download URL is not recorded.~~ **Closed 2026-10-22**: see section 2,
   `analysis/edr/fetch_edr.py`.
3. **`fetch_amcu.py` needs `amcu_resources.json`** in scratch, which is not committed.

Everything else in `analysis/` runs from `data/` and the warehouse.

## 7. Can a fresh clone reproduce the three-way join?

**Not on its own, and the blocker is exactly the EDR.** Checked mechanically with
`analysis/lib/repro_check.py`, which resolves every file each script reads against the
committed tree:

| | scripts |
|---|---|
| run on a fresh clone with no extra data | 15 |
| need Snowflake (Matt has it, Peter needs credentials) | 14 |
| blocked on a file that is not committed | 46 |

`edr_owners.csv` alone blocks 18 scripts, including `cobid_ownership_test.py` (the 24x)
and `cobid_pairs_review.py` (the 188). `edr_entities.csv` blocks 10 more.

So on a fresh clone, before downloading anything, a collaborator **can** read the 188
pairs, the register, the co-bidding pairs and the cover-bidding splits, and can re-run
the visuals. They **cannot** re-derive the 188 from scratch.

Two commands fix it, and neither needs anything from Mark:

```
py -3.12 analysis/run.py fetch_edr
py -3.12 analysis/edr/parse_edr.py && py -3.12 analysis/edr/parse_owners.py
```

That is about 772 MB of download and a few minutes of parsing. After it, everything in
group C that is not Snowflake-dependent or scratch-dependent runs.

## 8. A register nobody has looked at yet

While resolving the EDR URL, the data.gov.ua search returned
**Єдиний державний реєстр осіб, які вчинили корупційні або пов'язані з корупцією
правопорушення**, the state register of persons who committed corruption or
corruption-related offences, dataset `560e5f5d-0b8b-491e-a0b1-72eb08602edc`, published
by NAZK with a JSON bulk download and an open API at `corruptinfo.nazk.gov.ua`.

This has not been fetched, inspected or joined, so nothing is claimed about it. It is
flagged because the project's central unresolved question is whether any of our labels
correspond to **criminal** corruption rather than administrative findings, and this is
the first register encountered that is explicitly about adjudicated corruption offences
against named persons. Whether it carries an identifier that joins to EDRPOU or RNOKPP
is unknown and is the first thing to check.

## 9. One command to check your setup

```
py -3.12 analysis/run.py --check
```

It prints every data directory, whether it exists, and how many files it holds, then
names any key input that is missing.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
