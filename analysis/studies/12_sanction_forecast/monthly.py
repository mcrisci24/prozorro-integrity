# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Monthly sanction-forecast job (Windows Task Scheduler: \\Integrity\\Sanction forecast monthly).

Order of work, each step logged to data/logs/forecast_monthly.jsonl (one JSON line per run; no credentials ever:
the Snowflake connection comes from ~/.snowflake/connections.toml through the connector):

  1  lock           one run at a time (data/state/forecast_monthly.lock; a lock older than 6 hours is stale)
  2  prerequisites  defer (exit 0) while the Prozorro refresh or the catch-up holds its lock, so warehouse jobs never
                    overlap; record the last result of the Prozorro, AMCU and registry refresh jobs
  3  freshness      source dates (bids, contacts, officers, audits, AMCU register snapshot, company registry)
  4  score          the latest prediction date the live data support; skipped when that snapshot exists (idempotent);
                    up to 2 retries on network errors, 10 minutes apart
  5  classify       a snapshot is PROSPECTIVE only if its prediction date is on or after the model freeze and it was
                    generated within 31 days of that date; otherwise it is a RECONSTRUCTED as-of forecast
  6  monitor        every snapshot window that has matured (window end + 60 days covered by a register snapshot)

Exit 0 on success or skip; 3 when deferred (the task's restart-on-failure setting retries hourly, up to 12 times);
1 after a failure.

    py -3.12 analysis/studies/12_sanction_forecast/monthly.py [--dry-run]
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import http.client  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import socket  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402

REPO = _Path(__file__).resolve().parents[3]
STATE = REPO / "data" / "state"
LOCK = STATE / "forecast_monthly.lock"
RUNLOG = REPO / "data" / "logs" / "forecast_monthly.jsonl"
FEED = REPO / "data" / "bronze" / "prozorro_feed"
SNAPS = GOLD / "forecast" / "prospective"
LOCK_STALE_H = 6
PROSPECTIVE_DAYS = 31
NET_ERRORS = (OSError, socket.timeout, http.client.HTTPException)


def last_json_line(path: _Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
    except (OSError, IndexError, json.JSONDecodeError):
        return None


def acquire() -> bool:
    STATE.mkdir(parents=True, exist_ok=True)
    if LOCK.exists() and (time.time() - LOCK.stat().st_mtime) < LOCK_STALE_H * 3600:
        return False
    LOCK.write_text(json.dumps({"pid": os.getpid(), "started": dt.datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
    return True


def prerequisites() -> dict:
    """The upstream jobs' last results, and whether one of them is running now."""
    busy = [p.name for p in FEED.glob("*.lock") if (time.time() - p.stat().st_mtime) < LOCK_STALE_H * 3600]
    out = {"refresh_running": busy}
    for name, path in (("prozorro", FEED / "refresh_log.jsonl"), ("amcu", REPO / "data" / "bronze" / "amcu" / "refresh_log.jsonl"),
                       ("registry", REPO / "data" / "bronze" / "edr" / "refresh_log.jsonl")):
        r = last_json_line(path) or {}
        st = str(r.get("status") or r.get("error") or "unknown")
        out[name] = {"started": r.get("started"), "ok": st.startswith("ok") and not r.get("stopped_early"), "status": st[:160]}
    return out


def classify(prediction_date: str, generated_at: str, frozen_on: str) -> dict:
    p, g, f = dt.date.fromisoformat(prediction_date), dt.datetime.fromisoformat(generated_at).date(), dt.date.fromisoformat(frozen_on)
    prospective = p >= f and (g - p).days <= PROSPECTIVE_DAYS
    return {"class": "prospective" if prospective else "reconstructed as-of",
            "rule": f"prospective = prediction date on or after the model freeze ({f}) and generated within {PROSPECTIVE_DAYS} days of it",
            "days_after_origin": (g - p).days}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="check prerequisites and freshness only; write nothing")
    ap.add_argument("--allow-concurrent-refresh", action="store_true",
                    help="manual testing only: do not defer while a Prozorro refresh runs (never set in the scheduled task)")
    a = ap.parse_args()
    rec = {"started": dt.datetime.now().isoformat(timespec="seconds"), "dry_run": a.dry_run}
    rc = 0
    if not acquire():
        rec.update(status="skipped: another run holds the lock")
        _write(rec)
        return 0
    try:
        import prospective as PR
        rec["prerequisites"] = prerequisites()
        if rec["prerequisites"]["refresh_running"] and not (a.dry_run or a.allow_concurrent_refresh):
            rec["status"] = "deferred: a Prozorro refresh holds its lock; the task retries hourly (no overlapping warehouse jobs)"
            return 3
        frozen = json.loads((GOLD / "forecast" / "frozen_config.json").read_text(encoding="utf-8"))
        rec["model"] = {"experiment": frozen["experiment"], "frozen_on": frozen["frozen_on"], "code_commit": frozen["code_commit"]}
        conn = PR.connect()
        try:
            fr = PR.freshness(conn.cursor())
        finally:
            conn.close()
        pred = PR.prediction_date(fr)
        rec["freshness"], rec["prediction_date"] = fr, str(pred.date())
        snap = SNAPS / str(pred.date())
        if a.dry_run:
            rec["status"] = "dry run: snapshot " + ("exists" if (snap / "manifest.json").exists() else "would be written")
            return 0
        if (snap / "manifest.json").exists():
            rec["score"] = {"status": "exists", "snapshot": str(snap)}
        else:
            for attempt in range(3):
                try:
                    rec["score"] = PR.score()
                    break
                except NET_ERRORS as e:
                    rec.setdefault("retries", []).append(f"{type(e).__name__}: {str(e)[:120]}")
                    if attempt == 2:
                        raise
                    time.sleep(600)
            man = snap / "manifest.json"
            if man.exists():
                m = json.loads(man.read_text(encoding="utf-8"))
                cls = classify(m["prediction_date"], dt.datetime.now().isoformat(timespec="seconds"), frozen["frozen_on"])
                (snap / "classification.json").write_text(json.dumps({**cls, "generated_at": rec["started"]}, indent=1), encoding="utf-8")
                rec["classification"] = cls
        mon = PR.monitor()
        rec["monitor"] = {d: {h: v.get("state") for h, v in r.items()} for d, r in mon.items()}
        rec["status"] = "ok"
    except Exception as e:  # noqa: BLE001 - recorded, then the task reports failure
        rec["status"] = f"error: {type(e).__name__}: {str(e)[:300]}"
        rec["trace"] = traceback.format_exc()[-1500:]
        rc = 1
    finally:
        rec["finished"] = dt.datetime.now().isoformat(timespec="seconds")
        _write(rec)
        LOCK.unlink(missing_ok=True)
    return rc


def _write(rec: dict) -> None:
    RUNLOG.parent.mkdir(parents=True, exist_ok=True)
    with RUNLOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in rec.items() if k != "trace"}, default=str, ensure_ascii=False)[:2000])


if __name__ == "__main__":
    raise SystemExit(main())
