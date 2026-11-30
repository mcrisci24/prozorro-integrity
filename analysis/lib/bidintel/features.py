# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Feature definitions for the bid models, shared by training, the dashboard and the API (one implementation).

Input: rows shaped like PROZORRO.DEV.MC_BIDV2_PIT_* (see analysis/studies/14_bid_intelligence/build_bid_dataset_v2.py).
Every input is known at the bid deadline. Learned constants (knots, category lists, shrinkage targets) live in a
`params` dict that is fitted on training rows only and saved inside the model bundle.

Families (protocol B1, section 4):
    price        log(price / budget) on a hinge basis; price relative to last year's median winning ratio
    tender       log budget, procedure, CPV division, region, buyer kind, month
    firm         bids, shrunken win and rejection rates overall; bids and shrunken win rate in the CPV division; region bids
    familiarity  bids with this buyer, shrunken win and rejection rates with this buyer, days since the last bid, new-to-buyer
    buyer        earlier lots, mean bidders, shrunken award and rejection rates
    market       last year's median winning ratio and mean bidders in the CPV division and procedure
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FAMILIES = ("price", "tender", "firm", "familiarity", "buyer", "market")
METHODS = ("priceQuotation", "aboveThreshold", "belowThreshold", "aboveThresholdUA", "aboveThresholdEU")
PSEUDO = {"firm": 10.0, "cpv": 10.0, "buyer_pair": 5.0, "buyer": 20.0}   # empirical-Bayes pseudo-counts


def price_column(stage: str) -> str:
    return {"final": "ratio_final", "initial": "ratio_initial"}[stage]


def fit_params(df: pd.DataFrame, stage: str, n_knots: int = 6, max_categories: int = 40) -> dict:
    """Constants learned from training rows only."""
    lr = np.log(df[price_column(stage)].astype(float).clip(0.05, 1.2))
    knots = np.unique(np.quantile(lr, np.linspace(0.1, 0.9, n_knots))).round(6).tolist()
    top = lambda c: df[c].astype("string").fillna("NA").value_counts().index[:max_categories].tolist()
    return {"stage": stage, "knots": knots, "base_win": float(df["won"].mean()),
            "base_reject": float(df["rejected"].mean()),
            "base_award": float(pd.to_numeric(df["b_award_rate"], errors="coerce").dropna().median()) if df["b_award_rate"].notna().any() else 0.9,
            "base_buyer_reject": float(pd.to_numeric(df["b_rejection_rate"], errors="coerce").dropna().median()) if df["b_rejection_rate"].notna().any() else 0.15,
            "mk_win_ratio": float(pd.to_numeric(df["mk_win_ratio"], errors="coerce").dropna().median()),
            "mk_bidders": float(pd.to_numeric(df["mk_bidders"], errors="coerce").dropna().median()),
            "cats": {"method": list(METHODS), "cpv2": top("cpv2"), "region": top("region"), "buyer_kind": top("buyer_kind")}}


def _num(df: pd.DataFrame, c: str, fill: float = 0.0) -> np.ndarray:
    return pd.to_numeric(df[c], errors="coerce").fillna(fill).to_numpy(dtype=float) if c in df else np.full(len(df), fill)


def _shrink(k, n, prior, a):
    return (k + a * prior) / (n + a)


def build(df: pd.DataFrame, params: dict, families=FAMILIES) -> pd.DataFrame:
    """Model matrix with named columns. `families` drops whole families for ablations."""
    out = {}
    stage = params["stage"]
    lr = np.log(np.clip(_num(df, price_column(stage), np.nan), 0.05, 1.2))
    mk_ratio = np.clip(_num(df, "mk_win_ratio", params["mk_win_ratio"]), 0.05, 1.2)
    mk_ratio = np.where(np.isfinite(mk_ratio) & (mk_ratio > 0), mk_ratio, params["mk_win_ratio"])
    if "price" in families:
        out["lr"] = lr
        for j, k in enumerate(params["knots"]):
            out[f"lr_h{j}"] = np.maximum(0.0, lr - k)
        out["lr_rel"] = lr - np.log(mk_ratio)
    if "tender" in families:
        out["log_budget"] = np.log10(np.clip(_num(df, "budget", 1.0), 1.0, None))
        m = _num(df, "m", 6)
        out["m_sin"], out["m_cos"] = np.sin(2 * np.pi * m / 12), np.cos(2 * np.pi * m / 12)
        for c in ("method", "cpv2", "region", "buyer_kind"):
            vals = df[c].astype("string").fillna("NA").to_numpy() if c in df else np.array(["NA"] * len(df))
            for v in params["cats"][c][1:]:            # the first category is the reference
                out[f"{c}={v}"] = (vals == v).astype(float)
    f_bids, f_wins, f_rej = _num(df, "f_bids"), _num(df, "f_wins"), _num(df, "f_rejected")
    firm_rate = _shrink(f_wins, f_bids, params["base_win"], PSEUDO["firm"])
    if "firm" in families:
        out["log_f_bids"] = np.log1p(f_bids)
        out["f_win_rate"] = firm_rate
        out["f_rej_rate"] = _shrink(f_rej, f_bids, params["base_reject"], PSEUDO["firm"])
        out["log_fc_bids"] = np.log1p(_num(df, "fc_bids"))
        out["fc_win_rate"] = _shrink(_num(df, "fc_wins"), _num(df, "fc_bids"), firm_rate, PSEUDO["cpv"])
        out["log_fr_bids"] = np.log1p(_num(df, "fr_bids"))
    if "familiarity" in families:
        fb_bids = _num(df, "fb_bids")
        out["log_fb_bids"] = np.log1p(fb_bids)
        out["fb_win_rate"] = _shrink(_num(df, "fb_wins"), fb_bids, firm_rate, PSEUDO["buyer_pair"])
        out["fb_rej_rate"] = _shrink(_num(df, "fb_rejected"), fb_bids, params["base_reject"], PSEUDO["buyer_pair"])
        days = _num(df, "fb_days_since", np.nan)
        out["fb_new"] = (fb_bids == 0).astype(float)
        out["log_fb_days"] = np.where(np.isfinite(days), np.log1p(np.clip(days, 0, None)), 0.0)
    if "buyer" in families:
        b_lots = _num(df, "b_lots")
        out["log_b_lots"] = np.log1p(b_lots)
        bmb = _num(df, "b_mean_bidders", np.nan)
        out["b_mean_bidders"] = np.where(np.isfinite(bmb), bmb, _num(df, "mk_bidders", params["mk_bidders"]))
        out["b_award_rate"] = _shrink(_num(df, "b_award_rate") * b_lots, b_lots, params["base_award"], PSEUDO["buyer"])
        out["b_rej_rate"] = _shrink(_num(df, "b_rejection_rate") * b_lots, b_lots, params["base_buyer_reject"], PSEUDO["buyer"])
    if "market" in families:
        out["log_mk_ratio"] = np.log(mk_ratio)
        out["mk_bidders"] = _num(df, "mk_bidders", params["mk_bidders"])
    X = pd.DataFrame(out, index=df.index)
    return X.replace([np.inf, -np.inf], 0.0).fillna(0.0)


def expected_rivals(df: pd.DataFrame, params: dict) -> np.ndarray:
    """Expected number of rival bids from buyer history, else the market (never the actual count)."""
    bmb = _num(df, "b_mean_bidders", np.nan)
    mkb = _num(df, "mk_bidders", params["mk_bidders"])
    lam = np.where(np.isfinite(bmb) & (_num(df, "b_lots") >= 5), bmb, mkb) - 1.0
    return np.clip(lam, 0.05, 20.0)
