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


GROUPS = {"price quotations": lambda d: d["method"] == "priceQuotation",
          "auctions": lambda d: d["method"].isin(F.AUCTION_METHODS)}
PACIFIC = ZoneInfo("America/Los_Angeles")   # MC_FEED_TENDERS.FETCHED_AT is the Snowflake session's wall time (US Pacific)


def _utc(series, zone):
    s = pd.to_datetime(series)
    return s.dt.tz_localize(zone, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")


def missed_counts(cur, log, inc, start_kyiv, end_kyiv) -> dict:
    """Window bids (in scope, single-lot, UAH, budget > 0, active or disqualified) that could not be scored, by reason."""
    m = ", ".join(f"'{x}'" for x in F.METHODS)
    rows = run_q(cur, log, "missed bids", f"""
        SELECT IFF(method = 'priceQuotation', 'price quotations', 'auctions') AS g, COUNT(*) AS bids,
               COUNT_IF(final_amount IS NULL) AS no_final_price,
               COUNT_IF(final_amount IS NOT NULL AND NOT (final_amount / budget > 0.05 AND final_amount / budget <= 1.2)) AS final_out_of_range,
               COUNT_IF(method <> 'priceQuotation' AND initial_amount IS NULL) AS no_initial_price
        FROM {union_source(inc)}
        WHERE deadline >= '{start_kyiv}' AND deadline < '{end_kyiv}' AND method IN ({m}) AND n_lots <= 1
          AND COALESCE(budget_currency, 'UAH') = 'UAH' AND COALESCE(bid_currency, 'UAH') = 'UAH' AND budget > 0
          AND bid_status IN ('active', 'unsuccessful')
        GROUP BY 1""", fetch=True)
    return {g: {"window_bids": int(b), "no_final_price": int(nf), "final_price_out_of_range": int(fo), "no_initial_price": int(ni)}
            for g, b, nf, fo, ni in rows}


def snapshot(run: str) -> dict:
    run_dir = FV.MODEL_ROOT / run
    man = verify_freeze(run_dir)
    out = ROOT / run
    out.mkdir(parents=True, exist_ok=True)
    frozen_kyiv = pd.Timestamp(man["frozen_at_utc"]).tz_convert(KYIV).tz_localize(None)
    now_kyiv = pd.Timestamp.now(tz=KYIV).tz_localize(None)
    end_kyiv = min(now_kyiv, pd.Timestamp(WINDOW_END))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    target = out / f"snap_{stamp}.parquet"
    if target.exists():
        raise SystemExit(f"{target.name} exists: refusing to overwrite an earlier snapshot")
    con, log = connect(), []
    cur = con.cursor()
    inc = build_incremental(cur, log, stamp)
    pit_table = f"PROZORRO.DEV.MC_BIDV2_PIT_PROSP_{stamp}"
    _, sql = B.pit_sql("actual", str(frozen_kyiv)[:19], str(end_kyiv)[:19], pit_table)
    sql = sql.replace(B.BIDS, union_source(inc))
    run_q(cur, log, "point-in-time targets", sql)
    cols = ", ".join(f"p.{c.strip()}" for c in B.PIT_COLUMNS.split(","))
    # inputs first available: the first feed fetch (the feed keeps every fetched version) whose tender carried bids;
    # the history features were public before the deadline, so the bid record is the last input to arrive
    cur.execute(f"""SELECT {cols}, f.first_fetched FROM {pit_table} p
                    LEFT JOIN (SELECT ID, MIN(FETCHED_AT) AS first_fetched FROM PROZORRO.DEV.MC_FEED_TENDERS
                               WHERE ID IN (SELECT tid FROM {pit_table}) AND ARRAY_SIZE(DATA:bids) > 0 GROUP BY 1) f
                      ON f.ID = p.tid""")
    df = cur.fetch_pandas_all()
    log.append({"step": "pull", "qid": cur.sfqid, "rows": len(df)})
    missed = missed_counts(cur, log, inc, str(frozen_kyiv)[:19], str(end_kyiv)[:19])
    con.close()
    df.columns = [c.lower() for c in df.columns]
    for c in ("tid", "lot_id", "bid_id", "edrpou", "buyer_id", "method", "cpv2", "region", "buyer_kind"):
        df[c] = df[c].astype(str)
    seen = set()
    for f in out.glob("snap_*.parquet"):
        seen |= set(pd.read_parquet(f, columns=["tid", "lot_id", "bid_id"]).itertuples(index=False, name=None))
    already = pd.Series(list(zip(df["tid"], df["lot_id"], df["bid_id"])), index=df.index).isin(seen) if len(df) else pd.Series(dtype=bool)
    df = df[~already].drop_duplicates(["tid", "lot_id", "bid_id"]) if len(df) else df
    groups = {}
    if len(df):
        lot_rej = df.groupby(["tid", "lot_id"])["rejected"].transform("max")
        df["prospective"] = ((df["outcome_pending"] == 1) & (lot_rej == 0)).astype(int)   # undecided when first seen
        df["deadline_utc"] = _utc(df["deadline"], KYIV)
        df["inputs_first_available_utc"] = _utc(df["first_fetched"], PACIFIC)
        for stage in ("final", "initial"):
            primary, _ = M.load_run(run_dir, stage)
            col = F.price_column(stage)
            ok = SCOPE[stage](df) & df[col].notna() & (df[col] > 0.05) & (df[col] <= 1.2)
            m1 = json.loads((run_dir / f"{stage}_baseline_M1.json").read_text(encoding="utf-8"))
            df[f"p_{stage}"], df[f"p_base_{stage}"] = np.nan, np.nan
            if ok.any():
                df.loc[ok, f"p_{stage}"] = M.predict(primary, df[ok])
                df.loc[ok, f"p_base_{stage}"] = M.predict(m1, df[ok])
        df["predicted_at_utc"] = pd.Timestamp.now(tz="UTC")
        df["frozen_bundle"] = run
        df["bundle_sha256"] = json.dumps(man["files_sha256"], sort_keys=True)
        tmp = target.with_suffix(".parquet.part")
        df.to_parquet(tmp, index=False)
        if target.exists():
            tmp.unlink()
            raise SystemExit(f"{target.name} appeared during the run: refusing to overwrite")
        os.replace(tmp, target)
    for g, sel in GROUPS.items():
        d = df[sel(df)] if len(df) else df
        stage = "final" if g == "price quotations" else "initial"
        x = {"new_bids": int(len(d)), "scored": int(d[f"p_{stage}"].notna().sum()) if len(d) else 0,
             "prospective_undecided_when_first_seen": int(d["prospective"].sum()) if len(d) else 0,
             "eligible_scored_and_undecided": int((d[f"p_{stage}"].notna() & (d["prospective"] == 1)).sum()) if len(d) else 0,
             "missed_feed_too_late_decided_when_first_seen": int((d["prospective"] == 0).sum()) if len(d) else 0,
             **{f"window_{k}": v for k, v in missed.get(g, {}).items()}}
        if len(d):
            x["hours_deadline_to_inputs_available_median"] = float(((d["inputs_first_available_utc"] - d["deadline_utc"]).dt.total_seconds() / 3600).median())
            x["hours_inputs_available_to_prediction_median"] = float(((d["predicted_at_utc"] - d["inputs_first_available_utc"]).dt.total_seconds() / 3600).median())
        groups[g] = x
    entry = {"snapshot": stamp, "frozen_bundle": run, "frozen_kyiv": str(frozen_kyiv), "through_kyiv": str(end_kyiv),
             "incremental": inc, "pit_table": pit_table, "file": target.name if len(df) else None,
             "new_bids": int(len(df)), "skipped_already_saved": int(already.sum()) if len(already) else 0, "groups": groups,
             "queries": log}
    with (out / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")
    FV.say(json.dumps({k: v for k, v in entry.items() if k != "queries"}, default=str))
    return entry


def outcomes(run: str):
    out = ROOT / run
    snaps = sorted(out.glob("snap_*.parquet"))
    if not snaps:
        raise SystemExit("no predictions saved yet")
    man = verify_freeze(FV.MODEL_ROOT / run)
    frozen_kyiv = str(pd.Timestamp(man["frozen_at_utc"]).tz_convert(KYIV).tz_localize(None))[:19]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    target = out / f"outcomes_{stamp}.parquet"
    if target.exists():
        raise SystemExit(f"{target.name} exists: refusing to overwrite")
    con, log = connect(), []
    cur = con.cursor()
    inc = build_incremental(cur, log, stamp)
    rows = run_q(cur, log, "current outcomes", f"""
        SELECT tid, lot_id, bid_id, won, rejected, lot_awarded, tender_status, lot_status,
               IFF(lot_awarded = 0 AND tender_status LIKE 'active%' AND COALESCE(lot_status, 'active') = 'active', 0, 1) AS resolved
        FROM {union_source(inc)}
        WHERE deadline > '{frozen_kyiv}' AND deadline < '{WINDOW_END}'""", fetch=True)
    con.close()
    o = pd.DataFrame(rows, columns=["tid", "lot_id", "bid_id", "won", "rejected", "lot_awarded", "tender_status", "lot_status", "resolved"])
    o["checked_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
    tmp = target.with_suffix(".parquet.part")
    o.to_parquet(tmp, index=False)
    os.replace(tmp, target)
    with (out / "outcomes_ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"outcomes": stamp, "file": target.name, "bids": len(o), "resolved": int(o["resolved"].sum()),
                             "incremental": inc, "queries": log}) + "\n")
    FV.say(f"outcomes for {len(o):,} bids ({int(o['resolved'].sum()):,} resolved) -> {target.name}")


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
    path = out / f"report_{dt.datetime.now(dt.timezone.utc):%Y%m%d%H%M%S}.json"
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
