# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Bid dataset v2: initial and final prices, outcome stages, and history dated by actual award decisions (protocol B1).

Fixes found by the data audit (docs/bid/B0_data_audit.md):
- prices come from lot values or, for tenders without lots, from the bid itself, so price quotations are included;
- each bid keeps its final price (value, after any auction) and its initial submission (initialValue, from 2025);
- each bid is labeled won (active award), rejected (unsuccessful award) or neither; each lot awarded or not;
- history counts from when a lot's outcome became public: the active award's date for awarded lots; for lots with
  no active award, the tender's last modification, which is never before its final state (the earliest award
  decision leaked later rejections, and deadline + 30 days could precede a cancellation: review 2026-11-30, leakage-3
  and leakage-4). Lots still undecided in the snapshot never enter history. Variants lag30, lag60 and lag90 add a
  fixed delay that can only postpone availability (GREATEST of deadline + k days and the actual date).
- the manifest records a month-by-month coverage profile with cliff alerts (the live feed stored no cancelled tenders
  after 17 April 2026: review leakage-2) and how recent the source data are (the freshness gate).

Tables (PROZORRO.DEV, versioned, our own):
    MC_BIDV2_BIDS_V20261130B          every bid on in-scope procedures created since 2020 (history and targets)
    MC_BIDV2_PIT_<VARIANT>_V20261130B target bids on single-lot tenders 2022-01-01..2026-10-31 with features
    (V20261130, without the suffix, is the first build: kept unchanged as a record, superseded)
Local: data/gold/bid/v2/<variant>/sample.parquet (string ids) and manifest.json.

    py -3.12 analysis/run.py build_bid_dataset_v2                     actual dates
    py -3.12 analysis/run.py build_bid_dataset_v2 --variant lag30     sensitivity variant
    add --rebuild to drop and rebuild our own tables
"""
from __future__ import annotations

import hashlib
import json
import sys as _sys
import time
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import pandas as pd  # noqa: E402

import os as _os
# V20261130B: first corrected build. V20261130C: after the cancelled-tender backfill (2026-11-30). Older versions stay.
VERSION = _os.environ.get("BID_DATASET_VERSION", "V20261130B")
BIDS = f"PROZORRO.DEV.MC_BIDV2_BIDS_{VERSION}"
METHODS = ("priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
OUT = GOLD / "bid" / ("v2" if VERSION == "V20261130B" else f"v2_{VERSION}")
SAMPLE_PCT = {2022: 25, 2023: 25, 2024: 40, 2025: 40, 2026: 100}   # lot-clustered; evaluation years >= 40% (B1)
MAX_SAMPLE_ROWS = 3_000_000

_IN = ", ".join(f"'{m}'" for m in METHODS)
# Narrow projections of the three arrays, built in the same pass as the parse, so the latest-version step sorts small
# rows instead of whole tender documents (requirement responses, documents and criteria made the first build time
# out). OBJECT_CONSTRUCT drops SQL NULLs and keeps JSON nulls, so a missing field stays missing and every COALESCE
# below falls back exactly as it did on the full JSON (OBJECT_CONSTRUCT_KEEP_NULL would break that).
_NB = """IFF(IS_ARRAY(d:bids), TRANSFORM(d:bids, b VARIANT -> OBJECT_CONSTRUCT(
          'id', b:id, 'e', b:tenderers[0]:identifier:id, 's', b:status, 'v', b:value:amount, 'c', b:value:currency,
          'i', b:initialValue:amount, 'sd', b:submissionDate, 'd', b:date,
          'lv', IFF(IS_ARRAY(b:lotValues), TRANSFORM(b:lotValues, l VARIANT -> OBJECT_CONSTRUCT(
                    'r', l:relatedLot, 's', l:status, 'v', l:value:amount, 'c', l:value:currency,
                    'i', l:initialValue:amount)), NULL))), NULL)"""
_NA = """IFF(IS_ARRAY(d:awards), TRANSFORM(d:awards, a VARIANT -> OBJECT_CONSTRUCT(
          'l', a:lotID, 'b', a:bid_id, 's', a:status, 'd', a:date)), NULL)"""
_NL = """IFF(IS_ARRAY(d:lots), TRANSFORM(d:lots, l VARIANT -> OBJECT_CONSTRUCT(
          'id', l:id, 'v', l:value:amount, 'c', l:value:currency, 's', l:status)), NULL)"""


def bids_select(sample: str = "") -> str:
    """The bids query; `sample` (e.g. 'SAMPLE BLOCK (0.2) SEED (7)') is only for the equivalence check."""
    return f"""
