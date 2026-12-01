# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""B1 v3 sections 5-7: prospective scoring of the frozen bid model, outcome join, and the decision report.

    py -3.12 analysis/run.py prospective_bid snapshot --run <frozen v3 run>   daily, after the 03:00 feed refresh
    py -3.12 analysis/run.py prospective_bid outcomes --run <run>             joins awards and cancellations
    py -3.12 analysis/run.py prospective_bid report   --run <run>             monitoring before 2027-04-01; decision after

snapshot: parses the feed tenders fetched since the V20261130C bids table was built into a dated incremental table,
builds point-in-time features (history public before each deadline, the training definitions) for bids with
deadlines after the freeze timestamp, scores them with the frozen bundle after checking every file against
freeze_manifest.json, and saves each prediction with its inputs, the bundle hashes, the snapshot time and whether the
lot was still undecided (only those count). A bid is saved once. Everything goes to
data/gold/bid/prospective/<run>/. This script never writes current.json; promotion is a separate manual step.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ["BID_DATASET_VERSION"] = "V20261130C"
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import bid_eval as V  # noqa: E402
import build_bid_dataset_v2 as B  # noqa: E402
import fit_validate as FV  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import model as M  # noqa: E402

BIDS_C = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130C"   # explicit: never depend on which builder version was imported first
KYIV = ZoneInfo("Europe/Kyiv")             # Prozorro timestamps are stored as Kyiv wall-clock time
WINDOW_END = "2027-02-01"                   # deadlines on or before 2027-01-31
DECISION_DATE = dt.date(2027, 4, 1)
MIN_RESOLVED_SHARE, MIN_BIDS, MIN_LOTS, MIN_SLICE = 0.95, 20_000, 6_000, 1_000
SCOPE = {"final": lambda d: d["method"] == "priceQuotation", "initial": lambda d: d["method"].isin(F.AUCTION_METHODS)}
ROOT = FV.GOLD / "bid" / "prospective"


def verify_freeze(run_dir: Path) -> dict:
    man = json.loads((run_dir / "freeze_manifest.json").read_text(encoding="utf-8"))
    for name, h in man["files_sha256"].items():
        if hashlib.sha256((run_dir / name).read_bytes()).hexdigest() != h:
            raise SystemExit(f"{name} changed after the freeze: refusing to score")
    return man


def feed_bids_sql(table: str, fetched_after: str) -> str:
    """The bids query on feed tenders fetched after a timestamp (no BRONZE scan), as CREATE TABLE."""
    q = B.bids_select("")
    head, rest = q.split("raw AS (", 1)
    assert "src AS (" in head
    src = f"WITH src AS (SELECT DATA AS d FROM PROZORRO.DEV.MC_FEED_TENDERS WHERE FETCHED_AT > '{fetched_after}'::TIMESTAMP_NTZ),\n"
    return f"CREATE TABLE IF NOT EXISTS {table} AS\n" + src + "raw AS (" + rest


def union_source(inc: str) -> str:
    return f"(SELECT * FROM {BIDS_C} WHERE tid NOT IN (SELECT tid FROM {inc}) UNION ALL SELECT * FROM {inc})"


def connect():
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    con.cursor().execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    return con


def run_q(cur, log, step, sql, fetch=False):
    t0 = time.time()
    cur.execute(sql)
    rows = cur.fetchall() if fetch else None
    log.append({"step": step, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1)})
    return rows


def build_incremental(cur, log, stamp: str) -> str:
    created = run_q(cur, log, "bids table built", f"""SELECT created FROM PROZORRO.INFORMATION_SCHEMA.TABLES
                    WHERE table_schema = 'DEV' AND table_name = '{BIDS_C.split('.')[-1]}'""", fetch=True)[0][0]
    inc = f"PROZORRO.DEV.MC_BIDV2_BIDS_INC_{stamp}"
    run_q(cur, log, "incremental bids", feed_bids_sql(inc, str(created)[:19]))
    return inc


