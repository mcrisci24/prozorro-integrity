# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Bid recommendation engine: price curve, historical support, expected profit, stability and product state.

    expected profit(b) = P(win | b, context) x (b - cost) - bid preparation cost

The curve is observational. Firms choose their prices strategically, so it shows how bids like this one have fared
at each price, not the causal effect of changing a bid. Protocol B1 section 7 sets what may be shown:

    ranking gate failed        benchmarks_only   historical benchmarks, no model output
    calibration gate failed    relative_only     where a price sits among comparable bids; no probabilities, no profit
    price outside support      extrapolation     abstain: fewer than 200 comparable bids, or outside their 5th-95th pct
    no cost given              explore           probabilities by price, no recommendation
    no positive feasible price no_bid            expected profit is not positive anywhere inside the constraints
    optimum moves > 2 points   range             across the alternative models and calibrations: a range, not a price
    optimum moves > 10 points  unstable          abstain
    otherwise                  recommend
Cost and competition sensitivity are reported next to the result and never change the state.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import features as F
from . import model as M

GRID = np.round(np.linspace(0.50, 1.00, 101), 4)     # price / budget, half-point steps
QUANTILES = (1, 5, 25, 50, 75, 95, 99)               # stored support quantiles, percent
MIN_SUPPORT = 200
STABLE_PP, UNSTABLE_PP = 2.0, 10.0


def budget_band(budget: float) -> int:
    return int(np.clip(np.floor(np.log10(max(float(budget), 1.0))), 3, 8))


def support_key(context: dict) -> str:
    return f"{context.get('cpv2')}|{context.get('method')}|{budget_band(context.get('budget', 1.0))}"


def context_frame(context: dict, ratios: np.ndarray, stage: str) -> pd.DataFrame:
    """One row per candidate price; every other field comes from the context."""
    df = pd.DataFrame([context] * len(ratios))
    df[F.price_column(stage)] = ratios
    return df


def curve(bundle: dict, context: dict, ratios: np.ndarray = GRID) -> np.ndarray:
    return M.predict(bundle, context_frame(context, ratios, bundle["params"]["stage"]))


def scenario(context: dict, competition: float) -> dict:
    """Scale the expected number of rivals (bidders minus one) by `competition`."""
    c = dict(context)
    for k in ("b_mean_bidders", "mk_bidders"):
        v = c.get(k)
        if v is not None and np.isfinite(float(v)):
            c[k] = 1.0 + max(float(v) - 1.0, 0.0) * competition
    return c


def support(bundle: dict, context: dict, ratios: np.ndarray = GRID) -> dict:
    """Comparable bids: same CPV division, procedure and budget band (B1). No pooling across cells."""
    key = support_key(context)
    row = bundle.get("support", {}).get(key)
    if not row or row["n"] < MIN_SUPPORT:
        return {"key": key, "n": int(row["n"]) if row else 0, "q": row["q"] if row else None,
                "inside": np.zeros(len(ratios), bool)}
    q = row["q"]
    inside = (ratios >= q[QUANTILES.index(5)]) & (ratios <= q[QUANTILES.index(95)])
    return {"key": key, "n": int(row["n"]), "q": q, "inside": inside}


def percentile_among_comparable(sup: dict, ratios: np.ndarray) -> np.ndarray | None:
    """Approximate percentile of each price among comparable bids (from the stored quantiles); lower = cheaper."""
    if sup.get("q") is None:
        return None
    return np.interp(ratios, sup["q"], QUANTILES, left=0.0, right=100.0)


def benchmarks(bundle: dict, context: dict, ratios: np.ndarray = GRID) -> dict:
    """B0b (1 / (1 + expected rivals)) and B0c (training win rate by price relative to last year's median)."""
    df = context_frame(context, ratios, bundle["params"]["stage"])
    lam = float(F.expected_rivals(df.iloc[:1], bundle["params"])[0])
    out = {"expected_rivals": lam, "b0b": 1.0 / (1.0 + lam)}
    pb = bundle.get("price_bins")
    if pb:
        rel = F.build(df, bundle["params"], ("price",))["lr_rel"].to_numpy()
        i = np.clip(np.searchsorted(pb["edges"], rel, side="right") - 1, 0, len(pb["win_rate"]) - 1)
        out["b0c"] = np.asarray(pb["win_rate"])[i]
        out["b0c_n"] = np.asarray(pb["n"])[i]
    return out