WITH src AS (
  SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
  FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS {sample} WHERE data IS NOT NULL
  UNION ALL
  SELECT DATA AS d FROM PROZORRO.DEV.MC_FEED_TENDERS {sample}),
raw AS (
  SELECT d:id::STRING AS tid, d:tenderID::STRING AS tender_id, d:procurementMethodType::STRING AS method,
         d:status::STRING AS tender_status, d:awardCriteria::STRING AS criteria,
         d:procuringEntity:identifier:id::STRING AS buyer_id, d:procuringEntity:address:region::STRING AS region,
         d:procuringEntity:kind::STRING AS buyer_kind, d:items[0]:classification:id::STRING AS cpv,
         COALESCE(ARRAY_SIZE(d:lots), 0) AS n_lots,
         TRY_TO_DOUBLE(d:value:amount::STRING) AS tender_value, d:value:currency::STRING AS tender_currency,
         d:value:valueAddedTaxIncluded::BOOLEAN AS vat_included,
         TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING) AS deadline,
         TRY_TO_TIMESTAMP_NTZ(COALESCE(d:noticePublicationDate, d:tenderPeriod:startDate, d:dateCreated)::STRING) AS published,
         TRY_TO_TIMESTAMP_NTZ(COALESCE(d:lots[0]:auctionPeriod:startDate, d:auctionPeriod:startDate)::STRING) AS auction_start,
         TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING) AS dm,
         {_NB} AS nb, {_NA} AS na, {_NL} AS nl
  FROM src
  WHERE d:id IS NOT NULL AND ARRAY_SIZE(d:bids) >= 1
    AND d:procurementMethodType::STRING IN ({_IN})
    AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '2020-01-01'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY tid ORDER BY dm DESC NULLS LAST) = 1),
lots AS (
  SELECT r.tid, l.value:id::STRING AS lot_id, TRY_TO_DOUBLE(l.value:v::STRING) AS lot_value,
         l.value:c::STRING AS lot_currency, l.value:s::STRING AS lot_status
  FROM raw r, LATERAL FLATTEN(r.nl) l),
bids AS (
  SELECT r.tid, COALESCE(lv.value:r::STRING, '__single') AS lot_id,
         bid.value:id::STRING AS bid_id, bid.value:e::STRING AS edrpou,
         COALESCE(lv.value:s, bid.value:s)::STRING AS bid_status,
         TRY_TO_DOUBLE(COALESCE(lv.value:v, bid.value:v)::STRING) AS final_amount,
         TRY_TO_DOUBLE(COALESCE(lv.value:i, bid.value:i)::STRING) AS initial_amount,
         COALESCE(lv.value:c, bid.value:c)::STRING AS bid_currency,
         TRY_TO_TIMESTAMP_NTZ(COALESCE(bid.value:sd, bid.value:d)::STRING) AS bid_date
  FROM raw r, LATERAL FLATTEN(r.nb) bid, LATERAL FLATTEN(bid.value:lv, OUTER => TRUE) lv),
aw AS (
  SELECT r.tid, COALESCE(a.value:l::STRING, '__single') AS lot_id, a.value:b::STRING AS bid_id,
         a.value:s::STRING AS ast, TRY_TO_TIMESTAMP_NTZ(a.value:d::STRING) AS adate
  FROM raw r, LATERAL FLATTEN(r.na) a),
bo AS (SELECT tid, lot_id, bid_id, MAX(IFF(ast = 'active', 1, 0)) AS won, MAX(IFF(ast = 'unsuccessful', 1, 0)) AS rejected,
              MIN(adate) AS first_decision
       FROM aw GROUP BY 1, 2, 3),
