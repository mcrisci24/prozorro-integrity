# P9. Making the data refresh run on its own: chains, catch-up estimate, task drafts

**Written:** 19 November 2026. **Status:** the plan is drafted; the catch-up and the scheduled tasks
**wait for Mark's approval**. The dashboard sidebar now shows the real state (done, see the end).

## 1. Each source, fetch to dashboard

### Prozorro bids (nightly)

| Step | Script | Output |
|---|---|---|
| sync: page the public feed by dateModified from the saved offset; keep the build_lot_bids methods with visible bids; fetch each tender | `pipeline/warehouse/refresh_live.py` (step 1) | `PROZORRO.DEV.MC_FEED_TENDERS` (PUT + COPY); offset in `data/bronze/prozorro_feed/state.json` |
| refresh: rerun the dated builds' SQL on the newly fetched tenders, then replace those tenders' rows | `refresh_live.py` (step 2), using `build_lot_bids`, `build_bid_contacts` and `build_tender_officers` | `MC_LOT_BIDS_LIVE` (and view `MC_V_LOT_BIDS_LIVE_UNMASKED`), `MC_BID_CONTACTS_LIVE`, `MC_TENDER_OFFICERS_LIVE` |
| log | `refresh_live.py` | `data/bronze/prozorro_feed/refresh_log.jsonl` (one line per run, with query IDs and seconds) |

The console and platform read the LIVE tables and view. Duplicate fetches of one tender are
collapsed by the build's `QUALIFY ROW_NUMBER() … = 1` on tender id (`reproduced`).

Two gaps in the code:

- The PUT, COPY and DDL statements in the sync are not logged with query IDs.
- The sync commits (COPY) every 1,000-item page, about every 47 seconds. Combined with the
  warehouse's 300-second auto-suspend, that keeps `COMPUTE_WH` awake for the whole sync.

### AMCU register (weekly)

| Step | Script | Output |
|---|---|---|
| list the weekly snapshot URLs (data.gov.ua dataset `1b98d102-0b52-44ba-882f-5f6a559ff81c`) | **none**: `fetch_amcu` expects `scratch/amcu_resources.json`, which does not exist | (missing) |
| download new snapshots (resumes; 265 in the manifest, all ok, newest "as of 28.09.2026") | `pipeline/bronze/fetch_amcu.py` | `data/bronze/amcu/snapshots/*.xlsx`, `manifest.json` |
| union and dedupe the snapshots | `pipeline/silver/parse_amcu.py` | `data/silver/amcu_decisions.csv` (last written 1 Oct) |
| classify the court outcome | `studies/1_paper_audit/classify_court.py` | `data/silver/amcu_decisions_court.csv` (2 Oct) |
| load to DEV | `pipeline/warehouse/load_to_dev.py` | `MC_AMCU_DECISIONS_V20261029`, view `MC_V_AMCU_FIRMS` |

**Gap: `load_to_dev` cannot be the weekly load.** It reloads all seven tables, including 6.26M
owner rows, under their fixed old names (`overwrite=True`). That would silently change the data
behind `…V20261029`.

**Gap: consumers read the dated table directly.** The console (`AMCU` constant) and the platform
(`app/data/sources.py`) read `MC_AMCU_DECISIONS_V20261029`, so they would not see a new load.

### EDR company register (monthly)

| Step | Script | Output |
|---|---|---|
| download (772 MB: UO.zip 319 MB + FOP.zip 453 MB) | `pipeline/bronze/fetch_edr.py --force` | `data/bronze/edr/UO.zip`, `FOP.zip` (28 Sep) |
| parse companies | `pipeline/silver/parse_edr.py` | `data/silver/edr_entities.csv` |
| parse owners | `pipeline/silver/parse_owners.py` | `data/silver/edr_owners.csv` (28 Sep) |
| load owners and repoint the view | `refresh_live.py` step 3 (`owners_monthly`, runs when UO.zip is 30+ days old) | `MC_EDR_OWNERS_V<date>`, view `MC_V_EDR_OWNERS_LATEST` |

These still read the 29 Sep tables after a refresh:

- `MC_EDR_ENTITIES_V20260929` (company names) is never reloaded.
- `MC_V_OWNER_NAME_FREQ`, `MC_V_FIRM_OWNERS_CAPPED` and `MC_V_STRICT_PAIRS` (`dev_views.sql`)
  read `MC_EDR_OWNERS_V20260929`. The shared-owner pair screen therefore does not move.

### DASU (out of scope)

`PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS` is Matt's table, last loaded 23 Apr 2026.

- **How to refresh it:** the public monitoring API (`https://public-api.prozorro.gov.ua/api/2.5/monitorings`,
  paged by dateModified like the tender feed) could feed an `MC_FEED_MONITORINGS` table in DEV.
  That would be the same pattern as `refresh_live`.
- **What it would need:** the console and the platform switched to read from it.

## 2. Prozorro catch-up, 17 April to today: estimate

Measured today (`reproduced`):

- **Feed sample:** one 1,000-item page at each of nine dates.
  - Weekdays carry 3,240 to 6,450 items a day; weekend days 640 to 710.
  - Weighted, that is about 3,430 a day, or **about 740,000 feed items over 216 days (about 740
    pages)**.
  - 29% of items are tenders the refresh keeps, giving **about 210,000 tenders**.
  - The live table held 519,301 tenders for the year to 17 April. At that rate, 216 days would
    be about 300,000. **Range used: 210,000 to 300,000 tenders.**
- **Fetch speed:** a full tender takes a median 1.23 s to fetch and averages 138 KB. 8 threads gave
  about 6 tenders a second on 7 Nov.
