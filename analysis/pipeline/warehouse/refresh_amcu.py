# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Weekly: fetch new AMCU register snapshots, rebuild the register, and load it to DEV.

AMCU publishes its bid-rigging register as a rolling three-year window, one weekly snapshot
at a time on data.gov.ua (dataset 1b98d102-0b52-44ba-882f-5f6a559ff81c). The full history
only exists as the union of every snapshot, so this keeps collecting them.

  1. LIST. Ask the data.gov.ua API for the dataset's resources and write the URL list
     fetch_amcu reads (scratch/amcu_resources.json).
  2. FETCH. fetch_amcu downloads only the snapshots not already in the manifest.
  3. REBUILD, only when a new snapshot arrived (or --force): parse_amcu (union and dedupe,
     data/silver/amcu_decisions.csv), then classify_court (court outcomes,
     data/silver/amcu_decisions_court.csv).
  4. LOAD. The register goes in as PROZORRO.DEV.MC_AMCU_DECISIONS_V<newest snapshot date>,
     a new table, never an overwrite of an older one. MC_V_AMCU_DECISIONS_LATEST is pointed
     at it, and MC_V_AMCU_FIRMS (dev_views.sql) reads that view, so the console and the
     platform see the new register without a code change.

Every statement is logged with its query ID and seconds, one JSON line per run, in
data/bronze/amcu/refresh_log.jsonl. A lock file stops two runs overlapping.

    py -3.12 analysis/run.py refresh_amcu            what the weekly task runs
    py -3.12 analysis/run.py refresh_amcu --force    rebuild and load even with no new snapshot
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import BRONZE_AMCU, SCRATCH, SILVER  # noqa: E402

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import urllib.request  # noqa: E402

import snowflake.connector  # noqa: E402

from refresh_live import acquire_lock, q  # noqa: E402

DATASET = "1b98d102-0b52-44ba-882f-5f6a559ff81c"
API = f"https://data.gov.ua/api/3/action/package_show?id={DATASET}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"     # data.gov.ua refuses urllib's default
MANIFEST = BRONZE_AMCU / "manifest.json"
RESOURCES = SCRATCH / "amcu_resources.json"
LOG = BRONZE_AMCU / "refresh_log.jsonl"
LOCK = BRONZE_AMCU / "refresh.lock"
LATEST = "PROZORRO.DEV.MC_V_AMCU_DECISIONS_LATEST"
FIRST = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
HERE = _Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEPS = (HERE.parent / "bronze" / "fetch_amcu.py", HERE.parent / "silver" / "parse_amcu.py",
         ROOT / "studies" / "1_paper_audit" / "classify_court.py")


def list_resources() -> int:
    req = urllib.request.Request(API, headers={"User-Agent": UA, "Accept": "application/json"})
    meta = json.load(urllib.request.urlopen(req, timeout=60))["result"]
    res = [{"url": r["url"], "name": r.get("name"), "created": r.get("created")}
           for r in meta["resources"] if (r.get("url") or "").lower().endswith((".xls", ".xlsx"))]
    res.sort(key=lambda r: r.get("created") or "")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    RESOURCES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(res)


def snapshots() -> tuple[int, dt.date | None]:
    """How many snapshots are on disk, and the newest 'as of' date in their names."""
    man = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    ok = [v for v in man.values() if v.get("status") == "ok"]
    ds = [dt.datetime.strptime(m.group(1), "%d.%m.%Y").date() for v in ok
          if (m := re.search(r"(\d{2}\.\d{2}\.\d{4})", v.get("name") or ""))]
    return len(ok), (max(ds) if ds else None)


def run_step(path: _Path, log: dict) -> None:
    t0 = time.perf_counter()
    rc = subprocess.call([_sys.executable, str(path)], cwd=ROOT.parent)
    log.setdefault("steps", []).append({"step": path.name, "rc": rc, "s": round(time.perf_counter() - t0)})
    if rc:
        raise RuntimeError(f"{path.name} exited {rc}")


