# analysis/

Every piece of analysis code in the project, in one place. Nothing here needs to be
edited to run, and nothing here knows where it is: data locations come from
`lib/paths.py`, so if the project moves you change one file.

## Start here

```bash
py -3.12 analysis/run.py --check        # are the inputs present?
py -3.12 analysis/run.py                # list all 102 scripts with a one-line summary
py -3.12 analysis/run.py base_rates     # run one, by any unambiguous prefix
```

Anything after the script name is passed through, so
`run.py 11_topics --seed 7 --k 8` works. Scripts are ordinary Python and can also be run
directly: `py -3.12 analysis/studies/3_dasu_findings/11_topics_kmeans.py`.

Three tags in the listing:

| tag | meaning |
|---|---|
| *(none)* | local and offline, safe to run any time |
| `[SF]` | opens a Snowflake connection, costs warehouse time, read-only |
| `[net]` | calls an external API |

## Layout

One folder per study, numbered like the write-ups in `docs/cartel/`, so a number in a
document leads to the folder that produced it.

```
analysis/
  run.py              entry point and catalogue
  pipeline.py         the whole spine, in order
  lib/                paths.py (where the data lives), plain_docx.py, repro_check.py
  pipeline/           getting and building data
    bronze/ silver/ gold/   the local medallion layers
    warehouse/              PROZORRO.DEV builds and the daily live refresh
  studies/
    1_paper_audit/              C1 C3 C4   the October audit of the paper's register, labels and tables
    2_shared_owners/            C2 C5 C9   the 24x result, the 188 pairs, the visuals
    3_dasu_findings/            C6 C7      DASU violation codes, stages 03 to 11
    4_warehouse_checks/         C8 C13     what is (and is not) in the warehouse; Snowflake preflight
    5_courts_and_nazk/          C10 C11 C15 C18   criminal route, NAZK register, named convictions
    6_models/                   C12 C14 C20 C21   forecasting, model diagnostics, surprise awards
    7_buyers_officers_contacts/ C16 C17 C18       favouritism, subcontracting, shared contacts, sole traders
    8_sanctions_and_triage/     C19        sanctions, war industries, triage rules, review flag, successors
  reports/            the Word document builders and deliverables/index.html
  dashboard/          the Prozorro Integrity Console
```

Data lives in `data/bronze`, `data/silver` and `data/gold` (not in git). Matt's repo copies
and paper were moved out of the project on 2026-11-12 to
`C:/Users/markc/Downloads/ukraine_archive_2026-11-12/matt/`; only `studies/1_paper_audit/`
and `lib/repro_check.py` read them (`lib/paths.py: MATT`).

## The order things run in

Most scripts are standalone. Three chains have a required order.

**DASU violation relabelling** (`pipeline/bronze/01_extract`, `pipeline/silver/02_redact_and_codebook`, then `studies/3_dasu_findings/`), stages 1 to 11:

| stage | what it does | needs |
|---|---|---|
| `01_extract` | pull the corpus out of Snowflake | `[SF]` |
| `02_redact_and_codebook` | redact personal data, derive the codebook from the corpus | 01 |
| `03_classify` | LLM classification | 02, `[net]`, an API key |
| `04_baseline` | TF-IDF baseline, temporal holdout, micro F1 0.836 | 02 |
| `05_label_and_discover` | label the 10,736 uncoded, NMF topics | 02 |
| `06_prevalence_correction` | adjusted classify-and-count | 04, 05 |
| `07_entities_and_links` | pull names out, link to the owner register | 02 |
| `08_llm_offline` | run the LLM steps with no API key | 02, 04 |
| `09_code_semantics` | what the codes actually mean | `reference/` |
| `10_cluster_validation` | is 14 topics right? NMF vs k-means, k=4 to 24 | 02, slow |
| `10b_cluster_selection` | pick k honestly, excluding degenerate solutions | 10 |
| `11_topics_kmeans` | the validated clustering at k=10 | 02 |

**Co-bidding and ownership** (`pipeline/gold/` and `studies/2_shared_owners/`):

```
firm_entry_and_rings  [SF]  ->  cobid_rings.csv
cobid_ownership_test        ->  the 24x result
cobid_pairs_review          ->  the 188 pairs, read by hand
cover_bidding         [SF]  ->  per-lot win splits for all 150,994 pairs
cover_bidding_compare       ->  the proxy-competition answer
build_network_data          ->  network_data.json   -> ownership_network.html
build_pairs_data            ->  pairs_data.json     -> cobidding_pairs.html
```

**Buyers, favouritism and subcontracting** (5 November meeting, write-up C16). One ~45
minute warehouse build, then four analyses that each take under a minute:

