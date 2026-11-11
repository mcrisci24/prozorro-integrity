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
     each one, and load it into PROZORRO.DEV.MC_FEED_TENDERS (PUT + COPY, gzip NDJSON).
     Bounded per run (--max-tenders, --max-minutes) and resumable: the offset is saved
     after every committed page, so the backlog is worked off over several nights.
  2. REFRESH. The *_LIVE tables start as zero-copy clones of the dated builds. For every
     tender fetched since the last refresh, the same SQL as build_lot_bids,
     build_bid_contacts and build_tender_officers runs against the feed instead of BRONZE,
     and the tender's rows are replaced. Dated builds are never touched.
  3. OWNERS, monthly. When the EDR download is 30+ days old: fetch_edr --force,
     parse_edr, parse_owners, load MC_EDR_OWNERS_V<date>, and point
     MC_V_EDR_OWNERS_LATEST at it.

Every run appends one JSON line (counts, query IDs, seconds) to
data/bronze/prozorro_feed/refresh_log.jsonl.

    py -3.12 analysis/run.py refresh_live                       what the schedule runs
    py -3.12 analysis/run.py refresh_live --max-tenders 300 --skip-owners    a quick test
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import BRONZE, BRONZE_EDR  # noqa: E402

import argparse
import datetime as dt
import gzip
import json
import os
import subprocess
import tempfile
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
STATE_DIR = BRONZE / "prozorro_feed"
STATE = STATE_DIR / "state.json"
LOG = STATE_DIR / "refresh_log.jsonl"
START = dt.datetime(2026, 4, 17, tzinfo=dt.timezone.utc)
KEEP_STATUS = {"complete", "active.awarded", "active.qualification", "unsuccessful"}
SRC = "PROZORRO.BRONZE.BRONZE_RAW_TENDERS"
HERE = _Path(__file__).resolve().parent