lo AS (SELECT tid, lot_id, MIN(IFF(ast = 'active', adate, NULL)) AS active_date, MIN(adate) AS first_award_date,
              MAX(adate) AS last_award_date,
              MAX(IFF(ast = 'active', 1, 0)) AS awarded, COUNT_IF(ast = 'unsuccessful') AS n_rejected
       FROM aw GROUP BY 1, 2)
SELECT b.tid, ten.tender_id, b.lot_id, b.bid_id, b.edrpou, b.bid_status, b.final_amount, b.initial_amount, b.bid_currency,
       b.bid_date, ten.method, ten.tender_status, ten.criteria, ten.buyer_id, ten.region, ten.buyer_kind, ten.cpv,
       LEFT(ten.cpv, 2) AS cpv2, ten.n_lots, ten.vat_included,
       IFF(b.lot_id = '__single', ten.tender_value, lots.lot_value) AS budget,
       COALESCE(IFF(b.lot_id = '__single', ten.tender_currency, lots.lot_currency), ten.tender_currency) AS budget_currency,
       lots.lot_status, ten.deadline, ten.published, ten.auction_start,
       COALESCE(bo.won, 0) AS won, COALESCE(bo.rejected, 0) AS rejected, bo.first_decision,
       COALESCE(lo.awarded, 0) AS lot_awarded, COALESCE(lo.n_rejected, 0) AS lot_n_rejected, lo.active_date, lo.first_award_date,
       lo.last_award_date, ten.dm AS tender_modified,
       -- when the outcome became public: the active award's date; with no active award, the tender's last
       -- modification (never before its final state), else the last award decision, else deadline + 30 days
       IFF(COALESCE(lo.awarded, 0) = 1, lo.active_date,
           COALESCE(ten.dm, lo.last_award_date, DATEADD(day, 30, ten.deadline))) AS avail
FROM bids b
JOIN raw ten ON ten.tid = b.tid
LEFT JOIN lots ON lots.tid = b.tid AND lots.lot_id = b.lot_id
LEFT JOIN bo ON bo.tid = b.tid AND bo.lot_id = b.lot_id AND bo.bid_id = b.bid_id
LEFT JOIN lo ON lo.tid = b.tid AND lo.lot_id = b.lot_id
WHERE b.edrpou IS NOT NULL AND COALESCE(b.bid_status, '') NOT IN ('deleted', 'draft')
"""


BUILD_BIDS = f"CREATE TABLE IF NOT EXISTS {BIDS} AS" + bids_select()

AVAIL = {"actual": "avail", "lag30": "GREATEST(DATEADD(day, 30, deadline), avail)",
         "lag60": "GREATEST(DATEADD(day, 60, deadline), avail)", "lag90": "GREATEST(DATEADD(day, 90, deadline), avail)"}


TARGET_FILTER = f"""n_lots <= 1 AND method IN ({", ".join(f"'{m}'" for m in METHODS)})
        AND COALESCE(budget_currency, 'UAH') = 'UAH' AND COALESCE(bid_currency, 'UAH') = 'UAH'
        AND budget > 0 AND final_amount IS NOT NULL AND final_amount / budget > 0.05 AND final_amount / budget <= 1.2
        AND bid_status IN ('active', 'unsuccessful')"""
# outcome not yet decided when the data were extracted: tender still running, lot not finished, nobody awarded
PENDING = "t.lot_awarded = 0 AND t.tender_status LIKE 'active%' AND COALESCE(t.lot_status, 'active') = 'active'"
DECIDED = "NOT (lot_awarded = 0 AND tender_status LIKE 'active%' AND COALESCE(lot_status, 'active') = 'active')"

PIT_COLUMNS = """tid, tender_id, lot_id, bid_id, edrpou, method, criteria, buyer_id, region, buyer_kind, cpv, cpv2, deadline, y, m,
    published, auction_start, bid_date, budget, final_amount, initial_amount, ratio_final, ratio_initial, won, rejected,
    lot_awarded, bid_status, outcome_pending, f_bids, f_wins, f_rejected, fb_bids, fb_wins, fb_rejected, fb_days_since,
    fc_bids, fc_wins, fc_rejected, fr_bids, fr_wins, fr_rejected, b_lots, b_mean_bidders, b_award_rate, b_rejection_rate, mk_win_ratio, mk_bidders, mk_lots,
    eval_n_bids, eval_awarded, eval_cheapest_final, eval_cheapest_initial"""


COLS = [c.strip() for c in PIT_COLUMNS.split(",")]
STRING_COLS = {"tid", "tender_id", "lot_id", "bid_id", "edrpou", "buyer_id", "cpv", "cpv2", "region", "method", "buyer_kind",
               "criteria", "bid_status"}


def pit_sql(variant: str, start: str = "2022-01-01", end: str = "2026-11-01", table: str | None = None) -> str:
    """Point-in-time features for each target bid.

    A lot's outcomes enter history at its availability time `av` (never earlier than one second after its own
    deadline), and a target bid sees only history with av strictly before its deadline, so no bid ever sees its own
    lot. Lots undecided in the snapshot never enter history or the market. Market statistics for year Y come from
    decided lots whose outcomes became available in year Y-1 (2020 onward)."""
    av = f"GREATEST({AVAIL[variant]}, DATEADD(second, 1, deadline))"
    table = table or f"PROZORRO.DEV.MC_BIDV2_PIT_{variant.upper()}_{VERSION}"
    return table, f"""
