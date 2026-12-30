# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Monthly sanction-forecast job (Windows Task Scheduler: \\Integrity\\Sanction forecast monthly).

Schedule (ops/register_monthly_task.ps1): days 5-12 of every month, hourly from 07:00 to 19:00, a missed start runs
when the computer is next on, a start while one runs is ignored. Every start is cheap until the month's work is done:
the first run that completes writes a monthly marker, and each later start that month exits at once. Each run is
one JSON line in data/logs/forecast_monthly.jsonl (no credentials ever: the Snowflake connection comes from
~/.snowflake/connections.toml through the connector).

  1  lock           one run at a time (data/state/forecast_monthly.lock; a lock older than 6 hours is stale)
  2  month done     exit 0 when data/state/forecast_monthly_done_<YYYY-MM>.json exists
  3  failure cap    after 6 failed scheduled runs in a month, stop with exit 1 (no runaway warehouse cost)
  4  prerequisites  defer (exit 3) while a Prozorro refresh holds its lock, so warehouse jobs never overlap, and while
                    the local feed state has not reached the first of the month; record the last result of the
                    Prozorro, AMCU and registry refresh jobs
  5  freshness      source dates (bids, contacts, officers, audits, AMCU register snapshot, company registry)
  6  score          the latest prediction date the live data support; skipped when that snapshot exists (snapshots
                    are immutable; a partial folder left by a crashed run is moved aside, never reused); up to 2
                    retries on network errors, 10 minutes apart
  7  classify       PROSPECTIVE only if the prediction date is on or after the model freeze and the snapshot was
                    generated within 31 days of it; otherwise RECONSTRUCTED as-of
  8  monitor        every snapshot window that has matured (window end + 60 days covered by a register snapshot)
  9  marker         written only when the snapshot for the first of this month exists; otherwise exit 3 (behind)

Exit 0 = done or nothing to do; 3 = deferred or behind (a later start retries); 1 = failure.
The scheduled task never passes --allow-concurrent-refresh or --test-dir (a test reads the registration script).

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
MAX_FAILURES = 6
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


def marker(month: str) -> _Path:
    return STATE / f"forecast_monthly_done_{month}.json"


def failures_this_month(month: str, runlog: _Path | None = None) -> int:
    """Failed SCHEDULED runs this month (manual and dry runs are not counted)."""
    n = 0
    try:
        lines = (runlog or RUNLOG).read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    for line in lines:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (str(r.get("started", ""))[:7] == month and str(r.get("status", "")).startswith("error")
                and not r.get("manual_overrides") and not r.get("dry_run")):
            n += 1
    return n


def feed_reached() -> dt.date | None:
    """How far the local Prozorro feed state says the live tables reach (None when there is no state file)."""
    try:
        s = json.loads((FEED / "state.json").read_text(encoding="utf-8"))
        return dt.datetime.fromisoformat(s["feed_reached"]).date()
    except (OSError, KeyError, ValueError):
        return None


def outcome(prediction_date: dt.date, today: dt.date) -> str:
    """'complete' when the snapshot is for the first of the current month; 'behind' when the data support only an
    earlier prediction date (the job retries later; nothing current-looking is produced from stale data)."""
    return "complete" if prediction_date >= today.replace(day=1) else "behind"


def prerequisites() -> dict:
    """The upstream jobs' last results, and whether one of them is running now."""
    busy = [p.name for p in FEED.glob("*.lock") if (time.time() - p.stat().st_mtime) < LOCK_STALE_H * 3600]
    out = {"refresh_running": busy, "feed_reached": str(feed_reached())}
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
    ap.add_argument("--test-dir", type=_Path, default=None,
                    help="manual testing only: write the snapshot here and leave the API files and monthly marker untouched")
    ap.add_argument("--allow-concurrent-refresh", action="store_true",
                    help="manual testing only: do not defer while a Prozorro refresh runs (never set in the scheduled task)")
    a = ap.parse_args()
    today = dt.date.today()
    month = f"{today:%Y-%m}"
    manual = [f for f, v in (("test_dir", a.test_dir), ("allow_concurrent_refresh", a.allow_concurrent_refresh)) if v]
    rec = {"started": dt.datetime.now().isoformat(timespec="seconds"), "dry_run": a.dry_run, "manual_overrides": manual}
    scheduled = not manual and not a.dry_run
    if not acquire():
        rec.update(status="skipped: another run holds the lock")
        _write(rec)
        return 0
    rc = 0
    try:
        if scheduled and marker(month).exists():
            rec["status"] = f"skipped: {month} complete ({marker(month).name})"
            return 0
        if scheduled and failures_this_month(month) >= MAX_FAILURES:
            rec["status"] = f"halted: {MAX_FAILURES} failed scheduled runs in {month}; fix the cause in the run log, then run the job by hand"
            return 1
        import prospective as PR
        rec["prerequisites"] = pre = prerequisites()
        if pre["refresh_running"] and not (a.dry_run or a.allow_concurrent_refresh):
            rec["status"] = "deferred: a Prozorro refresh holds its lock (no overlapping warehouse jobs); a later start retries"
            return 3
        fr_local = feed_reached()
        if scheduled and fr_local is not None and fr_local < today.replace(day=1):
            rec["status"] = f"deferred: the Prozorro feed reaches {fr_local}, before the first of {month}; a later start retries"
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
        snaps_dir = a.test_dir or SNAPS
        snap = snaps_dir / str(pred.date())
        if a.dry_run:
            rec["status"] = "dry run: snapshot " + ("exists" if (snap / "manifest.json").exists() else "would be written")
            return 0
        if (snap / "manifest.json").exists():
            rec["score"] = {"status": "exists", "snapshot": str(snap)}
        else:
            for attempt in range(3):
                try:
                    rec["score"] = PR.score(snaps_dir=snaps_dir, write_api=a.test_dir is None)
                    break
                except NET_ERRORS as e:
                    rec.setdefault("retries", []).append(f"{type(e).__name__}: {str(e)[:120]}")
                    if attempt == 2:
                        raise
                    time.sleep(600)
            man = snap / "manifest.json"
            if man.exists():
                m = json.loads(man.read_text(encoding="utf-8"))
                cls = classify(m["prediction_date"], m.get("generated_at") or rec["started"], frozen["frozen_on"])
                (snap / "classification.json").write_text(json.dumps({**cls, "generated_at": m.get("generated_at")}, indent=1), encoding="utf-8")
                rec["classification"] = cls
        mon = PR.monitor(snaps_dir)
        rec["monitor"] = {d: {h: v.get("state") for h, v in r.items()} for d, r in mon.items()}
        state = outcome(pred.date(), today)
        if state == "complete":
            rec["status"] = "ok"
            if scheduled:
                marker(month).write_text(json.dumps({"month": month, "prediction_date": str(pred.date()), "snapshot": str(snap),
                                                     "finished": dt.datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
        else:
            rec["status"] = (f"behind: the live data support prediction date {pred.date()}, not the first of {month}; "
                             "its snapshot is kept as an as-of forecast and a later start retries")
            rc = 3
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