def get(url: str, tries: int = 5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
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
    t0 = time.perf_counter()
    cur.execute(sql)
    if log is not None and name:
        log.setdefault("queries", []).append(
            {"step": name, "qid": cur.sfqid, "s": round(time.perf_counter() - t0, 1)})
    return cur


# ------------------------------------------------------------------------------ 1. sync
def put_copy(cur, docs: list[dict]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, f"feed_{int(time.time() * 1000)}.json.gz")
        with gzip.open(p, "wt", encoding="utf-8") as g:
            for d in docs:
                g.write(json.dumps(d, ensure_ascii=False) + "\n")
        cur.execute(f"PUT 'file://{p.replace(os.sep, '/')}' @%MC_FEED_TENDERS "
                    "AUTO_COMPRESS=FALSE OVERWRITE=TRUE")
    cur.execute(f"""COPY INTO {FEED} (ID, DATE_MODIFIED, DATA, FETCHED_AT)
        FROM (SELECT $1:id::STRING, TRY_TO_TIMESTAMP_NTZ($1:dateModified::STRING), $1,
                     CURRENT_TIMESTAMP()::TIMESTAMP_NTZ FROM @%MC_FEED_TENDERS)
        FILE_FORMAT = (TYPE = JSON) PURGE = TRUE""")


def sync(cur, state: dict, max_tenders: int, max_minutes: float, log: dict) -> None:
    cur.execute(f"""CREATE TABLE IF NOT EXISTS {FEED} (ID STRING, DATE_MODIFIED TIMESTAMP_NTZ,
                    DATA VARIANT, FETCHED_AT TIMESTAMP_NTZ)""")
    offset = state.get("offset") or str(START.timestamp())
    methods = set(LB.METHODS)
    t0, seen, fetched = time.perf_counter(), 0, 0
    with ThreadPoolExecutor(8) as ex:
        while fetched < max_tenders and (time.perf_counter() - t0) / 60 < max_minutes:
            page = get(f"{API}/tenders?offset={offset}&limit=1000"
                       "&opt_fields=status,procurementMethodType")
            items = page.get("data") or []
            if not items:
                break
            seen += len(items)
            want = [x["id"] for x in items
                    if x.get("procurementMethodType") in methods and x.get("status") in KEEP_STATUS]
            docs = [d for d in ex.map(lambda i: (get(f"{API}/tenders/{i}") or {}).get("data"), want) if d]
            if docs:
                put_copy(cur, docs)
            fetched += len(docs)
            offset = page["next_page"]["offset"]
            state.update(offset=offset, feed_reached=items[-1]["dateModified"])
            save_state(state)      # committed page: resume from here next time
    log.update(feed_items_seen=seen, tenders_loaded=fetched,
               feed_reached=state.get("feed_reached"), sync_s=round(time.perf_counter() - t0))


# --------------------------------------------------------------------------- 2. refresh
def from_feed(sql: str, since: str, upto: str) -> str:
    """The dated build's SQL, reading the newly fetched tenders instead of BRONZE."""
    src = (f"(SELECT DATA AS data FROM {FEED} WHERE FETCHED_AT > '{since}'::TIMESTAMP_NTZ "
           f"AND FETCHED_AT <= '{upto}'::TIMESTAMP_NTZ)")
    return sql.replace(SRC, src)


def refresh(cur, state: dict, log: dict) -> None:
    for live, base in LIVE:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {live} CLONE {base}")
    cur.execute(LB.VIEW_SQL.replace(LB.VIEW, LIVE_VIEW).replace(LB.TABLE, LIVE[0][0]))
    since = state.get("refreshed_through", "1970-01-01 00:00:00")
    upto, n = q(cur, f"SELECT MAX(FETCHED_AT)::STRING, COUNT(DISTINCT ID) FROM {FEED} "
                     f"WHERE FETCHED_AT > '{since}'::TIMESTAMP_NTZ").fetchone()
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
        cur.execute("BEGIN")
        q(cur, f"DELETE FROM {live} WHERE tid IN ({changed})", log, f"delete {live}")
        q(cur, f"INSERT INTO {live} SELECT * FROM {tmp}", log, f"insert {live}")
        cur.execute("COMMIT")
    state["refreshed_through"] = upto
    save_state(state)
    log["refreshed_tenders"] = int(n)


# ---------------------------------------------------------------------------- 3. owners
def owners_monthly(conn, cur, log: dict) -> None:
    cur.execute(f"CREATE VIEW IF NOT EXISTS {OWNERS_VIEW} AS SELECT * FROM {OWNERS_FIRST}")
    uo = BRONZE_EDR / "UO.zip"
    age = (time.time() - uo.stat().st_mtime) / 86400 if uo.exists() else 999
    log["edr_age_days"] = round(age)
    if age < 30:
        return
    py = _sys.executable
    for script, args in ((HERE.parent / "bronze" / "fetch_edr.py", ["--force"]),
                         (HERE.parent / "silver" / "parse_edr.py", []),
                         (HERE.parent / "silver" / "parse_owners.py", [])):
        rc = subprocess.call([py, str(script), *args])
        if rc:
            log["owners_error"] = f"{script.name} exited {rc}"
            return
    from load_to_dev import owners
    from snowflake.connector.pandas_tools import write_pandas
    table = f"MC_EDR_OWNERS_V{dt.date.today():%Y%m%d}"
    cur.execute(f"SHOW TABLES LIKE '{table}' IN SCHEMA PROZORRO.DEV")
    if not cur.fetchall():
        df = owners()
        df.columns = [c.upper() for c in df.columns]
        write_pandas(conn, df, table, database="PROZORRO", schema="DEV", auto_create_table=True)
    cur.execute(f"CREATE OR REPLACE VIEW {OWNERS_VIEW} AS SELECT * FROM PROZORRO.DEV.{table}")
    log["owners_table"] = table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--max-tenders", type=int, default=30000)
    ap.add_argument("--max-minutes", type=float, default=90)
    ap.add_argument("--skip-owners", action="store_true")
    a = ap.parse_args()

    state, log = load_state(), {"started": dt.datetime.now().isoformat(timespec="seconds")}
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_refresh_live")
    try:
        cur = conn.cursor()
        cur.execute("USE SCHEMA PROZORRO.DEV")
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark live refresh (feed -> DEV)'")
        sync(cur, state, a.max_tenders, a.max_minutes, log)
        refresh(cur, state, log)
        if not a.skip_owners:
            owners_monthly(conn, cur, log)
        log["status"] = "ok"
    except Exception as e:
        log["status"] = f"error: {type(e).__name__}: {str(e)[:300]}"
        raise
    finally:
        conn.close()
        log["finished"] = dt.datetime.now().isoformat(timespec="seconds")
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(log, ensure_ascii=False) + "\n")
        print(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