def firms_view_sql() -> str:
    """The MC_V_AMCU_FIRMS statement from dev_views.sql, so the definition lives in one place."""
    sql = (HERE / "dev_views.sql").read_text(encoding="utf-8")
    m = re.search(r"CREATE OR REPLACE VIEW DEV\.MC_V_AMCU_FIRMS AS.*?;", sql, flags=re.S)
    if not m:
        raise RuntimeError("MC_V_AMCU_FIRMS not found in dev_views.sql")
    return m.group(0).rstrip(";")


def load(cur, conn, stamp: str, log: dict) -> str:
    from load_to_dev import csv
    from snowflake.connector.pandas_tools import write_pandas
    table = f"MC_AMCU_DECISIONS_V{stamp}"
    if not q(cur, f"SHOW TABLES LIKE '{table}' IN SCHEMA PROZORRO.DEV", log, f"exists {table}").fetchall():
        t0 = time.perf_counter()
        df = csv(SILVER / "amcu_decisions_court.csv")
        df.columns = [c.upper() for c in df.columns]
        _, _, nrows, _ = write_pandas(conn, df, table, database="PROZORRO", schema="DEV",
                                      auto_create_table=True, quote_identifiers=False)
        log["loaded"] = {"table": table, "rows": int(nrows), "s": round(time.perf_counter() - t0)}
    q(cur, f"CREATE OR REPLACE VIEW {LATEST} AS SELECT * FROM PROZORRO.DEV.{table}", log, f"repoint {LATEST}")
    q(cur, firms_view_sql(), log, "view MC_V_AMCU_FIRMS")
    return table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true", help="rebuild and load even with no new snapshot")
    ap.add_argument("--views-only", action="store_true", help="create the LATEST view and repoint MC_V_AMCU_FIRMS only")
    a = ap.parse_args()
    if not acquire_lock(LOCK):
        print(f"another AMCU refresh is running ({LOCK} exists); nothing done", flush=True)
        return
    log, conn = {"started": dt.datetime.now().isoformat(timespec="seconds")}, None
    try:
        conn = snowflake.connector.connect(connection_name="prozorro", application="mark_refresh_amcu",
                                           database="PROZORRO", schema="DEV")
        cur = conn.cursor()
        q(cur, "ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800", log, "timeout 1800 s")
        q(cur, "ALTER SESSION SET QUERY_TAG = 'mark AMCU refresh'", log, "query tag")
        q(cur, f"CREATE VIEW IF NOT EXISTS {LATEST} AS SELECT * FROM {FIRST}", log, f"ensure {LATEST}")
        if a.views_only:
            q(cur, firms_view_sql(), log, "view MC_V_AMCU_FIRMS")
        else:
            n_before, _ = snapshots()
            log["resources_listed"] = list_resources()
            run_step(STEPS[0], log)
            n_after, newest = snapshots()
            log.update(new_snapshots=n_after - n_before, newest_snapshot=str(newest))
            if n_after > n_before or a.force:
                for step in STEPS[1:]:
                    run_step(step, log)
                log["table"] = load(cur, conn, f"{newest:%Y%m%d}", log)
            else:
                log["note"] = "no new snapshot"
        log["status"] = "ok"
    except Exception as e:
        log["status"] = f"error: {type(e).__name__}: {str(e)[:300]}"
        raise
    finally:
        if conn is not None:
            conn.close()
        LOCK.unlink(missing_ok=True)
        log["finished"] = dt.datetime.now().isoformat(timespec="seconds")
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(log, ensure_ascii=False) + "\n")
        print(json.dumps({k: v for k, v in log.items() if k != "queries"}, ensure_ascii=False, indent=1))
        print(f"{len(log.get('queries', []))} statements logged to {LOG}", flush=True)


if __name__ == "__main__":
    main()