- **Rows per tender** in the live tables (last year): lot bids 2.4, contacts 2.4, officers 1.0.
- **Warehouse:** `COMPUTE_WH` is X-Small (1 credit an hour), auto-suspend 300 s. The current feed
  table holds 439 tenders in 11.2 MB, about 25 KB each.
- **Not visible to this role:** the credits used, and the price per credit.

| | Estimate |
|---|---|
| Tenders fetched | 210,000 to 300,000 |
| Rows added | lot bids 0.5 to 0.7M, contacts 0.5 to 0.7M, officers 0.2 to 0.3M |
| Download | 29 to 41 GB plain; about a third of that if gzip is requested |
| Fetch time | 10 to 14 hours |
| Runs | 7 to 10 bounded runs of up to 30,000 tenders / 90 minutes each |
| Warehouse, as the code is now | warehouse awake through the whole sync: about 10 to 14 credits |
| Warehouse, with one commit per run (proposed) | about 10 to 15 minutes per run: about 2 to 3 credits in total |
| Storage | feed table 5 to 8 GB compressed, then about 0.75 GB a month |
| Nightly afterwards | about 1,000 tenders: a few minutes of fetching, about 0.1 credit a night |

### Proposed changes to refresh_live before the catch-up

1. **Commit once per run,** buffered to a local gzip file, instead of every page. The offset is
   still saved only after a commit, so a crash re-fetches at most one run.
2. **Request gzip** from the Prozorro API.
3. **Log the query ID and duration of every statement,** including the PUT, the COPY and the DDL.
4. **Add `--owners-only`,** so the EDR task runs the owners step alone. The nightly task uses
   `--skip-owners`.

### Catch-up command (repeated until the feed reaches yesterday)

    py -3.12 analysis/run.py refresh_live --skip-owners --max-tenders 30000 --max-minutes 90

## 3. Scheduled tasks: drafts (nothing registered)

### The weekly AMCU job (new wrapper)

A new wrapper, `pipeline/warehouse/refresh_amcu.py`, is needed. It would:

1. list the dataset's resources from the data.gov.ua API;
2. run `fetch_amcu`, `parse_amcu` and `classify_court`;
3. only if a new snapshot arrived, load `MC_AMCU_DECISIONS_V<snapshot date>` (about 20k rows);
4. point a new view `MC_V_AMCU_DECISIONS_LATEST` at it and rebuild `MC_V_AMCU_FIRMS` over that
   view (all of these are our own MC_ objects);
5. log one line to `data/bronze/amcu/refresh_log.jsonl`.

The console and the platform then read the LATEST view.

### The monthly EDR job

The EDR task runs weekly, but `owners_monthly` only downloads when UO.zip is 30+ days old. That
makes it monthly in effect, and a missed month is caught up the following week.
`New-ScheduledTaskTrigger` has no monthly option.

### Registration commands

PowerShell, as Mark, no administrator rights needed:

    $repo = "C:\Users\markc\Downloads\ukraine"
    New-Item -ItemType Directory -Force "$repo\data\logs" | Out-Null
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
    $me = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
    function Act([string]$run, [string]$log) {
        New-ScheduledTaskAction -Execute "cmd.exe" -WorkingDirectory $repo `
            -Argument "/c set PYTHONIOENCODING=utf-8&& py -3.12 analysis\run.py $run >> data\logs\$log 2>&1" }
    Register-ScheduledTask -TaskPath "\Integrity\" -TaskName "Prozorro refresh" -Principal $me -Settings $settings `
        -Action (Act "refresh_live --skip-owners" "refresh_live.log") -Trigger (New-ScheduledTaskTrigger -Daily -At 3:00AM)
    Register-ScheduledTask -TaskPath "\Integrity\" -TaskName "AMCU refresh" -Principal $me -Settings $settings `
        -Action (Act "refresh_amcu" "refresh_amcu.log") -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Tuesday -At 4:00AM)
    Register-ScheduledTask -TaskPath "\Integrity\" -TaskName "EDR refresh" -Principal $me -Settings $settings `
        -Action (Act "refresh_live --owners-only" "refresh_edr.log") -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 5:00AM)

How the settings behave:

- `-StartWhenAvailable` runs a missed start as soon as the laptop wakes.
- `Interactive` means the tasks run only while Mark is signed in, and a console window may
  flash briefly.
- AMCU's snapshots are dated Mondays (for example 28.09.2026), so the AMCU task runs Tuesday.

Check, turn off, remove:

    Get-ScheduledTask -TaskPath "\Integrity\" | Get-ScheduledTaskInfo | Format-Table TaskName, LastRunTime, LastTaskResult, NextRunTime
    Disable-ScheduledTask -TaskPath "\Integrity\" -TaskName "Prozorro refresh"
    Unregister-ScheduledTask -TaskPath "\Integrity\" -TaskName "Prozorro refresh" -Confirm:$false

## 4. Dashboard (done)

`analysis/dashboard/app.py` no longer says "LIVE" or "refreshes nightly". The sidebar now shows:

- the newest tender date;
- the last successful refresh, read from `refresh_log.jsonl`, with its age;
- an amber dot when the refresh is older than a day;
- the last run's error, if it failed;
- the AMCU register date (newest snapshot in the manifest);
- the EDR download date.

The page header now reads "Prozorro data to <date>".

Checked headless in Ukrainian and English on the running console. No script exceptions and no
browser console errors. Today it reads: newest tender 2026-04-17, last refresh 2026-11-07 10:26
(12 days ago), AMCU 2026-09-28, EDR 2026-09-28.
