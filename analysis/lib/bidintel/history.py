# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Live context for one opportunity: the point-in-time features the models were trained on, computed as of now.

Same definitions as PROZORRO.DEV.MC_BIDV2_PIT_* (analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py):
a lot's outcomes count once they became public (the active award's date; with no active award, the tender's last
modification; never before one second after the lot's own deadline), lots undecided in the snapshot never count, and
only outcomes public before `asof` (now) count. The lot's own deadline sets the month, the market year (decided lots
that became public in the previous calendar year) and the reference for days since the last bid, as in training
(review 2026-11-30, leakage-5). One read-only statement with bound parameters, so the dashboard (a cursor) and the
API (its pooled warehouse client) run the same thing:

    row = <execute SQL with params(...)>      ->  ctx = assemble(row, ...)
"""
from __future__ import annotations

import datetime as dt
import re
import time

BIDS = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130C"     # after the cancelled-tender backfill (2026-12-01)
METHODS = ("priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
NUMERIC = ("f_bids", "f_wins", "f_rejected", "fb_bids", "fb_wins", "fb_rejected", "fb_days_since", "fc_bids", "fc_wins",
           "fc_rejected", "fr_bids", "fr_wins", "fr_rejected", "b_lots", "b_mean_bidders", "b_award_rate",
           "b_rejection_rate", "mk_win_ratio", "mk_bidders", "mk_lots")
# %% because SQL is run with pyformat bound parameters (a bare % breaks the substitution)
DECIDED = "NOT (lot_awarded = 0 AND tender_status LIKE 'active%%' AND COALESCE(lot_status, 'active') = 'active')"

SQL = f"""WITH s AS (
  SELECT tid, lot_id, edrpou, buyer_id, cpv2, region, buyer_kind, method, deadline, won, rejected, bid_status, n_lots,
         budget, budget_currency, bid_currency, final_amount, GREATEST(avail, DATEADD(second, 1, deadline)) AS av
  FROM {BIDS}
  WHERE deadline IS NOT NULL AND {DECIDED}
    AND (edrpou = %(firm)s OR buyer_id = %(buyer)s OR (cpv2 = %(cpv2)s AND method = %(method)s))),
h AS (SELECT * FROM s WHERE av < %(asof)s),
place AS (SELECT MAX_BY(region, deadline) AS buyer_region, MAX_BY(buyer_kind, deadline) AS buyer_kind
          FROM s WHERE buyer_id = %(buyer)s),
reg AS (SELECT COALESCE(NULLIF(%(region)s, ''), (SELECT buyer_region FROM place)) AS r),
firm AS (
  SELECT COUNT(*) AS f_bids, COALESCE(SUM(won), 0) AS f_wins, COALESCE(SUM(rejected), 0) AS f_rejected,
         COUNT_IF(buyer_id = %(buyer)s) AS fb_bids, COALESCE(SUM(IFF(buyer_id = %(buyer)s, won, 0)), 0) AS fb_wins,
         COALESCE(SUM(IFF(buyer_id = %(buyer)s, rejected, 0)), 0) AS fb_rejected,
         DATEDIFF(day, MAX(IFF(buyer_id = %(buyer)s, deadline, NULL)), %(deadline)s) AS fb_days_since,
         COUNT_IF(cpv2 = %(cpv2)s) AS fc_bids, COALESCE(SUM(IFF(cpv2 = %(cpv2)s, won, 0)), 0) AS fc_wins,
         COALESCE(SUM(IFF(cpv2 = %(cpv2)s, rejected, 0)), 0) AS fc_rejected,
         COUNT_IF(region = (SELECT r FROM reg)) AS fr_bids,
         COALESCE(SUM(IFF(region = (SELECT r FROM reg), won, 0)), 0) AS fr_wins,
         COALESCE(SUM(IFF(region = (SELECT r FROM reg), rejected, 0)), 0) AS fr_rejected
  FROM h WHERE edrpou = %(firm)s),
lt AS (SELECT tid, lot_id, COUNT_IF(bid_status IN ('active', 'unsuccessful')) AS n_bids, MAX(won) AS awarded,
              MAX(rejected) AS any_rejected
       FROM h WHERE buyer_id = %(buyer)s GROUP BY 1, 2),
buyer AS (SELECT COUNT(*) AS b_lots, SUM(n_bids) / NULLIF(COUNT(*), 0) AS b_mean_bidders,
                 AVG(awarded) AS b_award_rate, AVG(any_rejected) AS b_rejection_rate FROM lt),
mlot AS (SELECT tid, lot_id, MIN(av) AS av, COUNT(*) AS n, MAX(IFF(won = 1, final_amount / budget, NULL)) AS win_ratio
         FROM h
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


def params(firm: str, buyer: str, cpv2: str, method: str, deadline: dt.datetime | None = None,
           asof: dt.datetime | None = None, region: str | None = None) -> dict:
    """Validated bound parameters for SQL. `deadline` is the lot's bid deadline (default: now); `asof` the cutoff."""
    if not (valid_code(firm) and valid_code(buyer)):
        raise ValueError("firm and buyer must be 8-digit EDRPOU codes")
    if method not in METHODS or not re.fullmatch(r"\d{2}", cpv2 or ""):
        raise ValueError("unknown procedure or CPV division")
    asof = asof or dt.datetime.now().replace(microsecond=0)
    deadline = deadline or asof
    if deadline < asof - dt.timedelta(days=1):
        raise ValueError("the deadline has passed")
    return {"firm": firm, "buyer": buyer, "cpv2": cpv2, "method": method, "asof": asof, "deadline": deadline,
            "prev_year": deadline.year - 1, "region": region or ""}


def assemble(row: dict, p: dict, budget: float) -> dict:
    """The engine's context dict from one result row (column names lower case)."""
    ctx = {"edrpou": p["firm"], "buyer_id": p["buyer"], "cpv2": p["cpv2"], "method": p["method"], "budget": float(budget),
           "region": row.get("region_used") or None, "buyer_kind": row.get("buyer_kind"),
           "m": p["deadline"].month, "y": p["deadline"].year}
    for k in NUMERIC:
        v = row.get(k)
        ctx[k] = float(v) if v is not None and v == v else None
    return ctx


def context(cursor_factory, firm: str, buyer: str, cpv2: str, method: str, budget: float,
            deadline: dt.datetime | None = None, asof: dt.datetime | None = None, region: str | None = None) -> dict:
    """Feature context for pricing one lot. `cursor_factory()` returns a Snowflake cursor (read-only use)."""
    p = params(firm, buyer, cpv2, method, deadline, asof, region)
    cur = cursor_factory()
    t0 = time.time()
    cur.execute(SQL, p)
    row = dict(zip([c[0].lower() for c in cur.description], cur.fetchone()))
    meta = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "asof": p["asof"].isoformat(),
            "deadline": p["deadline"].isoformat(), "history_through": str(row.get("history_through")), "table": BIDS}
    return {"context": assemble(row, p, budget), "meta": meta}


# freshness: how recent the source data are (the newest bid in the history table), not when the table was built
RECENCY_SQL = f"SELECT MAX(bid_date) AS data_through FROM {BIDS}"


def age_days(data_through, now: dt.datetime | None = None) -> float | None:
    if data_through is None:
        return None
    now = now or dt.datetime.now()
    return round((now - data_through).total_seconds() / 86400, 1)


def data_recency(cursor_factory) -> dict:
    cur = cursor_factory()
    cur.execute(RECENCY_SQL)
    through = cur.fetchone()[0]
    return {"data_through": str(through) if through else None, "age_days": age_days(through)}
