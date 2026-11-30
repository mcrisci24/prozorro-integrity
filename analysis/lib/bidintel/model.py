# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Model bundles as plain JSON, and one vectorized scorer for all of them (no pickles; the API has no lightgbm).

Bundle kinds:
    logistic     standardized features, coefficients, intercept
    lgbm         LightGBM dump_model() trees, evaluated here in numpy
    structural   P(win) = P(lowest) x P(win | lowest) + (1 - P(lowest)) x P(win | not lowest)
                 P(lowest) = exp(-lambda x G(r)): Poisson(lambda) rivals with empirical rival prices G; the two
                 conditional win rates are logistic models without price (they carry disqualification and lots that
                 are never awarded), so P(win) falls with price
Every bundle carries its feature params (bidintel.features.fit_params) and a calibration map:
    none | platt (a, b on the logit) | isotonic (x, y knots, linear interpolation)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import features as F


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


# ---------------------------------------------------------------- logistic
def logistic_bundle(names, mean, scale, coef, intercept) -> dict:
    return {"kind": "logistic", "features": list(names), "mean": [float(x) for x in mean], "scale": [float(x) for x in scale],
            "coef": [float(x) for x in coef], "intercept": float(intercept)}


def _logistic(b: dict, X: pd.DataFrame) -> np.ndarray:
    A = X.reindex(columns=b["features"], fill_value=0.0).to_numpy(dtype=float)
    Z = (A - np.asarray(b["mean"])) / np.asarray(b["scale"])
    return sigmoid(Z @ np.asarray(b["coef"]) + b["intercept"])


# ---------------------------------------------------------------- lightgbm
def lgbm_bundle(booster, names, input_dtype: str = "float64") -> dict:
    """Trees from booster.dump_model(). input_dtype records how training inputs were stored, so that scoring rounds
    inputs the same way before comparing them with split thresholds."""
    d = booster.dump_model()
    return {"kind": "lgbm", "features": list(names), "trees": [t["tree_structure"] for t in d["tree_info"]],
            "objective": d.get("objective", "binary"), "input_dtype": input_dtype}


def _tree(node: dict, A: np.ndarray, idx: np.ndarray, out: np.ndarray):
    if "leaf_value" in node:
        out[idx] += node["leaf_value"]
        return
    x = A[idx, node["split_feature"]]
    thr = node["threshold"]
    miss = np.isnan(x)
    left = np.where(miss, node.get("default_left", True), x <= thr)
    _tree(node["left_child"], A, idx[left], out)
    _tree(node["right_child"], A, idx[~left], out)


def _lgbm(b: dict, X: pd.DataFrame) -> np.ndarray:
    A = X.reindex(columns=b["features"], fill_value=0.0).to_numpy(dtype=float)
    if b.get("input_dtype") == "float32":
        A = A.astype(np.float32).astype(float)
    raw = np.zeros(len(A))
    idx = np.arange(len(A))
    for t in b["trees"]:
        _tree(t, A, idx, raw)
    return sigmoid(raw)


# ---------------------------------------------------------------- structural
def rival_cdf(ratios: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Empirical CDF of rival price ratios (sorted array) evaluated at r."""
    return np.searchsorted(ratios, r, side="right") / max(len(ratios), 1)


def _structural(b: dict, df: pd.DataFrame, X: pd.DataFrame) -> np.ndarray:
    params = b["params"]
    r = np.clip(pd.to_numeric(df[F.price_column(params["stage"])], errors="coerce").to_numpy(dtype=float), 0.05, 1.2)
    lam = F.expected_rivals(df, params)
    keys = (df["cpv2"].astype("string").fillna("NA") + "|" + df["method"].astype("string").fillna("NA")).to_numpy()
    G = np.empty(len(r))
    pooled = np.asarray(b["rivals"]["__all__"])
    for k in np.unique(keys):
        m = keys == k
        arr = np.asarray(b["rivals"].get(k, pooled))
        G[m] = rival_cdf(arr, r[m])
    p_lowest = np.exp(-lam * G)
    q1 = _logistic(b["win_if_lowest"], X)
    q0 = _logistic(b["win_if_not_lowest"], X)
    return q0 + p_lowest * np.maximum(q1 - q0, 0.0)


# ---------------------------------------------------------------- calibration and scoring
def calibrate(c: dict, p: np.ndarray) -> np.ndarray:
    if c is None or c.get("kind", "none") == "none":
        return p
    if c["kind"] == "platt":
        return sigmoid(c["a"] + c["b"] * logit(p))
    if c["kind"] == "isotonic":
        return np.interp(p, c["x"], c["y"])
    raise ValueError(c["kind"])


def load_run(run_dir, stage: str) -> tuple[dict, list[dict]]:
    """The primary bundle and its alternatives (each alternative model once, expanded over its calibration variants).

    Layout written by analysis/studies/14_bid_intelligence/fit_validate.py:
        <run_dir>/<stage>_primary.json
        <run_dir>/<stage>_alternatives.json   {"models": {name: bundle}, "calibrations": {name: {kind: map}}}"""
    import json
    from pathlib import Path
    run_dir = Path(run_dir)
    primary = json.loads((run_dir / f"{stage}_primary.json").read_text(encoding="utf-8"))
    alts = []
    p = run_dir / f"{stage}_alternatives.json"
    if p.exists():
        a = json.loads(p.read_text(encoding="utf-8"))
        for name, b in a["models"].items():
            for kind, cal in a["calibrations"].get(name, {}).items():
                if (name, kind) != (primary.get("name"), primary.get("calibration", {}).get("kind")):
                    alts.append(dict(b, name=name, calibration=cal))
    return primary, alts


def predict(bundle: dict, df: pd.DataFrame) -> np.ndarray:
    """Calibrated P(win) for rows shaped like the PIT table."""
    X = F.build(df, bundle["params"], bundle.get("families", F.FAMILIES))
    kind = bundle["kind"]
    if kind == "logistic":
        p = _logistic(bundle, X)
    elif kind == "lgbm":
        p = _lgbm(bundle, X)
    elif kind == "structural":
        p = _structural(bundle, df, X)
    else:
        raise ValueError(kind)
    return np.clip(calibrate(bundle.get("calibration"), p), 1e-6, 1 - 1e-6)
