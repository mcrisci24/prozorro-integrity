# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Scheduled wrapper for the B1 v3 prospective test (Windows tasks under \\Integrity\\).

    py -3.12 analysis/studies/14_bid_intelligence/prospective_job.py daily    snapshot, once per successful feed refresh
    py -3.12 analysis/studies/14_bid_intelligence/prospective_job.py weekly   outcomes, then the monitoring report

daily runs only after today's Prozorro feed refresh finished with status ok and no refresh is in progress; otherwise
it defers (exit 3) and a later trigger tries again. A refresh is consumed once: a repeated run is a no-op, a missed
run is caught up by the next one (the snapshot covers every deadline since the freeze and saves each bid once, so
nothing already saved is rewritten). Alerts go to alerts.jsonl when a procedure group has no eligible bids in
ZERO_RUNS consecutive snapshots. The first snapshot with eligible bids writes first_batch.json. This job never
writes current.json and checks that it is unchanged.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prospective_bid as P  # noqa: E402

RUN = "bid_v3_20261201_112946_v31"           # the frozen B1 v3.1 bundle
REPO = HERE.parents[2]
FEED_STATE = REPO / "data" / "bronze" / "prozorro_feed"
ZERO_RUNS = 2                                 # consecutive snapshots with no eligible bids before an alert
GRACE_H = 24                                  # snapshots covering less than this since the freeze are not judged
LOCK_STALE_H = 6
DEFERRED, ALREADY, FAILED = 3, 0, 1
CURRENT = P.FV.MODEL_ROOT / "current.json"