CREATE TABLE IF NOT EXISTS {table} AS
WITH h AS (SELECT tid, lot_id, edrpou, buyer_id AS b, cpv2, region, deadline, won, rejected, bid_status, {av} AS av
           FROM {BIDS} WHERE deadline IS NOT NULL AND {DECIDED}),
fd AS (SELECT edrpou, av, COUNT(*) AS nb, SUM(won) AS nw, SUM(rejected) AS nr FROM h GROUP BY 1, 2),
fdc AS (SELECT edrpou, av,
               SUM(nb) OVER (PARTITION BY edrpou ORDER BY av ROWS UNBOUNDED PRECEDING) AS f_bids,
               SUM(nw) OVER (PARTITION BY edrpou ORDER BY av ROWS UNBOUNDED PRECEDING) AS f_wins,
               SUM(nr) OVER (PARTITION BY edrpou ORDER BY av ROWS UNBOUNDED PRECEDING) AS f_rejected FROM fd),
fbd AS (SELECT edrpou, b, av, COUNT(*) AS nb, SUM(won) AS nw, SUM(rejected) AS nr, MAX(deadline) AS last_dl FROM h GROUP BY 1, 2, 3),
fbc AS (SELECT edrpou, b, av,
               SUM(nb) OVER (PARTITION BY edrpou, b ORDER BY av ROWS UNBOUNDED PRECEDING) AS fb_bids,
               SUM(nw) OVER (PARTITION BY edrpou, b ORDER BY av ROWS UNBOUNDED PRECEDING) AS fb_wins,
               SUM(nr) OVER (PARTITION BY edrpou, b ORDER BY av ROWS UNBOUNDED PRECEDING) AS fb_rejected,
               MAX(last_dl) OVER (PARTITION BY edrpou, b ORDER BY av ROWS UNBOUNDED PRECEDING) AS fb_last_deadline FROM fbd),
fcd AS (SELECT edrpou, cpv2, av, COUNT(*) AS nb, SUM(won) AS nw, SUM(rejected) AS nr FROM h GROUP BY 1, 2, 3),
fcc AS (SELECT edrpou, cpv2, av,
               SUM(nb) OVER (PARTITION BY edrpou, cpv2 ORDER BY av ROWS UNBOUNDED PRECEDING) AS fc_bids,
               SUM(nw) OVER (PARTITION BY edrpou, cpv2 ORDER BY av ROWS UNBOUNDED PRECEDING) AS fc_wins,
               SUM(nr) OVER (PARTITION BY edrpou, cpv2 ORDER BY av ROWS UNBOUNDED PRECEDING) AS fc_rejected FROM fcd),
