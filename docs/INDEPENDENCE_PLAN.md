# Independence plan: run everything without Matt's Snowflake or Google Cloud

© 2026 Mark Crisci. All rights reserved.

Goal: every step from raw public data to the dashboard runs on Mark's machine (or Mark's own
accounts), from public sources, with no access to Matt's warehouse or buckets.

## What depends on Matt today

| dependency | owner | what it holds | public replacement |
|---|---|---|---|
| Snowflake account `PROZORRO` (role `PROZORRO_READ_DEV_ROLE`) | Matt | `BRONZE_RAW_TENDERS` (28,779,842 Prozorro tender records, frozen 2026-04-23), DASU monitorings, our `MC_*` tables in `DEV` | Prozorro public API, DASU public API |
| Google Cloud Storage, project `zorro-493007` (`dnd2-snapshots`, `gnn-v3-cartel-snapshot`, `prozorro-api-archive`) | Matt | frozen snapshots and a Prozorro API archive (per his `DATA_ACCESS.md`; contents never checked by us) | the same public APIs; not needed |
| Snowflake Cortex `TRANSLATE` | Matt's account | dashboard English names and texts | keep the translation cache (already local); new texts need a replacement (below) |

Everything else is already local and from public sources: the EDR company and sole-trader
registers (data.gov.ua), the AMCU register rebuilt from snapshots, the NAZK register, and
14 years of court-register archives.

## The public sources

1. **Prozorro tenders.** Public API `https://public-api.prozorro.gov.ua/api/2.5/tenders`, ordered
   by `dateModified` with `next_page` offsets (`refresh_live.py` already pages it). For the
   current analyses we need competitive procedures since 2020: about 2.4 million tenders
   (MC_LOT_BIDS covers 2,430,896). At 8 parallel requests that is roughly one to two days of
   downloading, done once, then nightly increments.
2. **DASU monitorings.** Public audit API `https://audit-api.prozorro.gov.ua/api/2.5/monitorings`
   (the source of Matt's 76,000 rows). To verify: endpoint and fields before the full pull.
3. **EDR, FOP, AMCU, NAZK, court register.** Already downloaded by `analysis/pipeline/bronze/`.

## Engine (needs your OK: project rule 7)

The Snowflake SQL is written for Snowflake (`d:id::STRING`, `LATERAL FLATTEN`,
`REGEXP_SUBSTR_ALL`). Recommended local engine: **DuckDB** over compressed Parquet files. It is
one pip package, has no server, reads JSON natively, supports `QUALIFY` and window functions,
and handles tens of millions of rows on a laptop. Expected size: tens of GB of Parquet for the
2020+ scope. Alternative: a Snowflake trial account of your own, which keeps the SQL
unchanged but costs money after the trial.

## Steps, in order

1. `analysis/pipeline/bronze/fetch_prozorro.py`: a resumable full download of the public API
   into `data/bronze/prozorro/*.jsonl.gz`, by month, with checksums. Reuses the paging in
   `refresh_live.py`.
2. `fetch_dasu.py`: the same for DASU monitorings.
3. `analysis/pipeline/silver/build_lot_bids_duckdb.py`: the lot-bids, contacts and officers
   tables as Parquet. Port the three Snowflake builds, then check them against the
   Snowflake versions row for row (counts, distinct keys, a sample of tenders) before
   switching.
4. Port the analyses (`buyer_favouritism`, `buyer_spread`, `sole_traders`,
   `officer_favouritism`, `subcontract_links`, `exclusion_window`, `court_names`) to read
   Parquet through one shared `lib/db.py`, so a single setting chooses Snowflake or DuckDB.
5. Point the dashboard at DuckDB. Translation: keep `data/gold/translation_cache.csv`. For new
   texts, choose between an offline translation model (a neural network: needs your OK under
   rule 7) and showing only the transliterated names.
6. Nightly refresh: `refresh_live.py` writing Parquet instead of Snowflake.
7. When the local numbers match the Snowflake numbers, remove the `MC_*` tables from Matt's
   `PROZORRO.DEV`. Those tables are what Roman and the team use, so tell them first.

## Reproducibility note

Matt's April snapshot is not reproducible from today's API: Prozorro edits records
after publication (for example, 43,497 pre-invasion tenders were later masked under martial
law). A fresh download is a new, dated snapshot. Results from it are labelled with its date,
and are not presented as reproductions of numbers computed on Matt's snapshot.
