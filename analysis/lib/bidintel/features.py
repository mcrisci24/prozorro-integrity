# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Feature definitions for the bid models, shared by training, the dashboard and the API (one implementation).

Input: rows shaped like PROZORRO.DEV.MC_BIDV2_PIT_* (see analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py).
History, buyer and market inputs are counted only from outcomes that were public before the bid deadline. The price
input depends on the stage: `initial` is the bidder's own submission (known when it bids); `final` is the price after
any auction, which in auction procedures is set after the deadline and partly by rivals, so a final-price model is
conditional on the auction's outcome there and pre-bid only for price quotations (review 2026-11-30, leakage-1).
Learned constants (knots, category lists, shrinkage targets) live in a `params` dict fitted on training rows only and
saved inside the model bundle.

Families (protocol B1 section 4); each is self-contained, so dropping one in an ablation removes all of its
information (review 2026-11-30, protocol-3):
    price        log(price / budget) on a hinge basis
    tender       log budget, procedure, CPV division, region, buyer kind, month
    firm         bids, shrunken win and rejection rates overall, in the CPV division and in the region
    familiarity  bids with this buyer, shrunken win and rejection rates with this buyer (toward the firm's rate when
                 the firm family is present, else the overall rate), days since the last bid, new-to-buyer
    buyer        earlier lots, mean bidders, shrunken award and rejection rates
    market       last year's median winning ratio and mean bidders in the CPV division and procedure, and the price
                 relative to that median
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FAMILIES = ("price", "tender", "firm", "familiarity", "buyer", "market")
METHODS = ("priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
AUCTION_METHODS = ("aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
PSEUDO = {"firm": 10.0, "cpv": 10.0, "region": 10.0, "buyer_pair": 5.0, "buyer": 20.0}   # empirical-Bayes pseudo-counts


def price_column(stage: str) -> str:
    return {"final": "ratio_final", "initial": "ratio_initial"}[stage]


def fit_params(df: pd.DataFrame, stage: str, n_knots: int = 6, max_categories: int = 40) -> dict:
    """Constants learned from training rows only."""
    lr = np.log(df[price_column(stage)].astype(float).clip(0.05, 1.2))
    knots = np.unique(np.quantile(lr, np.linspace(0.1, 0.9, n_knots))).round(6).tolist()
    top = lambda c: df[c].astype("string").fillna("NA").value_counts().index[:max_categories].tolist()
    med = lambda c, d: float(pd.to_numeric(df[c], errors="coerce").dropna().median()) if df[c].notna().any() else d
    return {"stage": stage, "knots": knots, "base_win": float(df["won"].mean()),
            "base_reject": float(df["rejected"].mean()),
            "base_award": med("b_award_rate", 0.9), "base_buyer_reject": med("b_rejection_rate", 0.15),
            "mk_win_ratio": med("mk_win_ratio", 0.9), "mk_bidders": med("mk_bidders", 2.5),
            "cats": {"method": list(METHODS), "cpv2": top("cpv2"), "region": top("region"), "buyer_kind": top("buyer_kind")}}


def _num(df: pd.DataFrame, c: str, fill: float = 0.0) -> np.ndarray:
    return pd.to_numeric(df[c], errors="coerce").fillna(fill).to_numpy(dtype=float) if c in df else np.full(len(df), fill)


def _shrink(k, n, prior, a):
    return (k + a * prior) / (n + a)


def _log_ratio(df: pd.DataFrame, params: dict) -> np.ndarray:
    return np.log(np.clip(_num(df, price_column(params["stage"]), np.nan), 0.05, 1.2))


def _mk_ratio(df: pd.DataFrame, params: dict) -> np.ndarray:
    r = np.clip(_num(df, "mk_win_ratio", params["mk_win_ratio"]), 0.05, 1.2)
    return np.where(np.isfinite(r) & (r > 0), r, params["mk_win_ratio"])


def relative_price(df: pd.DataFrame, params: dict) -> np.ndarray:
    """log(price / budget) minus log(last year's median winning ratio): the B0c benchmark's axis."""
    return _log_ratio(df, params) - np.log(_mk_ratio(df, params))


def build(df: pd.DataFrame, params: dict, families=FAMILIES) -> pd.DataFrame:
    """Model matrix with named columns. `families` drops whole families for ablations."""
    out = {}
    lr = _log_ratio(df, params)
    if "price" in families:
        out["lr"] = lr
        for j, k in enumerate(params["knots"]):
            out[f"lr_h{j}"] = np.maximum(0.0, lr - k)
        if "market" in families:
            out["lr_rel"] = lr - np.log(_mk_ratio(df, params))
    if "tender" in families:
        out["log_budget"] = np.log10(np.clip(_num(df, "budget", 1.0), 1.0, None))
        m = _num(df, "m", 6)
        out["m_sin"], out["m_cos"] = np.sin(2 * np.pi * m / 12), np.cos(2 * np.pi * m / 12)
        for c in ("method", "cpv2", "region", "buyer_kind"):
            vals = df[c].astype("string").fillna("NA").to_numpy() if c in df else np.array(["NA"] * len(df))
            for v in params["cats"][c][1:]:            # the first category is the reference
                out[f"{c}={v}"] = (vals == v).astype(float)
    f_bids = _num(df, "f_bids")
    firm_rate = _shrink(_num(df, "f_wins"), f_bids, params["base_win"], PSEUDO["firm"])
    firm_rej = _shrink(_num(df, "f_rejected"), f_bids, params["base_reject"], PSEUDO["firm"])
    if "firm" in families:
        fc, fr = _num(df, "fc_bids"), _num(df, "fr_bids")
        out["log_f_bids"] = np.log1p(f_bids)
        out["f_win_rate"] = firm_rate
        out["f_rej_rate"] = firm_rej
        out["log_fc_bids"] = np.log1p(fc)
        out["fc_win_rate"] = _shrink(_num(df, "fc_wins"), fc, firm_rate, PSEUDO["cpv"])
        out["fc_rej_rate"] = _shrink(_num(df, "fc_rejected"), fc, firm_rej, PSEUDO["cpv"])
        out["log_fr_bids"] = np.log1p(fr)
        out["fr_win_rate"] = _shrink(_num(df, "fr_wins"), fr, firm_rate, PSEUDO["region"])
        out["fr_rej_rate"] = _shrink(_num(df, "fr_rejected"), fr, firm_rej, PSEUDO["region"])
    if "familiarity" in families:
        fb_bids = _num(df, "fb_bids")
        win_prior = firm_rate if "firm" in families else params["base_win"]
        rej_prior = firm_rej if "firm" in families else params["base_reject"]
        out["log_fb_bids"] = np.log1p(fb_bids)
        out["fb_win_rate"] = _shrink(_num(df, "fb_wins"), fb_bids, win_prior, PSEUDO["buyer_pair"])
        out["fb_rej_rate"] = _shrink(_num(df, "fb_rejected"), fb_bids, rej_prior, PSEUDO["buyer_pair"])
        days = _num(df, "fb_days_since", np.nan)
        out["fb_new"] = (fb_bids == 0).astype(float)
        out["log_fb_days"] = np.where(np.isfinite(days), np.log1p(np.clip(days, 0, None)), 0.0)
    if "buyer" in families:
        b_lots = _num(df, "b_lots")
        out["log_b_lots"] = np.log1p(b_lots)
        bmb = _num(df, "b_mean_bidders", np.nan)
        fallback = _num(df, "mk_bidders", params["mk_bidders"]) if "market" in families else np.full(len(df), params["mk_bidders"])
        out["b_mean_bidders"] = np.where(np.isfinite(bmb), bmb, fallback)
        out["b_award_rate"] = _shrink(_num(df, "b_award_rate") * b_lots, b_lots, params["base_award"], PSEUDO["buyer"])
        out["b_rej_rate"] = _shrink(_num(df, "b_rejection_rate") * b_lots, b_lots, params["base_buyer_reject"], PSEUDO["buyer"])
    if "market" in families:
        out["log_mk_ratio"] = np.log(_mk_ratio(df, params))
        out["mk_bidders"] = _num(df, "mk_bidders", params["mk_bidders"])
    X = pd.DataFrame(out, index=df.index)
    return X.replace([np.inf, -np.inf], 0.0).fillna(0.0)


def expected_rivals(df: pd.DataFrame, params: dict) -> np.ndarray:
    """Expected number of rival bids from buyer history, else the market (never the actual count)."""
    bmb = _num(df, "b_mean_bidders", np.nan)
    mkb = _num(df, "mk_bidders", params["mk_bidders"])
    lam = np.where(np.isfinite(bmb) & (_num(df, "b_lots") >= 5), bmb, mkb) - 1.0
    return np.clip(lam, 0.05, 20.0)