frd AS (SELECT edrpou, region, av, COUNT(*) AS nb, SUM(won) AS nw, SUM(rejected) AS nr FROM h GROUP BY 1, 2, 3),
frc AS (SELECT edrpou, region, av,
               SUM(nb) OVER (PARTITION BY edrpou, region ORDER BY av ROWS UNBOUNDED PRECEDING) AS fr_bids,
               SUM(nw) OVER (PARTITION BY edrpou, region ORDER BY av ROWS UNBOUNDED PRECEDING) AS fr_wins,
               SUM(nr) OVER (PARTITION BY edrpou, region ORDER BY av ROWS UNBOUNDED PRECEDING) AS fr_rejected FROM frd),
lt AS (SELECT tid, lot_id, ANY_VALUE(b) AS b, MIN(av) AS av, COUNT_IF(bid_status IN ('active', 'unsuccessful')) AS n_bids,
              MAX(won) AS awarded, MAX(rejected) AS any_rejected FROM h GROUP BY 1, 2),
bd AS (SELECT b, av, COUNT(*) AS nl, SUM(n_bids) AS sb, SUM(awarded) AS sa, SUM(any_rejected) AS sr FROM lt GROUP BY 1, 2),
bc AS (SELECT b, av,
              SUM(nl) OVER (PARTITION BY b ORDER BY av ROWS UNBOUNDED PRECEDING) AS b_lots,
              SUM(sb) OVER (PARTITION BY b ORDER BY av ROWS UNBOUNDED PRECEDING) AS b_bids,
              SUM(sa) OVER (PARTITION BY b ORDER BY av ROWS UNBOUNDED PRECEDING) AS b_awarded,
              SUM(sr) OVER (PARTITION BY b ORDER BY av ROWS UNBOUNDED PRECEDING) AS b_rejected_lots FROM bd),
base AS (SELECT *, {av} AS av FROM {BIDS} WHERE {TARGET_FILTER} AND deadline >= '2020-01-01'),
lotev AS (SELECT tid, lot_id, ANY_VALUE(cpv2) AS cpv2, ANY_VALUE(method) AS method, MIN(av) AS av, COUNT(*) AS eval_n_bids,
                 MIN(final_amount) AS min_final, MIN(initial_amount) AS min_initial, MAX(lot_awarded) AS eval_awarded,
                 MAX(IFF(won = 1, final_amount / budget, NULL)) AS win_ratio, MIN(IFF({DECIDED}, 1, 0)) AS decided
          FROM base GROUP BY 1, 2),
mk AS (SELECT cpv2, method, YEAR(av) + 1 AS y_apply, MEDIAN(win_ratio) AS mk_win_ratio, AVG(eval_n_bids) AS mk_bidders,
              COUNT(*) AS mk_lots
       FROM lotev WHERE decided = 1 GROUP BY 1, 2, 3),
t AS (SELECT * FROM base WHERE deadline >= '{start}' AND deadline < '{end}')
SELECT t.tid, t.tender_id, t.lot_id, t.bid_id, t.edrpou, t.method, t.criteria, t.buyer_id, t.region, t.buyer_kind, t.cpv, t.cpv2,
       t.deadline, YEAR(t.deadline) AS y, MONTH(t.deadline) AS m, t.published, t.auction_start, t.bid_date, t.budget,
       t.final_amount, t.initial_amount, t.final_amount / t.budget AS ratio_final, t.initial_amount / t.budget AS ratio_initial,
       t.won, t.rejected, t.lot_awarded, t.bid_status, IFF({PENDING}, 1, 0) AS outcome_pending,
       COALESCE(fdc.f_bids, 0) AS f_bids, COALESCE(fdc.f_wins, 0) AS f_wins, COALESCE(fdc.f_rejected, 0) AS f_rejected,
       COALESCE(fbc.fb_bids, 0) AS fb_bids, COALESCE(fbc.fb_wins, 0) AS fb_wins, COALESCE(fbc.fb_rejected, 0) AS fb_rejected,
       DATEDIFF(day, fbc.fb_last_deadline, t.deadline) AS fb_days_since,
       COALESCE(fcc.fc_bids, 0) AS fc_bids, COALESCE(fcc.fc_wins, 0) AS fc_wins, COALESCE(fcc.fc_rejected, 0) AS fc_rejected,
       COALESCE(frc.fr_bids, 0) AS fr_bids, COALESCE(frc.fr_wins, 0) AS fr_wins, COALESCE(frc.fr_rejected, 0) AS fr_rejected,
       COALESCE(bc.b_lots, 0) AS b_lots, bc.b_bids / NULLIF(bc.b_lots, 0) AS b_mean_bidders,
       bc.b_awarded / NULLIF(bc.b_lots, 0) AS b_award_rate, bc.b_rejected_lots / NULLIF(bc.b_lots, 0) AS b_rejection_rate,
       mk.mk_win_ratio, mk.mk_bidders, mk.mk_lots,
       lotev.eval_n_bids, lotev.eval_awarded, IFF(t.final_amount = lotev.min_final, 1, 0) AS eval_cheapest_final,
       IFF(t.initial_amount = lotev.min_initial, 1, 0) AS eval_cheapest_initial