def optimize(ratios: np.ndarray, p: np.ndarray, budget: float, cost: float | None, prep_cost: float = 0.0,
             min_margin: float | None = None, min_p: float | None = None, allowed: np.ndarray | None = None) -> dict:
    """Expected-profit table and the best feasible price. Without a cost there is no optimum."""
    bid = ratios * budget
    out = {"bid": bid, "p": p, "best": None}
    if cost is None:
        return dict(out, reason="no cost given")
    margin = (bid - cost) / np.maximum(bid, 1e-9)
    ep = p * (bid - cost) - prep_cost
    ok = (bid <= budget) & (bid > cost)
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
    near = ok & (ep >= ep[i] - 0.05 * abs(ep[i]))       # prices within 5% of the best expected profit
    return dict(out, best=i, best_ratio=float(ratios[i]), best_bid=float(bid[i]), best_p=float(p[i]),
                best_expected_profit=float(ep[i]), near_ratio=(float(ratios[near].min()), float(ratios[near].max())),
                reason="ok")


def _best_ratio(bundle, context, budget, cost, prep_cost, allowed, min_margin=None, min_p=None):
    o = optimize(GRID, curve(bundle, context), budget, cost, prep_cost, min_margin, min_p, allowed)
    return o["best_ratio"] if o["best"] is not None else None


def model_stability(bundles: list[dict], context: dict, budget: float, cost: float, prep_cost: float,
                    allowed: np.ndarray, min_margin=None, min_p=None) -> dict:
    """The recommendation gate: spread of the optimum across alternative models and calibrations (points of budget)."""
    bests = [_best_ratio(b, context, budget, cost, prep_cost, allowed, min_margin, min_p) for b in bundles]
    found = [x for x in bests if x is not None]
    if len(found) < len(bests):
        return {"bests": bests, "spread_pp": None, "agree_on_bidding": False}
    spread = 100 * (max(found) - min(found))
    return {"bests": bests, "min": min(found), "max": max(found), "spread_pp": spread, "agree_on_bidding": True}


def sensitivity(bundle: dict, context: dict, budget: float, cost: float, prep_cost: float, allowed: np.ndarray,
                cost_steps=(-0.10, -0.05, 0.05, 0.10), competition=(0.5, 2.0)) -> dict:
    """Optimum under other costs and competition levels (reported, never gating)."""
    return {"cost": {f"{s:+.0%}": _best_ratio(bundle, context, budget, cost * (1 + s), prep_cost, allowed) for s in cost_steps},
            "competition": {f"x{k:g}": _best_ratio(bundle, scenario(context, k), budget, cost, prep_cost, allowed)
                            for k in competition}}


def recommend(bundle: dict, context: dict, cost: float | None = None, prep_cost: float = 0.0,
              min_margin: float | None = None, min_p: float | None = None,
              alternatives: list[dict] | None = None) -> dict:
    """Everything the tools show for one opportunity, with the product state set by the gates."""
    gates = bundle.get("gates", {})
    budget = float(context["budget"])
    sup = support(bundle, context)
    out = {"grid": GRID, "budget": budget, "support": sup, "benchmarks": benchmarks(bundle, context),
           "percentile": percentile_among_comparable(sup, GRID), "gates": gates}
    if not gates.get("ranking", False):
        return dict(out, state="benchmarks_only")
    if not gates.get("calibration", False):
        return dict(out, state="relative_only")
    p = curve(bundle, context)
    out.update(p=p, scenarios={f"x{k:g}": curve(bundle, scenario(context, k)) for k in (0.5, 1.0, 2.0)})
    if not sup["inside"].any():
        return dict(out, state="extrapolation")
    if cost is None:
        return dict(out, state="explore")
    opt = optimize(GRID, p, budget, cost, prep_cost, min_margin, min_p, allowed=sup["inside"])
    out["optimum"] = opt
    if opt["best"] is None:
        return dict(out, state="no_bid")
    out["sensitivity"] = sensitivity(bundle, context, budget, cost, prep_cost, sup["inside"])
    stab = model_stability([bundle] + list(alternatives or []), context, budget, cost, prep_cost, sup["inside"],
                           min_margin, min_p)
    out["stability"] = stab
    if not alternatives:
        return dict(out, state="range", note="no alternative models loaded: stability not checked")
    if not stab["agree_on_bidding"]:
        return dict(out, state="unstable", note="the alternative models disagree on whether a profitable price exists")
    if stab["spread_pp"] <= STABLE_PP:
        return dict(out, state="recommend")
    if stab["spread_pp"] <= UNSTABLE_PP:
        return dict(out, state="range")
    return dict(out, state="unstable")