```
build_lot_bids                     [SF]  ->  DEV.MC_LOT_BIDS_V20261105, every bid with its buyer
                                              DEV.MC_V_LOT_BIDS_UNMASKED, minus martial-law masked tenders
buyer_favouritism                  [SF]  ->  who awards to the 188 pairs, favoured suppliers, cheapest vs familiar
buyer_spread                       [SF]  ->  how spread out each buyer's awards are (needs buyer_favouritism)
subcontract_links                  [SF]  ->  winners naming a losing rival as subcontractor
exclusion_window                   [SF]  ->  AMCU-sanctioned firms winning inside their 3-year window
build_bid_contacts                 [SF]  ->  DEV.MC_BID_CONTACTS_V20261106, every bid's phone, email, contact (~25 min)
parse_fop_register                 [SF]  ->  sole traders matched to the state register (FOP.zip) by name
sole_traders                       [SF]  ->  shared contacts, sole-trader ties, subcontract chains (C17)
build_tender_officers              [SF]  ->  DEV.MC_TENDER_OFFICERS_V20261107, contact officer per tender (~25 min)
officer_favouritism                [SF]  ->  favouritism per officer, suppliers following officers (C18)
court_names                        [SF]  ->  convicted people named via NAZK case numbers (C18)
refresh_live                       [SF][net] ->  daily: Prozorro feed -> DEV live tables (C18 D)
sanction_effect                    [SF]  ->  do sanctioned firms keep winning? (C19 A)
critical_industries                [SF]  ->  signals by war-critical industry (C19 B)
triage_thresholds                  [SF]  ->  calibrated look-into-it rules (C19 C)
review_score                       [SF]  ->  company review-priority score, forward-tested (C19 D)
successor_firms                    [SF]  ->  do sanctioned firms come back under a new code? (C19 E)
model_diagnostics                        ->  every model and rule scored on held-out data (C20, dashboard tab 9)
```

The two HTML files are built by injecting the JSON into the matching `*_template.html`
in `studies/2_shared_owners/`. Rebuild after changing either:

```bash
py -3.12 analysis/run.py build_network_data
py -3.12 analysis/run.py build_pairs_data
```

## The dashboard for Ukrainian oversight bodies

`analysis/dashboard/app.py`, bilingual (Ukrainian/English), one tab per recommendation, reading the
live tables that `refresh_live` updates daily:

```bash
py -3.12 -m streamlit run analysis/dashboard/app.py
```

## Where the results are

Scripts write CSV and JSON next to their inputs under `data/`. The Word documents are
built into `deliverables/` (15 October snapshots and superseded versions are in
`docs/archive/` and `deliverables/archive/`; do not read those). The markdown write-ups are in `docs/cartel/`
and copied into `deliverables/` by `build_index`:

| document | covers |
|---|---|
| `deliverables/Roman_One_Page_Summary.docx` | one page in plain English, findings and recommendations |
| `deliverables/Mark_Crisci_Results_Brief.docx` | three pages, the whole picture |
| `deliverables/Mark_Crisci_Results_To_Date.docx` | the full version, nineteen sections |
| `C5_professor_questions.md` | the professor's questions, answered |
| `C6_violation_relabelling.md` | the DASU pipeline |
| `C7_what_is_corruption.md` | what the codes mean, base rates, clustering, foreign bidders |
| `C15_criminal_convictions_join.md` | the 43,477 criminal verdicts joined to bidders |
| `C18_officers_court_names_refresh.md` | officers, named convictions, the live refresh |
| `C17_sole_traders_contacts.md` | sole traders, the shared phone/email screen, subcontract chains |
| `C16_buyers_favouritism_subcontracting.md` | the 5 November meeting: buyers, spread, favouritism, subcontracting |

The LLM answer files produced by `studies/3_dasu_findings/08_llm_offline.py` live in
`data/dasu/llm_exchange/` and are mirrored into the repo at `llm_exchange/`.
They are results, not code, and do not belong under `analysis/`.

## Everything readable is in deliverables/

Open **`deliverables/index.html`**. It links every document and visual, and nothing in
that folder needs a script run to view. Rebuild the whole folder with:

```bash
py -3.12 analysis/run.py build_all
```

Scripts write result CSVs next to their inputs under `data/`. Anything meant to be
**read** goes to `deliverables/`. That is the whole rule.

## Which HTML file to open

The `*_template.html` files are **sources, not pages**. Opening one shows a notice
telling you so, because opening the template and getting a blank screen is an easy
mistake to make. The pages to actually open are:

| open this | built from | rebuild with |
|---|---|---|
| `deliverables/methods_tree.html` | `analysis/reports/methods_tree_template.html` | `run.py build_methods_tree` |
| `deliverables/ownership_network.html` | `analysis/studies/2_shared_owners/network_template.html` | `run.py build_visuals` |
| `deliverables/cobidding_pairs.html` | `analysis/studies/2_shared_owners/pairs_template.html` | `run.py build_visuals` |

## Things worth knowing before you run anything

**The warehouse scripts are slow and they cost money.** `cover_bidding` took 1,803s and
scanned the whole raw table. Check `data/gold/` for an existing output before re-running.

**Always guard the VARCHAR half of `BRONZE_RAW_TENDERS`.** 48.3% of its 28,779,842 rows
store the payload as a JSON string, and a path expression against a VARCHAR returns NULL
with no error, so an unguarded query silently reads 56.8% of the data. Every query here
opens with:

```sql
IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data)
```

**Never filter Prozorro on `countryName`.** It is free text and dirty: five junk values
account for 62,385 lot-bids. Use `identifier.scheme`.

**`--seed` is the first thing to change** on anything involving clustering. If a result
moves when you change the seed, it was not a result.

---

© 2026 Mark Crisci. All rights reserved. Proprietary and confidential: no part of this work, including its methods, may be copied, distributed, presented or used without written permission.