def snapshot(run: str):
    run_dir = FV.MODEL_ROOT / run
    man = verify_freeze(run_dir)
    out = ROOT / run
    out.mkdir(parents=True, exist_ok=True)
    frozen_kyiv = pd.Timestamp(man["frozen_at_utc"]).tz_convert(KYIV).tz_localize(None)
    now_kyiv = pd.Timestamp.now(tz=KYIV).tz_localize(None)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M")
    con, log = connect(), []
    cur = con.cursor()
    inc = build_incremental(cur, log, stamp)
    pit_table = f"PROZORRO.DEV.MC_BIDV2_PIT_PROSP_{stamp}"
    _, sql = B.pit_sql("actual", str(frozen_kyiv)[:19], str(min(now_kyiv, pd.Timestamp(WINDOW_END)))[:19], pit_table)
    sql = sql.replace(B.BIDS, union_source(inc))
    run_q(cur, log, "point-in-time targets", sql)
    cur.execute(f"SELECT {B.PIT_COLUMNS} FROM {pit_table}")
    df = cur.fetch_pandas_all()
    log.append({"step": "pull", "qid": cur.sfqid, "rows": len(df)})
    con.close()
    df.columns = [c.lower() for c in df.columns]
    seen = set()
    for f in out.glob("snap_*.parquet"):
        seen |= set(pd.read_parquet(f, columns=["tid", "lot_id", "bid_id"]).itertuples(index=False, name=None))
    for c in ("tid", "lot_id", "bid_id", "edrpou", "buyer_id", "method", "cpv2", "region", "buyer_kind"):
        df[c] = df[c].astype(str)
    if len(df):
        df = df[~pd.Series(list(zip(df["tid"], df["lot_id"], df["bid_id"])), index=df.index).isin(seen)]
        lot_rej = df.groupby(["tid", "lot_id"])["rejected"].transform("max")
        df["prospective"] = ((df["outcome_pending"] == 1) & (lot_rej == 0)).astype(int)   # undecided when first seen
        for stage in ("final", "initial"):
            primary, _ = M.load_run(run_dir, stage)
            col = F.price_column(stage)
            ok = SCOPE[stage](df) & df[col].notna() & (df[col] > 0.05) & (df[col] <= 1.2)
            m1 = json.loads((run_dir / f"{stage}_baseline_M1.json").read_text(encoding="utf-8"))
            df[f"p_{stage}"], df[f"p_base_{stage}"] = np.nan, np.nan
            if ok.any():
                df.loc[ok, f"p_{stage}"] = M.predict(primary, df[ok])
                df.loc[ok, f"p_base_{stage}"] = M.predict(m1, df[ok])
        df["snapshot_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        df["bundle_sha256"] = json.dumps(man["files_sha256"], sort_keys=True)
        df.to_parquet(out / f"snap_{stamp}.parquet", index=False)
    entry = {"snapshot": stamp, "frozen_kyiv": str(frozen_kyiv), "through_kyiv": str(now_kyiv), "incremental": inc,
             "pit_table": pit_table, "new_bids": int(len(df)), "prospective_bids": int(df["prospective"].sum()) if len(df) else 0,
             "queries": log}
    with (out / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    FV.say(json.dumps({k: v for k, v in entry.items() if k != "queries"}))


def outcomes(run: str):
    out = ROOT / run
    snaps = sorted(out.glob("snap_*.parquet"))
    if not snaps:
        raise SystemExit("no predictions saved yet")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M")
    con, log = connect(), []
    cur = con.cursor()
    inc = build_incremental(cur, log, stamp)
    rows = run_q(cur, log, "current outcomes", f"""
        SELECT tid, lot_id, bid_id, won, rejected, lot_awarded, tender_status, lot_status,
               IFF(lot_awarded = 0 AND tender_status LIKE 'active%' AND COALESCE(lot_status, 'active') = 'active', 0, 1) AS resolved
        FROM {union_source(inc)}
        WHERE deadline >= (SELECT MIN(deadline) FROM {inc})""", fetch=True)
    con.close()
    o = pd.DataFrame(rows, columns=["tid", "lot_id", "bid_id", "won", "rejected", "lot_awarded", "tender_status", "lot_status", "resolved"])
    o["checked_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
    o.to_parquet(out / f"outcomes_{stamp}.parquet", index=False)
    FV.say(f"outcomes for {len(o):,} bids ({int(o['resolved'].sum()):,} resolved) -> outcomes_{stamp}.parquet")


def report(run: str):
    out = ROOT / run
    preds = pd.concat([pd.read_parquet(f) for f in sorted(out.glob("snap_*.parquet"))], ignore_index=True)
    oc = pd.read_parquet(sorted(out.glob("outcomes_*.parquet"))[-1])
    d = preds.drop(columns=["won", "rejected", "lot_awarded"], errors="ignore").merge(
        oc[["tid", "lot_id", "bid_id", "won", "resolved"]], on=["tid", "lot_id", "bid_id"], how="left")
    d = d[d["prospective"] == 1]
    d["resolved"] = d["resolved"].fillna(0).astype(int)
    d["lot"] = pd.factorize(d["tid"] + "|" + d["lot_id"])[0]
    today = dt.date.today()
    rep = {"run": run, "date": str(today), "decision_date": str(DECISION_DATE),
           "status": "decision" if today >= DECISION_DATE else "monitoring only: nothing can be released before the decision date"}
    for stage in ("final", "initial"):
        s = d[d[f"p_{stage}"].notna()]
        lots = s.groupby("lot")["resolved"].min()
        r = s[s["resolved"] == 1].copy()
        r["eval_cheapest"] = r[f"eval_cheapest_{stage}"]
        enough = bool(len(lots) and lots.mean() >= MIN_RESOLVED_SHARE and len(r) >= MIN_BIDS and r["lot"].nunique() >= MIN_LOTS)
        x = {"bids": int(len(s)), "lots": int(len(lots)), "resolved_lot_share": float(lots.mean()) if len(lots) else None,
             "resolved_bids": int(len(r)), "resolved_lots": int(r["lot"].nunique()), "enough_evidence": enough}
        if len(r) >= 1000:
            x["gates"] = V.gates_v3(r, r[f"p_{stage}"].to_numpy(), float(r["won"].mean()), baseline_p=r[f"p_base_{stage}"].to_numpy())
        rep[stage] = x
    path = out / f"report_{today:%Y%m%d}.json"
    path.write_text(json.dumps(rep, indent=1, default=V._jsonable), encoding="utf-8")
    FV.say(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "gates"}) for k, v in rep.items()}, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("snapshot", "outcomes", "report"))
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    {"snapshot": snapshot, "outcomes": outcomes, "report": report}[a.mode](a.run)


if __name__ == "__main__":
    main()
