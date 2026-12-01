# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Bid recommendation engine: price curve, historical support, expected profit, stability and product state.

    expected profit(b) = P(win | b, context) x (net revenue(b) - cost) - bid preparation cost
    net revenue(b) = b x revenue_factor      (1 / 1.2 when the budget includes VAT that the bidder must pay)

The curve is observational. Firms choose their prices strategically, so it shows how bids like this one have fared
at each price, not the causal effect of changing a bid. What may be shown is set by protocol B1 (v2) section 7:

    ranking gate failed             benchmarks_only      historical benchmarks, no model output
    calibration gate failed, or the
      procedure was not validated   relative_only        where a price sits among comparable bids; no probabilities
    final price, auction procedure  conditional_auction  the curve is conditional on how the auction ends; use the
                                                         initial-submission stage to price a bid
    no comparable support           extrapolation        abstain: under 200 comparable bids
    no cost given                   explore              probabilities by price, no recommendation
    no positive feasible price      no_bid               expected profit is not positive inside the constraints
    optimum moves > 2 points, or
      sits at the edge of support   range                a range of prices, no single price
    optimum moves > 10 points       unstable             abstain
    otherwise                       recommend            one price, its chance, its simulated expected profit
Cost and competition sensitivity are reported with a recommendation and never change the state. Only the
`recommend` state carries a single best price (review 2026-11-30, engine-1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import features as F
from . import model as M

GRID = np.round(np.linspace(0.50, 1.00, 101), 4)     # fallback grid (price / budget) when there is no support
QUANTILES = (1, 5, 25, 50, 75, 95, 99)               # stored support quantiles, percent
MIN_SUPPORT = 200
STABLE_PP, UNSTABLE_PP = 2.0, 10.0
VAT_RATE = 0.20
STALE_DAYS = 14


def budget_band(budget: float) -> int:
    return int(np.clip(np.floor(np.log10(max(float(budget), 1.0))), 3, 8))


def support_key(context: dict) -> str:
    return f"{context.get('cpv2')}|{context.get('method')}|{budget_band(context.get('budget', 1.0))}"


def revenue_factor(budget_includes_vat: bool | None, vat_payer: bool | None) -> float:
    """Share of the bid price the bidder keeps: a VAT payer on a VAT-inclusive budget passes the VAT on."""
    return 1.0 / (1.0 + VAT_RATE) if (budget_includes_vat and vat_payer) else 1.0


def context_frame(context: dict, ratios: np.ndarray, stage: str) -> pd.DataFrame:
    """One row per candidate price; every other field comes from the context."""
    df = pd.DataFrame([context] * len(ratios))
    df[F.price_column(stage)] = ratios
    return df


def curve(bundle: dict, context: dict, ratios: np.ndarray) -> np.ndarray:
    return M.predict(bundle, context_frame(context, ratios, bundle["params"]["stage"]))


def scenario(context: dict, competition: float, params: dict | None = None) -> dict:
    """Scale the expected number of rivals (bidders minus one) by `competition`; missing counts take the market prior."""
    c = dict(context)
    if competition == 1.0:
        return c
    prior = (params or {}).get("mk_bidders")
    for k in ("b_mean_bidders", "mk_bidders"):
        v = c.get(k)
        if v is None or not np.isfinite(float(v)):
            v = c.get("mk_bidders") if k == "b_mean_bidders" and c.get("mk_bidders") is not None else prior
        if v is not None and np.isfinite(float(v)):
            c[k] = 1.0 + max(float(v) - 1.0, 0.0) * competition
    return c


def support(bundle: dict, context: dict) -> dict:
    """Comparable bids: same CPV division, procedure and budget band (B1). No pooling across cells."""
    key = support_key(context)
    row = bundle.get("support", {}).get(key)
    return {"key": key, "n": int(row["n"]) if row else 0, "q": row["q"] if row else None}


def grid_for(sup: dict) -> np.ndarray:
    """Candidate prices across the comparable bids' range (1st to 99th percentile, capped at the budget)."""
    if sup.get("q") is None:
        return GRID
    lo = max(0.05, float(sup["q"][0]))
    hi = min(1.0, max(float(sup["q"][-1]), lo + 0.02))
    return np.round(np.linspace(lo, hi, 101), 4)


def inside_support(sup: dict, ratios: np.ndarray) -> np.ndarray:
    if sup.get("q") is None or sup["n"] < MIN_SUPPORT:
        return np.zeros(len(ratios), bool)
    q = sup["q"]
    return (ratios >= q[QUANTILES.index(5)]) & (ratios <= q[QUANTILES.index(95)])


def percentile_among_comparable(sup: dict, ratios: np.ndarray) -> np.ndarray | None:
    """Approximate percentile of each price among comparable bids (from the stored quantiles); lower = cheaper."""
    if sup.get("q") is None:
        return None
    return np.interp(ratios, sup["q"], QUANTILES, left=0.0, right=100.0)


def benchmarks(bundle: dict, context: dict, ratios: np.ndarray) -> dict:
    """B0b (1 / (1 + expected rivals)) and B0c (training win rate by price relative to last year's median)."""
    df = context_frame(context, ratios, bundle["params"]["stage"])
    lam = float(F.expected_rivals(df.iloc[:1], bundle["params"])[0])
    out = {"expected_rivals": lam, "b0b": 1.0 / (1.0 + lam)}
    pb = bundle.get("price_bins")
    if pb:
        rel = F.relative_price(df, bundle["params"])
        i = np.clip(np.searchsorted(pb["edges"], rel, side="right") - 1, 0, len(pb["win_rate"]) - 1)
        out["b0c"] = np.asarray(pb["win_rate"])[i]
        out["b0c_n"] = np.asarray(pb["n"])[i]
    return out


def optimize(ratios: np.ndarray, p: np.ndarray, budget: float, cost: float | None, prep_cost: float = 0.0,
             min_margin: float | None = None, min_p: float | None = None, allowed: np.ndarray | None = None,
             rev_factor: float = 1.0) -> dict:
    """Expected-profit table and the best feasible price. Without a cost there is no optimum."""
    bid = ratios * budget
    out = {"bid": bid, "p": p, "best": None}
    if cost is None:
        return dict(out, reason="no cost given")
    net = bid * rev_factor
    margin = (net - cost) / np.maximum(net, 1e-9)
    ep = p * (net - cost) - prep_cost
    ok = (bid <= budget) & (net > cost)
    if min_margin is not None:
        ok &= margin >= min_margin
    if min_p is not None:
        ok &= p >= min_p
    if allowed is not None:
        ok &= allowed
    out.update(margin=margin, expected_profit=ep, feasible=ok)
    if not ok.any():
        return dict(out, reason="no price satisfies the constraints inside historical support")
    i = int(np.argmax(np.where(ok, ep, -np.inf)))
    if ep[i] <= 0:
        return dict(out, reason="expected profit is not positive at any feasible price")
    idx = np.flatnonzero(ok)
    near = ok & (ep >= ep[i] - 0.05 * abs(ep[i]))       # prices within 5% of the best expected profit
    return dict(out, best=i, best_ratio=float(ratios[i]), best_bid=float(bid[i]), best_p=float(p[i]),
                best_expected_profit=float(ep[i]), best_margin=float(margin[i]),
                near_ratio=(float(ratios[near].min()), float(ratios[near].max())),
                boundary=bool(i in (idx.min(), idx.max())), reason="ok")


def _best_ratio(bundle, context, ratios, budget, cost, prep_cost, allowed, min_margin=None, min_p=None, rev_factor=1.0):
    o = optimize(ratios, curve(bundle, context, ratios), budget, cost, prep_cost, min_margin, min_p, allowed, rev_factor)
    return o["best_ratio"] if o["best"] is not None else None


def model_stability(bundles: list[dict], context: dict, ratios, budget: float, cost: float, prep_cost: float,
                    allowed: np.ndarray, min_margin=None, min_p=None, rev_factor=1.0) -> dict:
    """The recommendation gate: spread of the optimum across alternative models and calibrations (points of budget)."""
    bests = [_best_ratio(b, context, ratios, budget, cost, prep_cost, allowed, min_margin, min_p, rev_factor) for b in bundles]
    found = [x for x in bests if x is not None]
    if len(found) < len(bests):
        return {"bests": bests, "spread_pp": None, "agree_on_bidding": False}
    spread = 100 * (max(found) - min(found))
    return {"bests": bests, "min": min(found), "max": max(found), "spread_pp": spread, "agree_on_bidding": True}


def sensitivity(bundle: dict, context: dict, ratios, budget: float, cost: float, prep_cost: float, allowed: np.ndarray,
                min_margin=None, min_p=None, rev_factor=1.0, cost_steps=(-0.10, -0.05, 0.05, 0.10), competition=(0.5, 2.0)) -> dict:
    """Optimum under other costs and competition levels, with the user's constraints (reported, never gating)."""
    args = dict(min_margin=min_margin, min_p=min_p, rev_factor=rev_factor)
    params = bundle["params"]
    return {"cost": {f"{s:+.0%}": _best_ratio(bundle, context, ratios, budget, cost * (1 + s), prep_cost, allowed, **args) for s in cost_steps},
            "competition": {f"x{k:g}": _best_ratio(bundle, scenario(context, k, params), ratios, budget, cost, prep_cost, allowed, **args)
                            for k in competition}}


def recommend(bundle: dict, context: dict, cost: float | None = None, prep_cost: float = 0.0,
              min_margin: float | None = None, min_p: float | None = None, alternatives: list[dict] | None = None,
              budget_includes_vat: bool | None = None, vat_payer: bool | None = None,
              data_age_days: float | None = None) -> dict:
    """Everything the tools show for one opportunity, with the product state set by the gates."""
    gates = bundle.get("gates", {})
    stage = bundle["params"]["stage"]
    budget = float(context["budget"])
    sup = support(bundle, context)
    grid = grid_for(sup)
    sup["inside"] = inside_support(sup, grid)
    rf = revenue_factor(budget_includes_vat, vat_payer)
    warnings = []
    if data_age_days is not None and data_age_days > STALE_DAYS:
        warnings.append(f"history is {data_age_days:.0f} days old (more than {STALE_DAYS})")
    out = {"grid": grid, "budget": budget, "stage": stage, "support": sup, "benchmarks": benchmarks(bundle, context, grid),
           "percentile": percentile_among_comparable(sup, grid), "gates": gates, "revenue_factor": rf, "warnings": warnings}
    if not gates.get("ranking", False):
        return dict(out, state="benchmarks_only")
    if not gates.get("calibration", False) or context.get("method") in gates.get("unvalidated_procedures", []):
        return dict(out, state="relative_only")
    params = bundle["params"]
    p = curve(bundle, context, grid)
    out.update(p=p, scenarios={f"x{k:g}": curve(bundle, scenario(context, k, params), grid) for k in (0.5, 1.0, 2.0)})
    if stage == "final" and context.get("method") in F.AUCTION_METHODS:
        return dict(out, state="conditional_auction",
                    note="in an auction the final price is set after the deadline, partly by rivals: this curve is "
                         "conditional on how the auction ends; price the bid with the initial-submission stage")
    if not sup["inside"].any():
        return dict(out, state="extrapolation")
    if cost is None:
        return dict(out, state="explore")
    if not gates.get("recommendation", False):           # B1 v3 7B: price recommendations have their own release gate
        return dict(out, state="explore", note="probabilities are released for this model; price recommendations are not")
    opt = optimize(grid, p, budget, cost, prep_cost, min_margin, min_p, allowed=sup["inside"], rev_factor=rf)
    out["expected_profit"] = opt.get("expected_profit")
    if opt["best"] is None:
        return dict(out, state="no_bid", reason=opt["reason"])
    stab = model_stability([bundle] + list(alternatives or []), context, grid, budget, cost, prep_cost, sup["inside"],
                           min_margin, min_p, rf)
    out["stability"] = {k: v for k, v in stab.items() if k != "bests"}
    if alternatives and not stab["agree_on_bidding"]:
        return dict(out, state="unstable", note="the alternative models disagree on whether a profitable price exists")
    lo, hi = opt["near_ratio"]
    if alternatives:
        lo, hi = min(lo, stab["min"]), max(hi, stab["max"])
    rng = {"lo": lo, "hi": hi}
    if not alternatives:
        return dict(out, state="range", range=dict(rng, why="no alternative models loaded: stability not checked"))
    if stab["spread_pp"] > UNSTABLE_PP:
        return dict(out, state="unstable", note=f"the best price moves {stab['spread_pp']:.1f} points across models")
    if stab["spread_pp"] > STABLE_PP:
        return dict(out, state="range", range=dict(rng, why=f"the best price moves {stab['spread_pp']:.1f} points across models"))
    if opt["boundary"]:
        return dict(out, state="range", range=dict(rng, why="the best price sits at the edge of typical prices"))
    out["optimum"] = {k: opt[k] for k in ("best_ratio", "best_bid", "best_p", "best_expected_profit", "best_margin", "near_ratio")}
    out["sensitivity"] = sensitivity(bundle, context, grid, budget, cost, prep_cost, sup["inside"], min_margin, min_p, rf)
    return dict(out, state="recommend")