FROM t
JOIN lotev ON lotev.tid = t.tid AND lotev.lot_id = t.lot_id
LEFT JOIN mk ON mk.cpv2 = t.cpv2 AND mk.method = t.method AND mk.y_apply = YEAR(t.deadline)
ASOF JOIN fdc MATCH_CONDITION (t.deadline > fdc.av) ON t.edrpou = fdc.edrpou
ASOF JOIN fbc MATCH_CONDITION (t.deadline > fbc.av) ON t.edrpou = fbc.edrpou AND t.buyer_id = fbc.b
ASOF JOIN fcc MATCH_CONDITION (t.deadline > fcc.av) ON t.edrpou = fcc.edrpou AND t.cpv2 = fcc.cpv2
ASOF JOIN frc MATCH_CONDITION (t.deadline > frc.av) ON t.edrpou = frc.edrpou AND t.region = frc.region
ASOF JOIN bc MATCH_CONDITION (t.deadline > bc.av) ON t.buyer_id = bc.b
"""


def _arrow_type(sf: str, name: str):
    import pyarrow as pa
    sf = sf.upper()
    if name in STRING_COLS or sf.startswith(("VARCHAR", "TEXT", "STRING", "CHAR")):
        return pa.string()
    if sf.startswith("NUMBER"):
        return pa.int64() if sf.replace(" ", "").endswith(",0)") or "," not in sf else pa.float64()
    if sf.startswith(("FLOAT", "DOUBLE", "REAL")):
        return pa.float64()
    if sf.startswith("TIMESTAMP"):
        return pa.timestamp("us")
    if sf.startswith("DATE"):
        return pa.date32()
    if sf.startswith("BOOLEAN"):
        return pa.bool_()
    raise ValueError(f"unmapped Snowflake type {sf} for {name}")


def main() -> None:
    import snowflake.connector
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    variant = _sys.argv[_sys.argv.index("--variant") + 1] if "--variant" in _sys.argv else "actual"
    assert variant in AVAIL, variant
    table, pit = pit_sql(variant)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 7200")
    log = []

    def run(step, q, fetch=False):
        t0 = time.time(); cur.execute(q)
        rows = cur.fetchall() if fetch else None
        log.append({"step": step, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1)}); print(json.dumps(log[-1]), flush=True)
        return rows

    # CREATE TABLE IF NOT EXISTS cannot see a table whose CTAS is still running; refuse to start a second full scan
    busy = run("running builds", f"""SELECT query_id FROM TABLE(PROZORRO.INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER(RESULT_LIMIT => 1000))
        WHERE execution_status IN ('RUNNING', 'QUEUED', 'RESUMING_WAREHOUSE')
          AND query_text ILIKE '%CREATE TABLE IF NOT EXISTS ' || '{BIDS}%'""", fetch=True)
    if busy:
        raise SystemExit(f"{BIDS} is still being built by query {busy[0][0]}; rerun when it finishes")
    if "--rebuild" in _sys.argv:
        run("drop own pit table", f"DROP TABLE IF EXISTS {table}")
        if "--rebuild-bids" in _sys.argv:
            run("drop own bids table", f"DROP TABLE IF EXISTS {BIDS}")
    run("build bids", BUILD_BIDS)
    run(f"build pit {variant}", pit)

    # exclusion ledger over the target window, filters applied in order
    steps = [("bids with a deadline in the target window", "TRUE"), ("single-lot tender", "t.n_lots <= 1"),
             ("UAH budget and bid", "COALESCE(t.budget_currency, 'UAH') = 'UAH' AND COALESCE(t.bid_currency, 'UAH') = 'UAH'"),
             ("positive budget, final price present", "t.budget > 0 AND t.final_amount IS NOT NULL"),
             ("price within 5%..120% of budget", "t.final_amount / t.budget > 0.05 AND t.final_amount / t.budget <= 1.2"),
             ("bid active or disqualified", "t.bid_status IN ('active', 'unsuccessful')"),
             ("outcome decided", f"NOT ({PENDING})")]
    cond, sel = [], []
    for name, c in steps:
        cond.append(f"({c})"); sel.append(f"COUNT_IF({' AND '.join(cond)})")
    led = run("ledger", f"""SELECT {', '.join(sel)} FROM {BIDS} t
                            WHERE t.method IN ({", ".join(f"'{m}'" for m in METHODS)})
                              AND t.deadline >= '2022-01-01' AND t.deadline < '2026-11-01'""", fetch=True)[0]
    ledger = [{"step": n, "bids": int(v)} for (n, _), v in zip(steps, led)]
    for r in ledger:
        print(f"  {r['bids']:>11,}  {r['step']}")
    counts = run("counts", f"""SELECT y, method, COUNT(*), COUNT(DISTINCT tid || lot_id), AVG(won), AVG(rejected),
                                      COUNT(ratio_initial), SUM(outcome_pending) FROM {table} GROUP BY 1, 2 ORDER BY 1, 2""", fetch=True)
    for r in counts:
        print(f"  {r[0]} {r[1]:<18} bids {r[2]:>9,} lots {r[3]:>8,} won {float(r[4]):.3f} rejected {float(r[5]):.3f} "
              f"with initial {r[6]:,} pending {r[7]:,}")
    chk = run("integrity", f"""SELECT COUNT_IF(f_wins > f_bids), COUNT_IF(fb_bids > f_bids), COUNT_IF(fc_bids > f_bids),
                                      COUNT_IF(fb_days_since < 0), COUNT(*) - COUNT(DISTINCT tid, lot_id, bid_id), COUNT(*) FROM {table}""",
              fetch=True)[0]
    integrity = dict(zip(["wins_gt_bids", "pair_gt_firm", "cpv_gt_firm", "negative_days_since", "duplicate_bids", "rows"], map(int, chk)))
    print("  integrity", integrity)

    # coverage by deadline month: lots with no award and no disqualification, and undecided lots. A source that stops
    # storing cancelled tenders shows up as a cliff in the first share (review 2026-11-30, leakage-2).
    prof = run("coverage", f"""WITH l AS (SELECT DATE_TRUNC(month, deadline) AS mo, IFF(method = 'priceQuotation', 'pq', 'auction') AS g,
                                                 tid, lot_id, MAX(lot_awarded) AS aw, MAX(rejected) AS rj, MAX(outcome_pending) AS pend
                                          FROM {table} GROUP BY 1, 2, 3, 4)
                               SELECT TO_CHAR(mo, 'YYYY-MM'), g, COUNT(*), AVG(IFF(aw = 0 AND rj = 0 AND pend = 0, 1, 0)), AVG(pend)
                               FROM l GROUP BY 1, 2 ORDER BY 2, 1""", fetch=True)
    coverage = [{"month": r[0], "group": r[1], "lots": int(r[2]), "no_award_no_rejection": float(r[3]), "pending": float(r[4])} for r in prof]
    alerts = []
    for g in ("pq", "auction"):
        rows = [c for c in coverage if c["group"] == g]
        for i, c in enumerate(rows):
            past = sorted(x["no_award_no_rejection"] for x in rows[max(0, i - 12):i])
            if len(past) >= 6:
                med = past[len(past) // 2]
                if med > 0.005 and c["no_award_no_rejection"] < 0.25 * med and c["lots"] >= 500:
                    alerts.append(f"{g} {c['month']}: lots with no award and no rejection {c['no_award_no_rejection']:.2%} "
                                  f"vs trailing median {med:.2%}")
            if c["pending"] > 0.004 and c["lots"] >= 500:
                alerts.append(f"{g} {c['month']}: undecided lots {c['pending']:.2%}")
    for a_ in alerts:
        print("  COVERAGE ALERT", a_)
    src = run("source recency", f"""SELECT MAX(bid_date), MAX(tender_modified), MAX(IFF(deadline <= CURRENT_TIMESTAMP(), deadline, NULL))
                                     FROM {BIDS}""", fetch=True)[0]
    source = {"max_bid_date": str(src[0]), "max_tender_modified": str(src[1]), "max_past_deadline": str(src[2])}
    print("  source", source)

    where = " OR ".join(f"(y = {y} AND MOD(ABS(HASH(tid || lot_id)), 100) < {p})" for y, p in SAMPLE_PCT.items())
    n = run("sample size", f"SELECT COUNT(*) FROM {table} WHERE {where}", fetch=True)[0][0]
    if n > MAX_SAMPLE_ROWS:
        raise SystemExit(f"sample would be {n:,} rows (cap {MAX_SAMPLE_ROWS:,}); lower SAMPLE_PCT for the training years")
    stats = run("sample stats", f"""SELECT COUNT(DISTINCT tid, lot_id), MIN(deadline), MAX(deadline),
                                           COUNT(*) - COUNT(DISTINCT tid, lot_id, bid_id),
                                           {", ".join(f"COUNT(*) - COUNT({c})" for c in COLS)}
                                    FROM {table} WHERE {where}""", fetch=True)[0]
    # stream to parquet batch by batch (never the whole sample in memory); ids stay strings
    import pyarrow as pa
    import pyarrow.parquet as pq
    d = OUT / variant
    d.mkdir(parents=True, exist_ok=True)
    sample = d / "sample.parquet"
    tmp = sample.with_suffix(".parquet.part")
    # one schema from the declared column types: batches may differ in integer width, and early batches carry
    # all-null columns (initial prices exist only from 2025)
    declared = {r[0].lower(): r[1] for r in run("describe", f"DESCRIBE TABLE {table}", fetch=True)}
    schema = pa.schema([pa.field(c, _arrow_type(declared[c], c)) for c in COLS])
    t0 = time.time()
    cur.execute(f"SELECT {PIT_COLUMNS} FROM {table} WHERE {where} ORDER BY deadline, tid, lot_id, bid_id")
    writer, rows = pq.ParquetWriter(tmp, schema, compression="zstd"), 0
    for batch in cur.fetch_arrow_batches():
        batch = batch.rename_columns([c.lower() for c in batch.column_names])
        writer.write_table(pa.Table.from_arrays([batch[c].cast(schema.field(c).type, safe=False) for c in COLS], schema=schema))
        rows += batch.num_rows
    writer.close()
    tmp.replace(sample)
    log.append({"step": "sample", "qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": rows})
    sha = hashlib.sha256(sample.read_bytes()).hexdigest()[:16]
    manifest = {"variant": variant, "version": VERSION, "bids_table": BIDS, "pit_table": table,
                "sql_sha256": {"bids": hashlib.sha256(BUILD_BIDS.encode()).hexdigest()[:16], "pit": hashlib.sha256(pit.encode()).hexdigest()[:16]},
                "ledger_target_window": ledger, "integrity": integrity, "coverage_by_month": coverage,
                "coverage_alerts": alerts, "source_recency": source,
                "counts_by_year_method": [[str(r[0]), r[1]] + [float(x) for x in r[2:]] for r in counts],
                "sample_pct_by_year": SAMPLE_PCT, "sample_where": where, "rows": rows, "lots": int(stats[0]),
                "date_range": [str(stats[1]), str(stats[2])], "duplicate_bid_rows": int(stats[3]),
                "nulls": {c: int(n) for c, n in zip(COLS, stats[4:]) if n}, "schema": {f.name: str(f.type) for f in schema},
                "sample_sha256": sha, "queries": log, "built": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print(f"wrote {sample} ({rows:,} rows, sha {sha}); duplicates {manifest['duplicate_bid_rows']}")


if __name__ == "__main__":
    main()
