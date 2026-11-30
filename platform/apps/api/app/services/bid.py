"""Bid pricing: the chance of winning one lot at each price and the expected-profit-best price for the caller's cost.

The same engine as the analysis and the dashboard (analysis/lib/bidintel): features, model bundles, optimizer and
the gate-driven product state (benchmarks only, relative only, extrapolation, explore, no bid, range, unstable,
recommend). Models are read from data/gold/bid/models/<run>/, written by
analysis/studies/14_bid_intelligence/fit_validate.py; the pointer data/gold/bid/models/current.json names the run.

Estimates from public Prozorro history. They are not the effect of changing a price, and expected profits are
simulated from the cost the caller supplies, never realized results. When a gate failed, the absolute numbers it
withholds are not in the response at all.
"""
from __future__ import annotations

import json
import sys
import threading

import numpy as np

from app.config import settings

sys.path.insert(0, str(settings().repo_root / "analysis"))
from lib.bidintel import engine as E  # noqa: E402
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
        raise NotAvailable(f"no validated {stage}-price model; run analysis/studies/14_bid_intelligence/fit_validate.py")
    key = (cur[stage]["run"], stage)
    with _lock:
        if key not in _bundles:
            _bundles[key] = M.load_run(_root() / cur[stage]["run"], stage)
        return _bundles[key]


def status() -> dict:
    cur = _pointer()
    out = {"stages": {}, "note": "estimates from public history; not causal; expected profits are simulated"}
    for stage in cur:
        try:
            primary, alts = bundles(stage)
        except (NotAvailable, FileNotFoundError) as e:
            out["stages"][stage] = {"available": False, "reason": str(e)}
            continue
        out["stages"][stage] = {"available": True, "run": cur[stage]["run"], "model": primary.get("name"),
                                "calibration": primary.get("calibration", {}).get("kind"), "gates": primary.get("gates"),
                                "holdout": primary.get("holdout_summary"), "trained_window": primary.get("trained_window"),
                                "alternatives": len(alts), "created": primary.get("created")}
    return out


def _clean(v):
    if isinstance(v, np.ndarray):
        return [None if not np.isfinite(x) else round(float(x), 6) for x in v.astype(float)]
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def price(firm: str, buyer: str, cpv2: str, method: str, budget: float, stage: str = "final", cost: float | None = None,
          prep_cost: float = 0.0, min_margin: float | None = None, min_p: float | None = None, query=None) -> dict:
    """One lot. `query(sql, params)` returns a DataFrame (the pooled warehouse client in production)."""
    if budget <= 0:
        raise ValueError("budget must be positive")
    primary, alts = bundles(stage)
    p = H.params(firm, buyer, cpv2, method)
    if query is None:
        from app.warehouse.snowflake import wh
        query = lambda sql, prm: wh().query(sql, prm, tag="bid_context")  # noqa: E731
    df = query(H.SQL, p)
    ctx = H.assemble(df.iloc[0].to_dict() if len(df) else {}, p, budget)
    res = E.recommend(primary, ctx, cost=cost, prep_cost=prep_cost, min_margin=min_margin, min_p=min_p, alternatives=alts)
    sup = res["support"]
    out = {"state": res["state"], "stage": stage, "budget": budget, "price_to_budget": _clean(res["grid"]),
           "support": {"cell": sup["key"], "comparable_bids": sup["n"], "minimum": E.MIN_SUPPORT,
                       "quantiles_pct": list(E.QUANTILES), "quantiles": sup.get("q"), "inside": _clean(sup["inside"].astype(float))},
           "benchmarks": _clean(res["benchmarks"]), "percentile_among_comparable": _clean(res.get("percentile")),
           "gates": primary.get("gates"), "model": {"run": _pointer()[stage]["run"], "name": primary.get("name"),
                                                    "calibration": primary.get("calibration", {}).get("kind")},
           "context": {k: ctx.get(k) for k in ("f_bids", "f_wins", "fb_bids", "fb_wins", "b_lots", "b_mean_bidders",
                                               "mk_win_ratio", "mk_bidders", "region", "buyer_kind")},
           "note": "estimates from public Prozorro history; not the effect of changing a price; expected profits simulated"}
    for k in ("p", "scenarios", "sensitivity", "stability", "note"):
        if k in res:
            out[k if k != "p" else "p_win"] = _clean(res[k])
    if "optimum" in res:
        o = res["optimum"]
        out["optimum"] = _clean({k: o.get(k) for k in ("best_ratio", "best_bid", "best_p", "best_expected_profit", "near_ratio", "reason")})
        if "expected_profit" in o:
            out["expected_profit_simulated"] = _clean(o["expected_profit"])
    return out