def say(msg: str):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}", flush=True)


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def last_feed_refresh(log_path: Path = FEED_STATE / "refresh_log.jsonl") -> dict | None:
    if not log_path.exists():
        return None
    entries = [json.loads(x) for x in log_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    feed = [e for e in entries if e.get("mode") == "feed"]
    return feed[-1] if feed else None


def feed_ready(today: dt.date, refresh: dict | None, lock_present: bool) -> tuple[bool, str]:
    if lock_present:
        return False, "feed refresh in progress (refresh.lock present)"
    if refresh is None:
        return False, "no feed refresh logged"
    if refresh.get("started", "")[:10] != today.isoformat():
        return False, f"no feed refresh today yet (last started {refresh.get('started')})"
    if refresh.get("status") != "ok":
        return False, f"today's feed refresh status is {refresh.get('status')!r}"
    return True, f"feed refresh ok, finished {refresh.get('finished')}"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def append_jsonl(path: Path, entry: dict):
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")


def consumed(job_log: list[dict], refresh_finished: str) -> bool:
    return any(e.get("job") == "daily" and e.get("result") == "ok" and e.get("refresh_finished") == refresh_finished
               for e in job_log)


def zero_alerts(snap_ledger: list[dict], runs: int = ZERO_RUNS, grace_h: float = GRACE_H) -> list[dict]:
    """Groups whose last `runs` judged snapshots all had zero eligible bids."""
    judged = [e for e in snap_ledger if "groups" in e and
              (dt.datetime.fromisoformat(e["through_kyiv"]) - dt.datetime.fromisoformat(e["frozen_kyiv"])).total_seconds() >= grace_h * 3600]
    out = []
    if len(judged) < runs:
        return out
    tail = judged[-runs:]
    for g in ("price quotations", "auctions"):
        if all(e["groups"].get(g, {}).get("eligible_scored_and_undecided", 0) == 0 for e in tail):
            out.append({"group": g, "snapshots": [e["snapshot"] for e in tail],
                        "pre_deadline_verified": [e["groups"].get(g, {}).get("pre_deadline_verified", 0) for e in tail],
                        "window_bids_last": tail[-1]["groups"].get(g, {}).get("window_window_bids"),
                        "missed_feed_too_late_last": tail[-1]["groups"].get(g, {}).get("missed_feed_too_late_decided_when_first_seen")})
    return out


class Lock:
    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        if self.path.exists() and time.time() - self.path.stat().st_mtime < LOCK_STALE_H * 3600:
            raise RuntimeError(f"another prospective job holds {self.path}")
        self.path.unlink(missing_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def first_batch(out: Path, entry: dict):
    """Once: the first snapshot with eligible bids, by procedure group."""
    path = out / "first_batch.json"
    if path.exists() or not entry.get("file"):
        return
    import pandas as pd
    d = pd.read_parquet(out / entry["file"])
    rep = {"snapshot": entry["snapshot"], "file": entry["file"], "frozen_bundle": entry["frozen_bundle"],
           "bundle_sha256": d["bundle_sha256"].iloc[0],
           "note": ("timing as saved; post_deadline_pre_decision is provisional until the weekly join checks each lot's "
                    "decision timestamp (B1 v3.2 section 11). Nothing here counts toward release."), "groups": {}}
    for g, sel in P.GROUPS.items():
        stage = "final" if g == "price quotations" else "initial"
        s = d[sel(d)]
        e = s[s[f"p_{stage}"].notna()]
        x = dict(entry["groups"].get(g, {}))
        x["scored_before_deadline_verified"] = int((e["timing_at_scoring"] == P.TIMING[0]).sum())
        x["scored_by_timing"] = {k: int((e["timing_at_scoring"] == k).sum()) for k in P.TIMING}
        for col in ("predicted_at_utc", "inputs_first_available_utc", "price_first_available_utc", "deadline_utc"):
            v = e[col].dropna()
            x[col] = {"min": str(v.min()), "median": str(v.sort_values().iloc[len(v) // 2]), "max": str(v.max())} if len(v) else None
        x["examples"] = e.sort_values("deadline_utc").head(5)[["tid", "lot_id", "bid_id", "deadline_utc", "price_first_available_utc",
                                                               "predicted_at_utc", "timing_at_scoring", f"p_{stage}",
                                                               "frozen_bundle"]].astype(str).to_dict("records")
        rep["groups"][g] = x
    path.write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    say(f"first batch with eligible bids -> {path}")


def daily(out: Path, job_path: Path) -> int:
    today = dt.date.today()
    refresh = last_feed_refresh()
    ok, why = feed_ready(today, refresh, (FEED_STATE / "refresh.lock").exists())
    if not ok:
        say(f"deferred: {why}")
        append_jsonl(job_path, {"job": "daily", "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "deferred", "reason": why})
        return DEFERRED
    if consumed(read_jsonl(job_path), refresh["finished"]):
        say(f"already done for the refresh that finished {refresh['finished']}: nothing to do")
        return ALREADY
    say(f"{why}; scoring")
    entry = P.snapshot(RUN)
    append_jsonl(job_path, {"job": "daily", "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "ok",
                            "refresh_finished": refresh["finished"], "snapshot": entry["snapshot"], "file": entry["file"],
                            "groups": {g: {k: v for k, v in x.items() if k in ("new_bids", "eligible_scored_and_undecided",
                                       "pre_deadline_verified", "scored_by_timing",
                                       "missed_feed_too_late_decided_when_first_seen", "window_no_final_price",
                                       "window_final_price_out_of_range", "window_no_initial_price")} for g, x in entry["groups"].items()}})
    for g, x in entry["groups"].items():
        t = x.get("scored_by_timing", {})
        say(f"  {g}: {x.get('new_bids', 0)} new; scored before the deadline (verified) {x.get('pre_deadline_verified', 0)}, "
            f"after the deadline while undecided {t.get('post_deadline_pre_decision', 0)}, "
            f"after a decision or uncertain {t.get('after_decision_or_uncertain', 0)}; "
            f"{x.get('eligible_scored_and_undecided', 0)} eligible, "
            f"{x.get('missed_feed_too_late_decided_when_first_seen', 0)} missed (feed too late); window so far: "
            f"{x.get('window_window_bids', 0)} bids, {x.get('window_no_final_price', 0)} without a final price, "
            f"{x.get('window_final_price_out_of_range', 0)} out of range, {x.get('window_no_initial_price', 0)} without an initial price")
    if any(x.get("eligible_scored_and_undecided", 0) for x in entry["groups"].values()):
        first_batch(out, entry)
    for a in zero_alerts(read_jsonl(out / "ledger.jsonl")):
        a["at"] = dt.datetime.now().isoformat(timespec="seconds")
        append_jsonl(out / "alerts.jsonl", a)
        say(f"ALERT: {a['group']} had no eligible bids in snapshots {', '.join(a['snapshots'])} "
            f"(scored before the deadline: {', '.join(str(n) for n in a['pre_deadline_verified'])})")
    return 0


def weekly(out: Path, job_path: Path) -> int:
    if (FEED_STATE / "refresh.lock").exists():
        say("deferred: feed refresh in progress")
        append_jsonl(job_path, {"job": "weekly", "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "deferred"})
        return DEFERRED
    week = dt.date.today().isocalendar()[:2]
    if any(e.get("job") == "weekly" and e.get("result") in ("ok", "no predictions") and
           dt.datetime.fromisoformat(e["at"]).date().isocalendar()[:2] == week for e in read_jsonl(job_path)):
        say("already done this week: nothing to do")
        return ALREADY
    if not list(out.glob("snap_*.parquet")):
        say("no predictions saved yet: nothing to join")
        append_jsonl(job_path, {"job": "weekly", "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "no predictions"})
        return 0
    P.outcomes(RUN)
    P.report(RUN)
    append_jsonl(job_path, {"job": "weekly", "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "ok"})
    return 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("daily", "weekly"):
        print(__doc__)
        return 2
    out = P.ROOT / RUN
    out.mkdir(parents=True, exist_ok=True)
    job_path = out / "job_log.jsonl"
    before = sha(CURRENT)
    try:
        with Lock(out / "job.lock"):
            code = (daily if mode == "daily" else weekly)(out, job_path)
    except (Exception, SystemExit) as e:  # noqa: BLE001  logged, then the task shows a failure
        say(f"FAILED: {type(e).__name__}: {e}")
        traceback.print_exc()
        append_jsonl(job_path, {"job": mode, "at": dt.datetime.now().isoformat(timespec="seconds"), "result": "failed",
                                "error": f"{type(e).__name__}: {e}"})
        code = FAILED
    if sha(CURRENT) != before:
        say("FAILED: current.json changed during the job")
        return FAILED
    return code


if __name__ == "__main__":
    sys.exit(main())
