# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Keep the bid, contact, officer and owner tables current from Prozorro's public feed.

Why it runs here and not as a Snowflake task. BRONZE_RAW_TENDERS was last loaded on
23 April 2026 and nothing refreshes it, so a task over BRONZE would refresh nothing. The
new data has to come from the public API, and Snowflake cannot call out from our role
(PROZORRO_READ_DEV_ROLE has no external access integration; creating one needs an account
admin). So this script is scheduled on this machine (Windows Task Scheduler, daily 03:00)
and does the Snowflake work itself. If an admin grants EXECUTE TASK and an external access
integration, steps 2 and 3 move into a Snowflake task unchanged.

  1. SYNC. Page https://public-api.prozorro.gov.ua/api/2.5/tenders by dateModified from the
     saved offset (first run: 17 April 2026, where MC_LOT_BIDS ends). Keep tenders whose
     method is in build_lot_bids.METHODS and whose status means bids are visible, fetch
     each one (gzip on the wire), and buffer it to local gzip NDJSON files of CHUNK
     tenders. At the end of the run the files go into PROZORRO.DEV.MC_FEED_TENDERS in one
     PUT and one COPY, so the warehouse is woken once per run, not once per page (with a
     300 s auto-suspend, per-page commits kept it running for the whole sync). Bounded per
     run (--max-tenders, --max-minutes) and resumable: the offset is saved only after the
     commit, so a crash re-fetches at most one run.
  2. REFRESH. The *_LIVE tables start as zero-copy clones of the dated builds. For every
     tender fetched since the last refresh, the same SQL as build_lot_bids,
     build_bid_contacts and build_tender_officers runs against the feed instead of BRONZE,
     and the tender's rows are replaced. Dated builds are never touched.
  3. OWNERS, monthly. When the EDR download is 30+ days old: fetch_edr --force,
     parse_edr, parse_owners, load MC_EDR_OWNERS_V<date> and MC_EDR_ENTITIES_V<date>, and
     point MC_V_EDR_OWNERS_LATEST and MC_V_EDR_ENTITIES_LATEST at them. Run alone with
     --owners-only (the weekly EDR task: weekly check, monthly download in effect).

Every statement is logged with its query ID and seconds. A feed run appends one JSON line
to data/bronze/prozorro_feed/refresh_log.jsonl (the dashboard reads it); an --owners-only
run to data/bronze/edr/refresh_log.jsonl. A lock file per mode stops two runs of the same
mode overlapping (a scheduled start during a long catch-up exits without doing anything).

    py -3.12 analysis/run.py refresh_live --skip-owners          the nightly task
    py -3.12 analysis/run.py refresh_live --owners-only          the EDR task
    py -3.12 analysis/run.py refresh_live --max-tenders 300 --skip-owners    a quick test
    py -3.12 analysis/run.py refresh_live --backfill-cancelled   one-off: cancelled tenders since 17 April 2026

