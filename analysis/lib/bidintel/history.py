# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Live context for one opportunity: the point-in-time features the models were trained on, computed as of now.

Same definitions as PROZORRO.DEV.MC_BIDV2_PIT_* (analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py):
a lot's outcomes count once they became available (first active award, else first award decision, else deadline +
30 days, never before one second after its own deadline), and only outcomes available before `asof` count. Market
statistics come from lots whose outcomes became available in the previous calendar year. One read-only statement
with bound parameters, so the dashboard (a cursor) and the API (its pooled warehouse client) run the same thing:

    row = <execute SQL with params(...)>      ->  ctx = assemble(row, ...)
"""
from __future__ import annotations

import datetime as dt
import re
import time

BIDS = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130"
METHODS = ("priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
NUMERIC = ("f_bids", "f_wins", "f_rejected", "fb_bids", "fb_wins", "fb_rejected", "fb_days_since", "fc_bids", "fc_wins",
           "fr_bids", "b_lots", "b_mean_bidders", "b_award_rate", "b_rejection_rate", "mk_win_ratio", "mk_bidders", "mk_lots")

SQL = f"""WITH s AS (
  SELECT tid, lot_id, edrpou, buyer_id, cpv2, region, buyer_kind, method, deadline, won, rejected, bid_status, n_lots,
         budget, budget_currency, bid_currency, final_amount, GREATEST(avail, DATEADD(second, 1, deadline)) AS av
  FROM {BIDS}
  WHERE deadline IS NOT NULL
    AND (edrpou = %(firm)s OR buyer_id = %(buyer)s OR (cpv2 = %(cpv2)s AND method = %(method)s))),
h AS (SELECT * FROM s WHERE av < %(asof)s),
place AS (SELECT MAX_BY(region, deadline) AS buyer_region, MAX_BY(buyer_kind, deadline) AS buyer_kind
          FROM s WHERE buyer_id = %(buyer)s),
reg AS (SELECT COALESCE(NULLIF(%(region)s, ''), (SELECT buyer_region FROM place)) AS r),
firm AS (
  SELECT COUNT(*) AS f_bids, COALESCE(SUM(won), 0) AS f_wins, COALESCE(SUM(rejected), 0) AS f_rejected,
         COUNT_IF(buyer_id = %(buyer)s) AS fb_bids, COALESCE(SUM(IFF(buyer_id = %(buyer)s, won, 0)), 0) AS fb_wins,
         COALESCE(SUM(IFF(buyer_id = %(buyer)s, rejected, 0)), 0) AS fb_rejected,
         DATEDIFF(day, MAX(IFF(buyer_id = %(buyer)s, deadline, NULL)), %(asof)s) AS fb_days_since,
         COUNT_IF(cpv2 = %(cpv2)s) AS fc_bids, COALESCE(SUM(IFF(cpv2 = %(cpv2)s, won, 0)), 0) AS fc_wins,
         COUNT_IF(region = (SELECT r FROM reg)) AS fr_bids
  FROM h WHERE edrpou = %(firm)s),
lt AS (SELECT tid, lot_id, COUNT_IF(bid_status IN ('active', 'unsuccessful')) AS n_bids, MAX(won) AS awarded,
              MAX(rejected) AS any_rejected
       FROM h WHERE buyer_id = %(buyer)s GROUP BY 1, 2),
buyer AS (SELECT COUNT(*) AS b_lots, SUM(n_bids) / NULLIF(COUNT(*), 0) AS b_mean_bidders,
                 AVG(awarded) AS b_award_rate, AVG(any_rejected) AS b_rejection_rate FROM lt),
mlot AS (SELECT tid, lot_id, MIN(av) AS av, COUNT(*) AS n, MAX(IFF(won = 1, final_amount / budget, NULL)) AS win_ratio
         FROM s
         WHERE cpv2 = %(cpv2)s AND method = %(method)s AND n_lots <= 1 AND budget > 0 AND final_amount IS NOT NULL
           AND COALESCE(budget_currency, 'UAH') = 'UAH' AND COALESCE(bid_currency, 'UAH') = 'UAH'
           AND final_amount / budget > 0.05 AND final_amount / budget <= 1.2 AND bid_status IN ('active', 'unsuccessful')
         GROUP BY 1, 2),
market AS (SELECT MEDIAN(win_ratio) AS mk_win_ratio, AVG(n) AS mk_bidders, COUNT(*) AS mk_lots
           FROM mlot WHERE YEAR(av) = %(prev_year)s)
SELECT firm.*, buyer.*, market.*, place.*, (SELECT r FROM reg) AS region_used, (SELECT MAX(av) FROM h) AS history_through
FROM firm, buyer, market, place"""


def valid_code(x: str) -> bool:
    return bool(re.fullmatch(r"\d{8}", x or ""))


def params(firm: str, buyer: str, cpv2: str, method: str, asof: dt.datetime | None = None, region: str | None = None) -> dict:
    """Validated bound parameters for SQL."""
    if not (valid_code(firm) and valid_code(buyer)):
        raise ValueError("firm and buyer must be 8-digit EDRPOU codes")
    if method not in METHODS or not re.fullmatch(r"\d{2}", cpv2 or ""):
        raise ValueError("unknown procedure or CPV division")
    asof = asof or dt.datetime.now().replace(microsecond=0)
    return {"firm": firm, "buyer": buyer, "cpv2": cpv2, "method": method, "asof": asof, "prev_year": asof.year - 1,
            "region": region or ""}


def assemble(row: dict, p: dict, budget: float) -> dict:
    """The engine's context dict from one result row (column names lower case)."""
    ctx = {"edrpou": p["firm"], "buyer_id": p["buyer"], "cpv2": p["cpv2"], "method": p["method"], "budget": float(budget),
           "region": row.get("region_used") or None, "buyer_kind": row.get("buyer_kind"), "m": p["asof"].month, "y": p["asof"].year}
    for k in NUMERIC:
        v = row.get(k)
        ctx[k] = float(v) if v is not None and v == v else None
    return ctx


def context(cursor_factory, firm: str, buyer: str, cpv2: str, method: str, budget: float,
            asof: dt.datetime | None = None, region: str | None = None) -> dict:
    """Feature context for pricing one lot. `cursor_factory()` returns a Snowflake cursor (read-only use)."""
    p = params(firm, buyer, cpv2, method, asof, region)
    cur = cursor_factory()
    t0 = time.time()
    cur.execute(SQL, p)
    row = dict(zip([c[0].lower() for c in cur.description], cur.fetchone()))
    meta = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "asof": p["asof"].isoformat(),
            "history_through": str(row.get("history_through")), "table": BIDS}
    return {"context": assemble(row, p, budget), "meta": meta}


AGE_SQL = """SELECT DATEDIFF(hour, created, CURRENT_TIMESTAMP()) / 24 AS days FROM PROZORRO.INFORMATION_SCHEMA.TABLES
             WHERE table_schema = %(s)s AND table_name = %(t)s"""


def age_params() -> dict:
    _, schema, table = BIDS.split(".")
    return {"s": schema, "t": table}


def data_age_days(cursor_factory) -> float | None:
    """Days since the bids table was built (the freshness gate warns past 14)."""
    cur = cursor_factory()
    cur.execute(AGE_SQL, age_params())
    row = cur.fetchone()
    return float(row[0]) if row and row[0] is not None else None
