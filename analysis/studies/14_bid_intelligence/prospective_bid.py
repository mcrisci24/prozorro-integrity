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


PULL_SQL = """
WITH v AS (SELECT ID, FETCHED_AT, DATA:bids AS bids FROM PROZORRO.DEV.MC_FEED_TENDERS
           WHERE ID IN (SELECT tid FROM {pit}) AND ARRAY_SIZE(DATA:bids) > 0),
pb AS (SELECT v.ID AS tid, b.value:id::STRING AS bid_id, MIN(v.FETCHED_AT) AS first_bid_fetched,
              MIN(IFF(b.value:value:amount IS NOT NULL OR ARRAY_SIZE(FILTER(COALESCE(b.value:lotValues, []),
                      l -> l:value:amount IS NOT NULL)) > 0, v.FETCHED_AT, NULL)) AS first_final_price_fetched,
              MIN(IFF(b.value:initialValue:amount IS NOT NULL OR ARRAY_SIZE(FILTER(COALESCE(b.value:lotValues, []),
                      l -> l:initialValue:amount IS NOT NULL)) > 0, v.FETCHED_AT, NULL)) AS first_initial_price_fetched
       FROM v, LATERAL FLATTEN(v.bids) b GROUP BY 1, 2),
f AS (SELECT ID, MIN(FETCHED_AT) AS first_fetched FROM v GROUP BY 1)
SELECT {cols}, f.first_fetched, pb.first_bid_fetched, pb.first_final_price_fetched, pb.first_initial_price_fetched
FROM {pit} p LEFT JOIN f ON f.ID = p.tid LEFT JOIN pb ON pb.tid = p.tid AND pb.bid_id = p.bid_id"""

TIMING = ("pre_deadline", "post_deadline_pre_decision", "after_decision_or_uncertain")


def inputs_ok(d: pd.DataFrame) -> pd.Series:
    """Every required input was with us by the saved prediction time: the scored price and the history cutoff."""
    t = d["predicted_at_utc"]
    need = ("price_first_available_utc", "history_cutoff_utc")
    if any(c not in d for c in need):
        return pd.Series(False, index=d.index)
    return (d["price_first_available_utc"].notna() & d["history_cutoff_utc"].notna() & t.notna()
            & (d["price_first_available_utc"] <= t) & (d["history_cutoff_utc"] <= t)).fillna(False)


def timing_at_scoring(d: pd.DataFrame) -> pd.Series:
    """Provisional class when saved; the weekly join replaces 'undecided when scored' with the decision timestamp."""
    ok = inputs_ok(d)
    pre = ok & (d["predicted_at_utc"] < d["deadline_utc"])
    post = ok & (d["predicted_at_utc"] >= d["deadline_utc"]) & (d["prospective"] == 1)
    return pd.Series(np.select([pre, post], [TIMING[0], TIMING[1]], TIMING[2]), index=d.index)


