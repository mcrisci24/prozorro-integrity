"""Bid pricing: the chance of winning one lot at each price and the expected-profit-best price for the caller's cost.

The same engine as the analysis (analysis/lib/bidintel): features, model bundles, optimizer and the gate-driven product
state (benchmarks_only, relative_only, conditional_auction, extrapolation, explore, no_bid, range, unstable,
recommend). Models are read from data/gold/bid/models/<run>/, written by
analysis/studies/14_bid_intelligence/fit_validate.py; data/gold/bid/models/current.json names the run per price stage.

Estimates from public Prozorro history. They are not the effect of changing a price; expected profits are simulated
from the cost the caller supplies, never realized results. Numbers a failed gate withholds are absent from the
response, and only the `recommend` state carries a single best price.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import threading

import numpy as np

from app.config import settings

sys.path.insert(0, str(settings().repo_root / "analysis"))
from lib.bidintel import engine as E  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import history as H  # noqa: E402
from lib.bidintel import model as M  # noqa: E402

_lock = threading.Lock()
_bundles: dict[tuple, tuple] = {}


class NotAvailable(Exception):
    """No validated model run, or the requested stage is not in it."""


def _root():
    return settings().gold / "bid" / "models"


def _pointer() -> dict:
    p = _root() / "current.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def bundles(stage: str):
    cur = _pointer()
    if stage not in cur:
        raise NotAvailable(f"no validated {stage}-price model yet; run analysis/studies/14_bid_intelligence/fit_validate.py")
    key = (cur[stage]["run"], stage)
    with _lock:
        if key not in _bundles:
            _bundles[key] = M.load_run(_root() / cur[stage]["run"], stage)
        return _bundles[key]


def default_stage(method: str) -> str:
    """Price quotations have no auction, so their final price is the submitted one; auctions price the submission."""
    cur = _pointer()
    if method in F.AUCTION_METHODS and "initial" in cur:
        return "initial"
    return "final" if "final" in cur else "initial"


def status() -> dict:
    cur = _pointer()
    out = {"stages": {}, "methods": list(H.METHODS), "auction_methods": list(F.AUCTION_METHODS),
           "note": "estimates from public history; not causal; expected profits are simulated"}
    for stage in cur:
        try:
            primary, alts = bundles(stage)
        except (NotAvailable, FileNotFoundError) as e:
            out["stages"][stage] = {"available": False, "reason": str(e)}
            continue
        out["stages"][stage] = {"available": True, "run": cur[stage]["run"], "model": primary.get("name"),
                                "calibration": primary.get("calibration", {}).get("kind"), "gates": primary.get("gates"),
                                "gates_set_by": primary.get("gates_set_by"), "evaluation": primary.get("evaluation_summary",
                                                                                                    primary.get("holdout_summary")),
                                "trained_window": primary.get("trained_window"), "alternatives": len(alts),
                                "created": primary.get("created")}
    return out


def _clean(v):
    if isinstance(v, np.ndarray):
        return [None if not np.isfinite(x) else round(float(x), 6) for x in v.astype(float)]
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def price(firm: str, buyer: str, cpv2: str, method: str, budget: float, stage: str | None = None, cost: float | None = None,
          prep_cost: float = 0.0, min_margin: float | None = None, min_p: float | None = None,
          deadline: dt.datetime | None = None, budget_includes_vat: bool | None = None, vat_payer: bool | None = None,
          query=None) -> dict:
    """One lot. `query(sql, params)` returns a DataFrame (the pooled warehouse client in production)."""
    if budget <= 0:
        raise ValueError("budget must be positive")
    stage = stage or default_stage(method)
    primary, alts = bundles(stage)
    p = H.params(firm, buyer, cpv2, method, deadline)
    if query is None:
        from app.warehouse.snowflake import wh
        query = lambda sql, prm=None: wh().query(sql, prm, tag="bid_context")  # noqa: E731
    df = query(H.SQL, p)
    ctx = H.assemble(df.iloc[0].to_dict() if len(df) else {}, p, budget)
    rec = query(H.RECENCY_SQL, None)
    through = rec.iloc[0, 0] if len(rec) else None
    age = H.age_days(through.to_pydatetime() if hasattr(through, "to_pydatetime") else through)
    res = E.recommend(primary, ctx, cost=cost, prep_cost=prep_cost, min_margin=min_margin, min_p=min_p, alternatives=alts,
                      budget_includes_vat=budget_includes_vat, vat_payer=vat_payer, data_age_days=age)
    sup = res["support"]
    out = {"state": res["state"], "stage": stage, "method": method, "budget": budget, "price_to_budget": _clean(res["grid"]),
           "support": {"cell": sup["key"], "comparable_bids": sup["n"], "minimum": E.MIN_SUPPORT,
                       "quantiles_pct": list(E.QUANTILES), "quantiles": sup.get("q"), "inside": _clean(sup["inside"].astype(float))},
           "benchmarks": _clean(res["benchmarks"]), "percentile_among_comparable": _clean(res.get("percentile")),
           "gates": primary.get("gates"), "revenue_factor": res["revenue_factor"], "warnings": res["warnings"],
           "freshness": {"data_through": str(through) if through is not None else None, "age_days": age,
                         "stale": age is not None and age > E.STALE_DAYS},
           "model": {"run": _pointer()[stage]["run"], "name": primary.get("name"),
                     "calibration": primary.get("calibration", {}).get("kind")},
           "context": {k: ctx.get(k) for k in ("f_bids", "f_wins", "fb_bids", "fb_wins", "b_lots", "b_mean_bidders",
                                               "mk_win_ratio", "mk_bidders", "region", "buyer_kind")},
           "deadline": p["deadline"].isoformat(),
           "disclaimer": "estimates from public Prozorro history; not the effect of changing a price; expected profits simulated"}
    for k in ("p", "scenarios", "note", "reason", "range", "stability", "optimum", "sensitivity"):
        if k in res and res[k] is not None:
            out["p_win" if k == "p" else k] = _clean(res[k])
    if res.get("expected_profit") is not None:
        out["expected_profit_simulated"] = _clean(res["expected_profit"])
    return out