The backfill pages the same feed from 17 April 2026 up to the nightly run's saved position (read, never moved),
keeps in-scope tenders whose current status is cancelled (which also catches tenders stored earlier in another status
and cancelled later: cancelling moves a tender's dateModified forward), and writes each listed one to a census file.
Tenders whose cancelled version is already in the feed table are skipped, its own offset is saved after each load,
and it holds the nightly lock, so it is safe to stop and rerun.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import BRONZE, BRONZE_EDR, SILVER  # noqa: E402

import argparse
import datetime as dt
import gzip
import http.client
import json
import os
import shutil
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import snowflake.connector

import build_bid_contacts as BC  # noqa: E402
import build_lot_bids as LB  # noqa: E402
import build_tender_officers as TO  # noqa: E402

API = "https://public-api.prozorro.gov.ua/api/2.5"
UA = "prozorro-research-sync/1.0"
FEED = "PROZORRO.DEV.MC_FEED_TENDERS"
LIVE = [  # (live table, dated build it starts from)
    ("PROZORRO.DEV.MC_LOT_BIDS_LIVE", LB.TABLE),
    ("PROZORRO.DEV.MC_BID_CONTACTS_LIVE", BC.TABLE),
    ("PROZORRO.DEV.MC_TENDER_OFFICERS_LIVE", TO.TABLE),
]
LIVE_VIEW = "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED"
OWNERS_VIEW = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
OWNERS_FIRST = "PROZORRO.DEV.MC_EDR_OWNERS_V20260929"
ENTITIES_VIEW = "PROZORRO.DEV.MC_V_EDR_ENTITIES_LATEST"
ENTITIES_FIRST = "PROZORRO.DEV.MC_EDR_ENTITIES_V20260929"
STATE_DIR = BRONZE / "prozorro_feed"
STATE = STATE_DIR / "state.json"
LOG = STATE_DIR / "refresh_log.jsonl"
EDR_LOG = BRONZE_EDR / "refresh_log.jsonl"
PENDING = STATE_DIR / "pending"           # this run's buffered tenders, until the commit
MANIFEST = PENDING / "manifest.json"      # the feed position the buffered files reach (last completed page)
NET_ERRORS = (OSError, http.client.HTTPException, json.JSONDecodeError)   # URLError and timeouts are OSErrors
CHUNK = 5000                              # tenders per gzip file; one COPY loads them in parallel
LOCK_STALE_H = 6                          # a lock older than this is from a crashed run
START = dt.datetime(2026, 4, 17, tzinfo=dt.timezone.utc)
# cancelled added 2026-11-30: without it a lot cancelled after its bids never reached the warehouse, so 2026 history and
# outcomes missed every lot that ended without an award (docs/bid/B2a_code_review.md, leakage-2)
KEEP_STATUS = {"complete", "active.awarded", "active.qualification", "unsuccessful", "cancelled"}
BACKFILL_DIR = STATE_DIR / "backfill_cancelled"            # its own buffer; never the nightly run's PENDING
BACKFILL_STATE = STATE_DIR / "backfill_cancelled_state.json"
CENSUS = STATE_DIR / "cancelled_census.jsonl"              # every in-scope cancelled tender the source listed
SRC = "PROZORRO.BRONZE.BRONZE_RAW_TENDERS"
HERE = _Path(__file__).resolve().parent


def get(url: str, tries: int = 5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":   # about 3x less on the wire
                    body = gzip.decompress(body)
                return json.loads(body)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(s: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1), encoding="utf-8")


def q(cur, sql, log=None, name=None):
    """Run one statement; with a log, record its query ID and seconds (every statement is logged)."""
    t0 = time.perf_counter()
    cur.execute(sql)
    if log is not None and name:
        log.setdefault("queries", []).append(
            {"step": name, "qid": cur.sfqid, "s": round(time.perf_counter() - t0, 1)})
    return cur


def acquire_lock(path: _Path) -> bool:
    """One run per mode at a time. A lock left by a crashed run is taken over after LOCK_STALE_H."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        if time.time() - path.stat().st_mtime < LOCK_STALE_H * 3600:
            return False
        path.unlink(missing_ok=True)
        return acquire_lock(path)
    os.write(fd, f"{os.getpid()} {dt.datetime.now().isoformat(timespec='seconds')}".encode())
    os.close(fd)
    return True


# ------------------------------------------------------------------------------ 1. sync
def commit(cur, files: list[str], log: dict) -> None:
    """Load this run's buffered gzip files into the feed table: one PUT, one COPY."""
    if not files:
        return
    q(cur, f"PUT 'file://{PENDING.as_posix()}/feed_*.json.gz' @%MC_FEED_TENDERS "
           "AUTO_COMPRESS=FALSE OVERWRITE=TRUE PARALLEL=8", log, "put feed files")
    q(cur, f"""COPY INTO {FEED} (ID, DATE_MODIFIED, DATA, FETCHED_AT)
        FROM (SELECT $1:id::STRING, TRY_TO_TIMESTAMP_NTZ($1:dateModified::STRING), $1,
                     CURRENT_TIMESTAMP()::TIMESTAMP_NTZ FROM @%MC_FEED_TENDERS)
        FILE_FORMAT = (TYPE = JSON) PURGE = TRUE""", log, f"copy {FEED}")


def salvage(path: _Path) -> int:
    """Keep every complete line of a buffer file. A run killed mid-write can leave a broken tail,
    which would make the whole COPY fail. Returns the number of tenders kept."""
    n = 0
    try:
        with gzip.open(path, "rt", encoding="utf-8") as g:
            for _ in g:
                n += 1
        return n
    except (EOFError, OSError):
        pass
    tmp, n = path.with_name(path.name + ".tmp"), 0
    with gzip.open(path, "rt", encoding="utf-8") as src, gzip.open(tmp, "wt", encoding="utf-8") as dst:
        try:
            for line in src:
                json.loads(line)
                dst.write(line)
                n += 1
        except (EOFError, OSError, ValueError):
            pass
    tmp.replace(path)
    return n


def recover(cur, state: dict, log: dict) -> None:
    """Load what an interrupted run had already downloaded, then resume from the feed position its
    manifest records (the last page it completed). Leftovers without a manifest are discarded."""
    if not PENDING.exists():
        return
    files = sorted(PENDING.glob("feed_*.json.gz"))
    man = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else None
    if files and man:
        kept = sum(salvage(f) for f in files)
        commit(cur, [str(f) for f in files], log)
        state.update(offset=man["offset"], feed_reached=man["reached"])
        save_state(state)
        log["recovered"] = {"files": len(files), "tenders": kept, "through": man["reached"]}
    shutil.rmtree(PENDING, ignore_errors=True)


def sync(cur, state: dict, max_tenders: int, max_minutes: float, log: dict, threads: int = 16) -> None:
    q(cur, f"""CREATE TABLE IF NOT EXISTS {FEED} (ID STRING, DATE_MODIFIED TIMESTAMP_NTZ,
               DATA VARIANT, FETCHED_AT TIMESTAMP_NTZ)""", log, f"ensure {FEED}")
    recover(cur, state, log)                       # an earlier run's downloads are loaded, not refetched
    offset = state.get("offset") or str(START.timestamp())
    reached = state.get("feed_reached")
    methods = set(LB.METHODS)
    PENDING.mkdir(parents=True, exist_ok=True)
    files, out, in_file = [], None, 0
    t0, seen, fetched = time.perf_counter(), 0, 0
    try:
        with ThreadPoolExecutor(threads) as ex:
            while fetched < max_tenders and (time.perf_counter() - t0) / 60 < max_minutes:
                try:
                    page = get(f"{API}/tenders?offset={offset}&limit=1000"
                               "&opt_fields=status,procurementMethodType")
                    items = page.get("data") or []
                    if not items:
                        break
                    seen += len(items)
                    want = [x["id"] for x in items
                            if x.get("procurementMethodType") in methods and x.get("status") in KEEP_STATUS]
                    for d in ex.map(lambda i: (get(f"{API}/tenders/{i}") or {}).get("data"), want):
                        if not d:
                            continue
                        if out is None or in_file >= CHUNK:
                            if out is not None:
                                out.close()
                            p = PENDING / f"feed_{int(time.time() * 1000)}_{len(files):03d}.json.gz"
                            out, in_file = gzip.open(p, "wt", encoding="utf-8"), 0
                            files.append(str(p))
                        out.write(json.dumps(d, ensure_ascii=False) + "\n")
                        in_file += 1
                        fetched += 1
                except NET_ERRORS as e:
                    # The connection dropped. Keep everything downloaded so far: what precedes the last
                    # completed page is committed below, and that page is fetched again next time.
                    log["stopped_early"] = f"{type(e).__name__}: {str(e)[:200]}"
                    break
                offset, reached = page["next_page"]["offset"], items[-1]["dateModified"]
                MANIFEST.write_text(json.dumps({"offset": offset, "reached": reached}), encoding="utf-8")
                if len(items) < 1000:      # a short page is the end of the feed for now
                    break
    finally:
        if out is not None:
            out.close()
    log.update(feed_items_seen=seen, tenders_fetched=fetched, fetch_s=round(time.perf_counter() - t0))
    commit(cur, files, log)        # if this fails too, the files and manifest stay for recover()
    state.update(offset=offset, feed_reached=reached)
    save_state(state)              # only now: everything up to this offset is in the warehouse
    shutil.rmtree(PENDING, ignore_errors=True)
    log.update(tenders_loaded=fetched, feed_reached=reached, sync_s=round(time.perf_counter() - t0))


def backfill_cancelled(cur, log: dict, threads: int = 16, batch: int = 20000) -> None:
    """One pass from START to the nightly position; see the module docstring."""
    live = load_state()
    stop = dt.datetime.fromisoformat(live["feed_reached"])          # the nightly run's position, read only
    st = json.loads(BACKFILL_STATE.read_text(encoding="utf-8")) if BACKFILL_STATE.exists() else {}
    offset = st.get("offset") or str(START.timestamp())
    have = {r[0] for r in q(cur, f"SELECT DISTINCT ID FROM {FEED} WHERE DATA:status::STRING = 'cancelled'",
                            log, "cancelled already stored").fetchall()}
    log["already_stored_cancelled"] = len(have)
    methods = set(LB.METHODS)
    shutil.rmtree(BACKFILL_DIR, ignore_errors=True)
    BACKFILL_DIR.mkdir(parents=True)
    t0, pages, listed, loaded, skipped, missing_detail = time.perf_counter(), 0, 0, 0, 0, 0
    box = {"files": [], "out": None, "in_file": 0, "pending": 0}
    reached, done = st.get("through"), False

    def load_batch():
        if box["out"] is not None:
            box["out"].close()
            box["out"] = None
        if box["files"]:
            q(cur, f"PUT 'file://{BACKFILL_DIR.as_posix()}/backfill_*.json.gz' @%MC_FEED_TENDERS/backfill_cancelled/ "
                   "AUTO_COMPRESS=FALSE OVERWRITE=TRUE PARALLEL=8", log, "put backfill files")
            q(cur, f"""COPY INTO {FEED} (ID, DATE_MODIFIED, DATA, FETCHED_AT)
                FROM (SELECT $1:id::STRING, TRY_TO_TIMESTAMP_NTZ($1:dateModified::STRING), $1,
                             CURRENT_TIMESTAMP()::TIMESTAMP_NTZ FROM @%MC_FEED_TENDERS/backfill_cancelled/)
                FILE_FORMAT = (TYPE = JSON) PURGE = TRUE""", log, f"copy backfill into {FEED}")
            for f in box["files"]:
                _Path(f).unlink(missing_ok=True)
        box.update(files=[], in_file=0, pending=0)
        st.update(offset=offset, through=reached)
        BACKFILL_STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")   # only after the load

    with ThreadPoolExecutor(threads) as ex, CENSUS.open("a", encoding="utf-8") as census:
        while not done:
            page = get(f"{API}/tenders?offset={offset}&limit=1000&opt_fields=status,procurementMethodType,tenderPeriod")
            items = page.get("data") or []
            if not items:
                break
            pages += 1
            want = []
            for x in items:
                if dt.datetime.fromisoformat(x["dateModified"]) > stop:
                    done = True
                    break
                if x.get("procurementMethodType") in methods and x.get("status") == "cancelled":
                    listed += 1
                    census.write(json.dumps({"id": x["id"], "dateModified": x["dateModified"],
                                             "method": x["procurementMethodType"],
                                             "deadline": (x.get("tenderPeriod") or {}).get("endDate")}) + "\n")
                    if x["id"] in have:
                        skipped += 1
                    else:
                        want.append(x["id"])
            for d in ex.map(lambda i: (get(f"{API}/tenders/{i}") or {}).get("data"), want):
                if not d:
                    missing_detail += 1
                    continue
                if box["out"] is None or box["in_file"] >= CHUNK:
                    if box["out"] is not None:
                        box["out"].close()
                    fp = BACKFILL_DIR / f"backfill_{int(time.time() * 1000)}_{len(box['files']):03d}.json.gz"
                    box["out"], box["in_file"] = gzip.open(fp, "wt", encoding="utf-8"), 0
                    box["files"].append(str(fp))
                box["out"].write(json.dumps(d, ensure_ascii=False) + "\n")
                box["in_file"] += 1
                box["pending"] += 1
                loaded += 1
                have.add(d["id"])
            if not done:
                offset, reached = page["next_page"]["offset"], items[-1]["dateModified"]
                if len(items) < 1000:
                    done = True
            else:
                reached = live["feed_reached"]
            if box["pending"] >= batch:
                load_batch()
            if pages % 100 == 0:
                print(f"  {pages} pages, listed {listed}, loaded {loaded}, reached {reached}", flush=True)
    load_batch()
    st["finished"] = dt.datetime.now().isoformat(timespec="seconds")
    BACKFILL_STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")
    log.update(backfill={"pages": pages, "cancelled_listed": listed, "loaded": loaded, "already_stored": skipped,
                         "listed_but_not_fetchable": missing_detail, "stop_at": live["feed_reached"],
                         "seconds": round(time.perf_counter() - t0)})


# --------------------------------------------------------------------------- 2. refresh
def from_feed(sql: str, since: str, upto: str) -> str:
    """The dated build's SQL, reading the newly fetched tenders instead of BRONZE."""
    src = (f"(SELECT DATA AS data FROM {FEED} WHERE FETCHED_AT > '{since}'::TIMESTAMP_NTZ "
           f"AND FETCHED_AT <= '{upto}'::TIMESTAMP_NTZ)")
    return sql.replace(SRC, src)


def refresh(cur, state: dict, log: dict) -> None:
    for live, base in LIVE:
        q(cur, f"CREATE TABLE IF NOT EXISTS {live} CLONE {base}", log, f"ensure {live}")
    q(cur, LB.VIEW_SQL.replace(LB.VIEW, LIVE_VIEW).replace(LB.TABLE, LIVE[0][0]), log, f"view {LIVE_VIEW}")
    since = state.get("refreshed_through", "1970-01-01 00:00:00")
    upto, n = q(cur, f"SELECT MAX(FETCHED_AT)::STRING, COUNT(DISTINCT ID) FROM {FEED} "
                     f"WHERE FETCHED_AT > '{since}'::TIMESTAMP_NTZ", log, "new feed rows").fetchone()
    if not n:
        log["refreshed_tenders"] = 0
        return
    tmp_lb = "PROZORRO.DEV.MC_TMP_LB"
    lb_sql = LB.SQL.format(table=tmp_lb, methods=", ".join(f"'{m}'" for m in LB.METHODS),
                           cmin=LB.CREATED_MIN, lo=LB.LO)
    jobs = [
        (LIVE[0][0], tmp_lb, lb_sql.replace(f"CREATE TABLE {tmp_lb}",
                                            f"CREATE OR REPLACE TEMPORARY TABLE {tmp_lb}")),
        (LIVE[1][0], "PROZORRO.DEV.MC_TMP_BC",
         BC.SQL.replace(f"CREATE TABLE {BC.TABLE}",
                        "CREATE OR REPLACE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_BC")
               .replace(BC.LB, tmp_lb)),
        (LIVE[2][0], "PROZORRO.DEV.MC_TMP_TO",
         TO.SQL.replace(f"CREATE TABLE {TO.TABLE}",
                        "CREATE OR REPLACE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_TO")
               .replace(TO.LB, tmp_lb)),
    ]
    changed = (f"SELECT DISTINCT ID FROM {FEED} WHERE FETCHED_AT > '{since}'::TIMESTAMP_NTZ "
               f"AND FETCHED_AT <= '{upto}'::TIMESTAMP_NTZ")
    for live, tmp, sql in jobs:
        q(cur, from_feed(sql, since, upto), log, f"build {tmp}")
        q(cur, "BEGIN", log, "begin")
        q(cur, f"DELETE FROM {live} WHERE tid IN ({changed})", log, f"delete {live}")
        q(cur, f"INSERT INTO {live} SELECT * FROM {tmp}", log, f"insert {live}")
        q(cur, "COMMIT", log, "commit")
    state["refreshed_through"] = upto
    save_state(state)
    log["refreshed_tenders"] = int(n)


# ---------------------------------------------------------------------------- 3. owners
def owners_monthly(conn, cur, log: dict) -> None:
    q(cur, f"CREATE VIEW IF NOT EXISTS {OWNERS_VIEW} AS SELECT * FROM {OWNERS_FIRST}", log, f"ensure {OWNERS_VIEW}")
    q(cur, f"CREATE VIEW IF NOT EXISTS {ENTITIES_VIEW} AS SELECT * FROM {ENTITIES_FIRST}", log, f"ensure {ENTITIES_VIEW}")
    uo = BRONZE_EDR / "UO.zip"
    age = (time.time() - uo.stat().st_mtime) / 86400 if uo.exists() else 999
    log["edr_age_days"] = round(age)
    if age < 30:
        log["owners"] = "skipped: register under 30 days old"
        return
    py = _sys.executable
    for script, args in ((HERE.parent / "bronze" / "fetch_edr.py", ["--force"]),
                         (HERE.parent / "silver" / "parse_edr.py", []),
                         (HERE.parent / "silver" / "parse_owners.py", [])):
        t0 = time.perf_counter()
        rc = subprocess.call([py, str(script), *args])
        log.setdefault("steps", []).append({"step": script.name, "rc": rc, "s": round(time.perf_counter() - t0)})
        if rc:
            raise RuntimeError(f"{script.name} exited {rc}")
    from load_to_dev import csv, owners
    from snowflake.connector.pandas_tools import write_pandas
    stamp = f"{dt.date.today():%Y%m%d}"
    for view, table, build in ((OWNERS_VIEW, f"MC_EDR_OWNERS_V{stamp}", owners),
                               (ENTITIES_VIEW, f"MC_EDR_ENTITIES_V{stamp}", lambda: csv(SILVER / "edr_entities.csv"))):
        if not q(cur, f"SHOW TABLES LIKE '{table}' IN SCHEMA PROZORRO.DEV", log, f"exists {table}").fetchall():
            t0 = time.perf_counter()
            df = build()
            df.columns = [c.upper() for c in df.columns]
            _, _, nrows, _ = write_pandas(conn, df, table, database="PROZORRO", schema="DEV", auto_create_table=True)
            log.setdefault("loads", []).append({"table": table, "rows": int(nrows), "s": round(time.perf_counter() - t0)})
        q(cur, f"CREATE OR REPLACE VIEW {view} AS SELECT * FROM PROZORRO.DEV.{table}", log, f"repoint {view}")
    log["owners_table"] = f"MC_EDR_OWNERS_V{stamp}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--max-tenders", type=int, default=30000)
    ap.add_argument("--max-minutes", type=float, default=90)
    ap.add_argument("--skip-owners", action="store_true")
    ap.add_argument("--owners-only", action="store_true", help="only the monthly EDR step (the EDR task)")
    ap.add_argument("--threads", type=int, default=16, help="parallel tender fetches (was 8; 16 halves the catch-up)")
    ap.add_argument("--backfill-cancelled", action="store_true", help="one-off: cancelled tenders since 17 April 2026")
    a = ap.parse_args()

    mode = "owners" if a.owners_only else "backfill_cancelled" if a.backfill_cancelled else "feed"
    log_path = EDR_LOG if a.owners_only else LOG
    lock = (BRONZE_EDR if a.owners_only else STATE_DIR) / "refresh.lock"
    if not acquire_lock(lock):
        print(f"another {mode} refresh is running ({lock} exists); nothing done", flush=True)
        return
    state, log = load_state(), {"started": dt.datetime.now().isoformat(timespec="seconds"), "mode": mode}
    conn = None
    try:
        conn = snowflake.connector.connect(connection_name="prozorro", application="mark_refresh_live")
        cur = conn.cursor()
        q(cur, "USE SCHEMA PROZORRO.DEV", log, "use schema")
        q(cur, "ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200", log, "timeout 7200 s")
        q(cur, f"ALTER SESSION SET QUERY_TAG = 'mark live refresh ({mode})'", log, "query tag")
        if a.backfill_cancelled:
            backfill_cancelled(cur, log, a.threads)
        elif not a.owners_only:
            log["threads"] = a.threads
            sync(cur, state, a.max_tenders, a.max_minutes, log, a.threads)
            refresh(cur, state, log)
        if not a.backfill_cancelled and (a.owners_only or not a.skip_owners):
            owners_monthly(conn, cur, log)
        log["status"] = "ok"
    except Exception as e:
        log["status"] = f"error: {type(e).__name__}: {str(e)[:300]}"
        raise
    finally:
        if conn is not None:
            conn.close()
        lock.unlink(missing_ok=True)
        log["finished"] = dt.datetime.now().isoformat(timespec="seconds")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(log, ensure_ascii=False) + "\n")
        print(json.dumps({k: v for k, v in log.items() if k != "queries"}, ensure_ascii=False, indent=1))
        print(f"{len(log.get('queries', []))} statements logged to {log_path}", flush=True)


if __name__ == "__main__":
    main()