def timing_final(d: pd.DataFrame) -> pd.Series:
    """B1 v3.2 section 11. pre_deadline: saved before the deadline with every input (the scored price included)
    available by then. post_deadline_pre_decision: saved at or after the deadline, inputs available, and before the
    lot's first recorded decision (an undecided lot has none yet). Everything else, including a resolved lot without a
    decision timestamp or with a decision date lost to a later cancellation, is after_decision_or_uncertain."""
    ok = inputs_ok(d)
    t, dl = d["predicted_at_utc"], d["deadline_utc"]
    dec = d["decision_utc"] if "decision_utc" in d else pd.Series(pd.NaT, index=d.index, dtype="datetime64[ns, UTC]")
    lost = d["decision_date_lost"].fillna(1).astype(int) if "decision_date_lost" in d else pd.Series(1, index=d.index)
    res = d["resolved"].fillna(0).astype(int) if "resolved" in d else pd.Series(0, index=d.index)
    pre = ok & (t < dl)
    before = (dec.notna() & (t < dec)) | (dec.isna() & (res == 0))
    post = ok & (t >= dl) & (lost == 0) & before.fillna(False)
    return pd.Series(np.select([pre, post], [TIMING[0], TIMING[1]], TIMING[2]), index=d.index)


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
    # When each input first reached us: the feed keeps every fetched version, so the first fetch whose tender carried
    # bids, and per bid the first fetch carrying the price that is scored (final for price quotations, initial for
    # auctions). History features use only records available before the deadline (history_cutoff_utc).
    cur.execute(PULL_SQL.format(cols=cols, pit=pit_table))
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
        price_fetched = df["first_final_price_fetched"].where(df["method"] == "priceQuotation", df["first_initial_price_fetched"])
        df["price_first_available_utc"] = _utc(price_fetched, PACIFIC)
        df["history_cutoff_utc"] = df["deadline_utc"]        # the point-in-time features stop strictly before the deadline
        for stage in ("final", "initial"):
            primary, _ = M.load_run(run_dir, stage)
            col = F.price_column(stage)
            ok = SCOPE[stage](df) & df[col].notna() & (df[col] > 0.05) & (df[col] <= 1.2)
            m1 = json.loads((run_dir / f"{stage}_baseline_M1.json").read_text(encoding="utf-8"))
            df[f"p_{stage}"], df[f"p_base_{stage}"] = np.nan, np.nan
            if ok.any():
                df.loc[ok, f"p_{stage}"] = M.predict(primary, df[ok])
                df.loc[ok, f"p_base_{stage}"] = M.predict(m1, df[ok])
        df["predicted_at_utc"] = pd.Timestamp.now(tz="UTC")     # the actual time of scoring, never backdated
        df["timing_at_scoring"] = timing_at_scoring(df)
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
             "scored_by_timing": {k: int(((d["timing_at_scoring"] == k) & d[f"p_{stage}"].notna()).sum()) if len(d) else 0
                                  for k in TIMING},
             "pre_deadline_verified": int(((d["timing_at_scoring"] == TIMING[0]) & d[f"p_{stage}"].notna()).sum()) if len(d) else 0,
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


# The first decision on each lot, in UTC, over every fetched version (an award's date is overwritten when it is later
# cancelled, so an earlier version keeps the original). A decision: an award made active or unsuccessful (its date;
# for a cancelled award its complaintPeriod start, which equals the decision date where both exist), an active
# cancellation of the tender or the lot, or the tender turning unsuccessful. A pending award (the system ranking the
# cheapest bid at the deadline) is not a decision. decision_date_lost: a cancelled award never seen decided and with
# no complaintPeriod, so its decision time is unknown.
DECISION_SQL = """
WITH v AS (SELECT ID, DATA FROM PROZORRO.DEV.MC_FEED_TENDERS
           WHERE TRY_TO_TIMESTAMP_NTZ(DATA:tenderPeriod:endDate::STRING) >= '{start}'
             AND TRY_TO_TIMESTAMP_NTZ(DATA:tenderPeriod:endDate::STRING) < '{end}'),
lots AS (SELECT DISTINCT v.ID AS tid, COALESCE(l.value:id::STRING, '__single') AS lot_id
         FROM v, LATERAL FLATTEN(v.DATA:lots, OUTER => TRUE) l),
aw AS (SELECT v.ID AS tid, COALESCE(a.value:lotID::STRING, '__single') AS lot_id, a.value:id::STRING AS aid,
              a.value:status::STRING AS st,
              CONVERT_TIMEZONE('UTC', TRY_TO_TIMESTAMP_TZ(a.value:date::STRING))::TIMESTAMP_NTZ AS ad,
              CONVERT_TIMEZONE('UTC', TRY_TO_TIMESTAMP_TZ(a.value:complaintPeriod:startDate::STRING))::TIMESTAMP_NTZ AS cps
       FROM v, LATERAL FLATTEN(v.DATA:awards) a),
per_award AS (SELECT tid, lot_id, aid, MIN(IFF(st IN ('active', 'unsuccessful'), ad, NULL)) AS seen_decided,
                     MIN(IFF(st = 'cancelled', cps, NULL)) AS cancelled_cps, MAX(IFF(st = 'cancelled', 1, 0)) AS was_cancelled
              FROM aw GROUP BY 1, 2, 3),
awl AS (SELECT tid, lot_id, MIN(COALESCE(seen_decided, cancelled_cps)) AS award_decision,
               MAX(IFF(was_cancelled = 1 AND seen_decided IS NULL AND cancelled_cps IS NULL, 1, 0)) AS lost
        FROM per_award GROUP BY 1, 2),
ca AS (SELECT v.ID AS tid, c.value:relatedLot::STRING AS rel, c.value:cancellationOf::STRING AS cof,
              CONVERT_TIMEZONE('UTC', TRY_TO_TIMESTAMP_TZ(c.value:date::STRING))::TIMESTAMP_NTZ AS cd
       FROM v, LATERAL FLATTEN(v.DATA:cancellations) c WHERE c.value:status::STRING = 'active'),
tu AS (SELECT ID AS tid, MIN(CONVERT_TIMEZONE('UTC', TRY_TO_TIMESTAMP_TZ(DATA:date::STRING))::TIMESTAMP_NTZ) AS tud
       FROM v WHERE DATA:status::STRING = 'unsuccessful' GROUP BY 1),
cl AS (SELECT l.tid, l.lot_id, MIN(ca.cd) AS cancel_date FROM lots l JOIN ca ON ca.tid = l.tid
       AND (ca.cof = 'tender' OR ca.rel = l.lot_id) GROUP BY 1, 2),
allc AS (SELECT l.tid, l.lot_id, awl.award_decision, cl.cancel_date, tu.tud, COALESCE(awl.lost, 0) AS lost
         FROM lots l LEFT JOIN awl ON awl.tid = l.tid AND awl.lot_id = l.lot_id
         LEFT JOIN cl ON cl.tid = l.tid AND cl.lot_id = l.lot_id LEFT JOIN tu ON tu.tid = l.tid)
SELECT tid, lot_id,
       NULLIF(LEAST(COALESCE(award_decision, '9999-01-01'), COALESCE(cancel_date, '9999-01-01'), COALESCE(tud, '9999-01-01')),
              '9999-01-01'::TIMESTAMP_NTZ) AS decision_utc,
       CASE WHEN award_decision IS NOT NULL AND award_decision <= COALESCE(cancel_date, award_decision)
                 AND award_decision <= COALESCE(tud, award_decision) THEN 'award'
            WHEN cancel_date IS NOT NULL AND cancel_date <= COALESCE(tud, cancel_date) THEN 'cancellation'
            WHEN tud IS NOT NULL THEN 'tender unsuccessful' END AS decision_source,
       lost AS decision_date_lost
FROM allc"""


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
        WHERE deadline >= '{frozen_kyiv}' AND deadline < '{WINDOW_END}'""", fetch=True)
    dec = run_q(cur, log, "decision timestamps", DECISION_SQL.format(start=frozen_kyiv, end=WINDOW_END), fetch=True)
    con.close()
    o = pd.DataFrame(rows, columns=["tid", "lot_id", "bid_id", "won", "rejected", "lot_awarded", "tender_status", "lot_status", "resolved"])
    dc = pd.DataFrame(dec, columns=["tid", "lot_id", "decision_utc", "decision_source", "decision_date_lost"])
    dc["decision_utc"] = pd.to_datetime(dc["decision_utc"]).dt.tz_localize("UTC")
    o = o.merge(dc, on=["tid", "lot_id"], how="left", validate="many_to_one")
    o["decision_date_lost"] = o["decision_date_lost"].fillna(0).astype(int)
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
    keep = [c for c in ("tid", "lot_id", "bid_id", "won", "resolved", "decision_utc", "decision_source", "decision_date_lost") if c in oc]
    d = preds.drop(columns=["won", "rejected", "lot_awarded"], errors="ignore").merge(
        oc[keep], on=["tid", "lot_id", "bid_id"], how="left")
    d["resolved"] = d["resolved"].fillna(0).astype(int)
    d["timing"] = timing_final(d)
    timing = {}
    for g, sel in GROUPS.items():
        stage = "final" if g == "price quotations" else "initial"
        s = d[sel(d) & d[f"p_{stage}"].notna()]
        timing[g] = {k: {"bids": int((s["timing"] == k).sum()), "resolved": int(((s["timing"] == k) & (s["resolved"] == 1)).sum())}
                     for k in TIMING}
    d["lot"] = pd.factorize(d["tid"] + "|" + d["lot_id"])[0]
    counted = d[d["timing"].isin(TIMING[:2])]                    # B1 v3.2: after_decision_or_uncertain is never counted
    today = dt.date.today()
    rep = {"run": run, "date": str(today), "decision_date": str(DECISION_DATE), "timing_groups": timing,
           "counted_toward_release": list(TIMING[:2]),
           "status": "decision" if today >= DECISION_DATE else "monitoring only: nothing can be released before the decision date"}
    for stage in ("final", "initial"):
        s = counted[counted[f"p_{stage}"].notna()]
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
