# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Fit and validate the pre-bid win models under the frozen protocol (docs/bid/B1_validation_protocol.md).

Target: P(win | firm, lot, price, history known at the deadline), for two price stages that are never mixed:
    final     the final price (after any auction; price quotations have none), deadlines 2022-2026
    initial   the initial submission, published from 2025

Folds, candidates, calibration options, the mechanical choice and the gates are fixed by B1. selection.json is
written before any holdout row is scored. Every run gets a new id and nothing is overwritten. Probabilities are
predictive, not causal: they describe how bids like this one have fared at each price, not what a price change does.

    py -3.12 analysis/run.py fit_validate                     both stages
    py -3.12 analysis/run.py fit_validate --stage final
    py -3.12 analysis/run.py fit_validate --lag-check <run>   refit a run's chosen model on the lag30/60/90 samples

Outputs:
    data/gold/bid/experiments/<run>_<stage>/   per-window predictions (string ids, fold, outcome, raw and calibrated
                                               scores), selection, calibrators, model JSON, metrics, config, manifest
    data/gold/bid/models/<run>/                <stage>_primary.json, <stage>_alternatives.json, and current.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from lib.paths import GOLD  # noqa: E402
from lib.bidintel import engine as E  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import model as M  # noqa: E402
import bid_eval as V  # noqa: E402

SEED = 20261130
PROTOCOL = "B1 v2 (docs/bid/B1_validation_protocol_v2.md)"
# 2026 windows end 2026-03-31: the live feed stored no cancelled tenders after 17 April 2026 (review leakage-2)
DATA = GOLD / "bid" / "v2"
EXP_ROOT = GOLD / "bid" / "experiments"
MODEL_ROOT = GOLD / "bid" / "models"
TRAIN_CAP = 600_000          # training rows per window, whole lots (B1: training may use a lot-clustered sample)
CHUNK = 200_000
BOOT = 200
MODELS = ("M1", "M2", "M4", "M3")            # B1 tie order, simplest first
BENCH = ("B0a", "B0b", "B0c")
CALS = ("none", "platt", "isotonic")         # simplest first
TIE = 0.002
ALTERNATIVES = ("M2", "M3")                  # B1 recommendation gate: stability across M2/M3 and calibration variants
WINDOWS = {
    "final": {"A": ("2022-01-01", "2024-01-01", "2024-07-01"), "B": ("2022-01-01", "2024-07-01", "2025-01-01"),
              "holdout": ("2022-01-01", "2025-01-01", "2026-01-01"), "fresh": ("2022-01-01", "2026-01-01", "2026-04-01")},
    "initial": {"A": ("2025-01-01", "2025-07-01", "2025-10-01"), "B": ("2025-01-01", "2025-10-01", "2026-01-01"),
                "holdout": ("2025-01-01", "2026-01-01", "2026-04-01")}}
LGB = {"objective": "binary", "learning_rate": 0.05, "num_leaves": 63, "min_data_in_leaf": 500, "feature_fraction": 0.8,
       "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0, "max_bin": 255, "num_threads": 8, "seed": SEED,
       "deterministic": True, "force_col_wise": True, "verbose": -1}
LR_C = 1.0
ABLATIONS = {"no familiarity": ("price", "tender", "firm", "buyer", "market"),
             "no firm history": ("price", "tender", "familiarity", "buyer", "market"),
             "no buyer history": ("price", "tender", "firm", "familiarity", "market"),
             "no market": ("price", "tender", "firm", "familiarity", "buyer"),
             "price only": ("price",)}
KEEP = ["tid", "lot_id", "bid_id", "edrpou", "buyer_id", "method", "cpv2", "region", "buyer_kind", "deadline", "y", "m",
        "budget", "ratio_final", "ratio_initial", "won", "rejected", "lot_awarded", "outcome_pending", "f_bids", "f_wins",
        "f_rejected", "fb_bids", "fb_wins", "fb_rejected", "fb_days_since", "fc_bids", "fc_wins", "fr_bids", "b_lots",
        "b_mean_bidders", "b_award_rate", "b_rejection_rate", "mk_win_ratio", "mk_bidders", "eval_n_bids",
        "eval_cheapest_final", "eval_cheapest_initial"]
CATS = ("method", "cpv2", "region", "buyer_kind")
OUT_IDS = ["tid", "lot_id", "bid_id", "edrpou", "buyer_id", "method", "cpv2", "deadline"]


def say(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ data
def load(variant: str = "actual") -> tuple[pd.DataFrame, dict]:
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    path = DATA / variant / "sample.parquet"
    manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
    t = pq.read_table(path, columns=KEEP)
    lot = pc.dictionary_encode(pc.binary_join_element_wise(t["tid"], t["lot_id"], "|")).combine_chunks().indices.to_numpy()
    df = t.to_pandas(types_mapper=lambda typ: pd.StringDtype("pyarrow") if pa.types.is_string(typ) else None)
    del t
    for c in CATS:
        df[c] = df[c].astype("category")
    for c in df.columns:
        if c not in CATS and c != "deadline" and pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].astype(np.float32)
    df["deadline"] = pd.to_datetime(df["deadline"])
    df["lot"] = lot.astype(np.int32)
    df["won"] = df["won"].astype(np.int8)
    manifest["file_sha256"] = V.file_hash(path)
    return df, manifest


def stage_ok(df: pd.DataFrame, stage: str) -> pd.Series:
    col = F.price_column(stage)
    return df["outcome_pending"].eq(0) & df[col].notna() & (df[col] > 0.05) & (df[col] <= 1.2)


def split(df, ok, window, lot_u):
    start, mid, end = (pd.Timestamp(x) for x in window)
    tr = ok & (df["deadline"] >= start) & (df["deadline"] < mid)
    ev = ok & (df["deadline"] >= mid) & (df["deadline"] < end)
    n = int(tr.sum())
    frac = min(1.0, TRAIN_CAP / max(n, 1))
    use = tr & (lot_u[df["lot"].to_numpy()] < frac)
    info = {"train": [str(start.date()), str(mid.date())], "eval": [str(mid.date()), str(end.date())], "train_rows_window": n,
            "train_rows_used": int(use.sum()), "train_lot_fraction": round(frac, 4), "eval_rows": int(ev.sum()),
            "eval_lots": int(df.loc[ev, "lot"].nunique())}
    return df[use], df[ev], info


# ------------------------------------------------------------------ candidates
def fit_logistic(X: pd.DataFrame, y) -> tuple[dict, dict]:
    from sklearn.linear_model import LogisticRegression
    A = X.to_numpy(dtype=np.float64)
    mu, sd = A.mean(0), A.std(0)
    sd[sd == 0] = 1.0
    A -= mu
    A /= sd
    m = LogisticRegression(C=LR_C, max_iter=1000, tol=1e-6).fit(A, np.asarray(y))
    del A
    return M.logistic_bundle(X.columns, mu, sd, m.coef_[0], m.intercept_[0]), {"n_iter": int(m.n_iter_[0]), "C": LR_C}


def fit_lgbm(tr, params, families) -> tuple[dict, dict]:
    import lightgbm as lgb
    X = F.build(tr, params, families).astype(np.float32)
    y = tr["won"].to_numpy()
    names = list(X.columns)
    mono = [-1 if (c in ("lr", "lr_rel") or c.startswith("lr_h")) else 0 for c in names]
    p = dict(LGB, monotone_constraints=mono, monotone_constraints_method="advanced")
    cut = tr["deadline"].quantile(0.9)                    # inner early-stopping set: the last tenth of training, by time
    inner = (tr["deadline"] < cut).to_numpy()
    dtr = lgb.Dataset(X[inner], y[inner], free_raw_data=True)
    dva = lgb.Dataset(X[~inner], y[~inner], reference=dtr)
    probe = lgb.train(p, dtr, num_boost_round=3000, valid_sets=[dva], callbacks=[lgb.early_stopping(50, verbose=False)])
    rounds = int(probe.best_iteration) or 3000
    del probe, dtr, dva
    booster = lgb.train(p, lgb.Dataset(X, y), num_boost_round=rounds)
    b = M.lgbm_bundle(booster, names, "float32")
    b.update(params=params, families=list(families))
    return b, {"rounds": rounds, "inner_cut": str(cut), "params": {k: v for k, v in p.items() if k != "monotone_constraints"},
               "monotone_features": [n for n, m in zip(names, mono) if m], "native": booster}


def fit_structural(tr, params, stage, families) -> tuple[dict, dict]:
    col = F.price_column(stage)
    last = tr["deadline"] >= tr["deadline"].max() - pd.Timedelta(days=365)
    sub = tr.loc[last, ["cpv2", "method", col]]
    qs = np.linspace(0, 1, 1001)
    rivals = {"__all__": np.quantile(sub[col], qs).round(5).tolist()}
    for (c, m), g in sub.groupby(["cpv2", "method"], observed=True):
        if len(g) >= 200:
            rivals[f"{c}|{m}"] = np.quantile(g[col], qs).round(5).tolist()
    fam = tuple(f for f in families if f != "price")
    X = F.build(tr, params, fam) if fam else pd.DataFrame({"one": np.ones(len(tr))}, index=tr.index)
    low = (tr[f"eval_cheapest_{stage}"] == 1).to_numpy()
    y = tr["won"].to_numpy()
    q1, _ = fit_logistic(X[low], y[low])
    q0, _ = fit_logistic(X[~low], y[~low])
    b = {"kind": "structural", "params": params, "families": list(fam), "rivals": rivals,
         "win_if_lowest": q1, "win_if_not_lowest": q0}
    return b, {"rival_cells": len(rivals) - 1, "rival_window_days": 365, "lowest_share": float(low.mean())}


def fit_model(name, tr, params, stage, families=F.FAMILIES) -> tuple[dict, dict]:
    t0 = time.time()
    y = tr["won"].to_numpy()
    if name == "M1":
        X = F.build(tr, params, ("price",))
        b, info = fit_logistic(X, y)
        b.update(params=params, families=["price"])
    elif name == "M2":
        b, info = fit_logistic(F.build(tr, params, families), y)
        b.update(params=params, families=list(families))
    elif name == "M3":
        b, info = fit_lgbm(tr, params, families)
    elif name == "M4":
        b, info = fit_structural(tr, params, stage, families)
    else:
        raise ValueError(name)
    b["name"] = name
    info["seconds"] = round(time.time() - t0, 1)
    return b, info


def fit_price_bins(tr, params, base, a=20.0) -> dict:
    """B0c: training win rate by decile of price relative to last year's median winning ratio (shrunk to the base)."""
    rel = F.relative_price(tr, params)
    edges = np.unique(np.quantile(rel, np.linspace(0, 1, 11)))
    i = np.clip(np.searchsorted(edges, rel, side="right") - 1, 0, len(edges) - 2)
    n = np.bincount(i, minlength=len(edges) - 1)
    k = np.bincount(i, weights=tr["won"].to_numpy(), minlength=len(edges) - 1)
    return {"edges": edges.round(6).tolist(), "win_rate": ((k + a * base) / (n + a)).round(6).tolist(), "n": n.tolist()}


def bin_index(pb, rel):
    return np.clip(np.searchsorted(pb["edges"], rel, side="right") - 1, 0, len(pb["win_rate"]) - 1)


def benchmarks(ev, params, base, pb) -> dict:
    rel = F.relative_price(ev, params)
    return {"B0a": np.full(len(ev), base, np.float32),
            "B0b": (1.0 / (1.0 + F.expected_rivals(ev, params))).astype(np.float32),
            "B0c": np.asarray(pb["win_rate"], np.float32)[bin_index(pb, rel)]}


def score(bundle, info, df) -> np.ndarray:
    """Raw (uncalibrated) scores in chunks; LightGBM through its native booster (identical, tested), else numpy."""
    out = np.empty(len(df), np.float32)
    raw_bundle = dict(bundle, calibration=None)
    for s in range(0, len(df), CHUNK):
        part = df.iloc[s:s + CHUNK]
        if bundle["kind"] == "lgbm" and info.get("native") is not None:
            X = F.build(part, bundle["params"], bundle["families"]).reindex(columns=bundle["features"], fill_value=0.0)
            out[s:s + CHUNK] = np.clip(info["native"].predict(X.astype(np.float32)), 1e-6, 1 - 1e-6)
        else:
            out[s:s + CHUNK] = M.predict(raw_bundle, part)
    return out


def fit_cal(kind, p, y) -> dict:
    p = np.asarray(p, float); y = np.asarray(y, int)
    if kind == "none":
        return {"kind": "none"}
    if kind == "platt":
        from sklearn.linear_model import LogisticRegression
        m = LogisticRegression(C=1e6, max_iter=1000).fit(M.logit(p).reshape(-1, 1), y)
        return {"kind": "platt", "a": float(m.intercept_[0]), "b": float(m.coef_[0, 0])}
    if kind == "isotonic":
        from sklearn.isotonic import IsotonicRegression
        iso = IsotonicRegression(y_min=1e-4, y_max=1 - 1e-4, out_of_bounds="clip").fit(p, y)
        return {"kind": "isotonic", "x": iso.X_thresholds_.round(7).tolist(), "y": iso.y_thresholds_.round(7).tolist()}
    raise ValueError(kind)


def log_loss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ------------------------------------------------------------------ evaluation pieces
def slices(ev, tr, params) -> dict:
    lam_tr = F.expected_rivals(tr, params)
    lam = F.expected_rivals(ev, params)
    bt = np.quantile(tr["budget"], [1 / 3, 2 / 3])
    lt = np.quantile(lam_tr, [1 / 3, 2 / 3])
    s = {"new supplier at buyer": ev["fb_bids"].eq(0), "returning supplier at buyer": ev["fb_bids"].gt(0),
         "budget tercile 1": ev["budget"] <= bt[0], "budget tercile 2": (ev["budget"] > bt[0]) & (ev["budget"] <= bt[1]),
         "budget tercile 3": ev["budget"] > bt[1], "new buyer (<20 earlier lots)": ev["b_lots"] < 20,
         "established buyer": ev["b_lots"] >= 20,
         "competition tercile 1": pd.Series(lam <= lt[0], ev.index),
         "competition tercile 2": pd.Series((lam > lt[0]) & (lam <= lt[1]), ev.index),
         "competition tercile 3": pd.Series(lam > lt[1], ev.index)}
    for c in ev["cpv2"].value_counts().index[:10]:
        s[f"cpv {c}"] = ev["cpv2"] == c
    for r in ev["region"].dropna().unique():
        s[f"region {r}"] = ev["region"] == r
    for m in ev["method"].dropna().unique():
        s[f"procedure {m}"] = ev["method"] == m
    q = ev["deadline"].dt.to_period("Q").astype(str)
    for k in sorted(q.unique()):
        s[f"quarter {k}"] = q == k
    return s


def inner_calibrators(tr, stage, models=MODELS) -> tuple[dict, dict]:
    """Forward-only calibrators (review protocol-8): fit each model on the first 75% of the training window by deadline,
    score the last 25%, and fit none / Platt / isotonic there. They are then applied to the full-window model."""
    cut = tr["deadline"].quantile(0.75)
    a, b = tr[tr["deadline"] < cut], tr[tr["deadline"] >= cut]
    info = {"cut": str(cut), "fit_rows": int(len(a)), "calibration_rows": int(len(b))}
    if len(a) < 5000 or len(b) < 2000 or b["won"].nunique() < 2:
        return {m: {c: {"kind": "none"} for c in CALS} for m in models}, dict(info, note="too few rows: calibration left as none")
    pa = F.fit_params(a, stage)
    yb = b["won"].to_numpy().astype(int)
    cals = {}
    for m in models:
        bm, im = fit_model(m, a, pa, stage)
        pb = score(bm, im, b)
        cals[m] = {c: fit_cal(c, pb, yb) for c in CALS}
    return cals, info


def groups(ev: pd.DataFrame) -> dict:
    """Stage-final reporting groups (review leakage-1): the final price is pre-bid only without an auction."""
    auction = ev["method"].isin(F.AUCTION_METHODS)
    return {"price quotations": ~auction, "auction lots with 2+ bids": auction & (ev["eval_n_bids"] >= 2),
            "single-bid lots": ev["eval_n_bids"] == 1}


def full_report(ev, tr, params, p, base, p_m1=None, stage="final") -> dict:
    y = ev["won"].to_numpy().astype(int)
    out = {"overall": V.metrics(y, p, base), "reliability": V.reliability(y, p)}
    small = pd.DataFrame({"lot": ev["lot"].to_numpy(), "won": y, "eval_n_bids": ev["eval_n_bids"].to_numpy(), "_p": p}, index=ev.index)
    tb = V.top_bidder_by_lot(small, "_p")

    def stats(w):
        a, b = V.w_cal_line(y, p, w)
        r = {"roc_auc": V.w_auc(y, p, w), "pr_auc": V.w_pr_auc(y, p, w), "pred_to_obs": V.w_pred_obs(y, p, w),
             "log_loss": V.w_log_loss(y, p, w), "brier": V.w_brier(y, p, w), "brier_skill": V.w_brier_skill(y, p, w, base),
             "cal_intercept": a, "cal_slope": b, "ece": V.w_ece(y, p, w)}
        if p_m1 is not None:
            r["auc_minus_m1"] = r["roc_auc"] - V.w_auc(y, p_m1, w)
        return r

    def lot_stats(codes, wl):
        if not len(tb):
            return {}
        w = wl[np.searchsorted(codes, tb.index.to_numpy())]
        return {"top_scored_bidder_won": float((w * tb.to_numpy()).sum() / max(w.sum(), 1e-9))}

    out["ci95_lot_bootstrap"] = V.lot_bootstrap(ev["lot"].to_numpy(), stats, reps=BOOT, seed=SEED, lot_stats=lot_stats)
    out["lot_checks"] = V.lot_checks(small, "_p")
    out["slices"] = V.slice_table(small, "_p", slices(ev, tr, params), base)
    counts = ev["method"].value_counts()
    out["unvalidated_procedures"] = [m for m in F.METHODS if counts.get(m, 0) < 200]
    if stage == "final":
        out["groups"] = {}
        for name, mask in groups(ev).items():
            sub = small[mask.to_numpy()]
            if len(sub) >= 200 and 0 < sub["won"].mean() < 1:
                out["groups"][name] = {"metrics": V.metrics(sub["won"], sub["_p"], base), "lot_checks": V.lot_checks(sub, "_p")}
    return out


def gates(rep: dict, m1_auc: float, selected: str) -> dict:
    o, ci = rep["overall"], rep["ci95_lot_bootstrap"]
    rank_detail = {"auc": o["roc_auc"], "auc_ci_low": ci["roc_auc"][0], "m1_auc": m1_auc,
                   "note": "the selected model is M1, so it cannot beat M1" if selected == "M1" else ""}
    ranking = bool(o["roc_auc"] >= 0.70 and ci["roc_auc"][0] > m1_auc and selected != "M1")
    sl = {k: v["pred_to_obs"] for k, v in rep["slices"].items()
          if k.startswith("procedure ") or k in ("new supplier at buyer", "returning supplier at buyer")}
    bad = {k: v for k, v in sl.items() if not 0.8 <= v <= 1.25}
    cal = {"pred_to_obs": o["pred_to_obs"], "pred_to_obs_ci": ci["pred_to_obs"], "slope": o["cal_slope"],
           "intercept": o["cal_intercept"], "slices_outside_0.8_1.25": bad,
           "unvalidated_procedures": rep.get("unvalidated_procedures", [])}
    calibration = bool(0.9 <= o["pred_to_obs"] <= 1.1 and ci["pred_to_obs"][0] <= 1 <= ci["pred_to_obs"][1]
                       and 0.8 <= o["cal_slope"] <= 1.2 and abs(o["cal_intercept"]) <= 0.2 and not bad)
    return {"ranking": ranking, "calibration": calibration, "unvalidated_procedures": rep.get("unvalidated_procedures", []),
            "ranking_detail": rank_detail, "calibration_detail": cal}



def support_table(stage, start, end) -> tuple[dict, str]:
    """Comparable-bid price quantiles by CPV division, procedure and budget band, aggregated in the warehouse."""
    import snowflake.connector
    sys.path.insert(0, str(HERE))
    from build_bid_dataset_v2 import pit_sql
    table, _ = pit_sql("actual")
    col = F.price_column(stage)
    pct = ", ".join(f"PERCENTILE_CONT({q / 100}) WITHIN GROUP (ORDER BY {col})" for q in E.QUANTILES)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    t0 = time.time()
    cur.execute(f"""SELECT cpv2, method, LEAST(GREATEST(FLOOR(LOG(10, budget)), 3), 8) AS band, COUNT(*) AS n, {pct}
                    FROM {table}
                    WHERE deadline >= %(s)s AND deadline < %(e)s AND outcome_pending = 0 AND {col} > 0.05 AND {col} <= 1.2
                    GROUP BY 1, 2, 3""", {"s": start, "e": end})
    rows = cur.fetchall()
    qid = cur.sfqid
    con.close()
    say(json.dumps({"step": f"support {stage} {start}..{end}", "qid": qid, "seconds": round(time.time() - t0, 1), "cells": len(rows)}))
    return {f"{r[0]}|{r[1]}|{int(r[2])}": {"n": int(r[3]), "q": [round(float(x), 5) for x in r[4:]]} for r in rows}, qid


def ablations(tr, ev, params, stage, base, full_raw: dict) -> dict:
    """Refit M2 and M3 without one family at a time; raw holdout scores, paired lot-bootstrap differences."""
    y = ev["won"].to_numpy().astype(int)
    out = {}
    for model in ALTERNATIVES:
        p_full = full_raw[model]
        res = {"full": {"roc_auc": V.metrics(y, p_full, base)["roc_auc"], "log_loss": log_loss(y, p_full)}}
        for name, fam in ABLATIONS.items():
            b, i = fit_model(model, tr, params, stage, fam)
            p = score(b, i, ev)

            def diff(w, p=p):
                return {"auc_drop": V.w_auc(y, p_full, w) - V.w_auc(y, p, w),
                        "log_loss_rise": V.w_log_loss(y, p, w) - V.w_log_loss(y, p_full, w)}

            res[name] = {"roc_auc": V.metrics(y, p, base)["roc_auc"], "log_loss": log_loss(y, p),
                         "ci95": V.lot_bootstrap(ev["lot"].to_numpy(), diff, reps=100, seed=SEED)}
            say(f"    ablation {model} {name}: auc {res[name]['roc_auc']:.4f} (full {res['full']['roc_auc']:.4f})")
        out[model] = res
    return out


def policies(ev, tr, params, bundle, info, support, n_bids=20_000) -> dict:
    """Simulated comparison of pricing policies on holdout bids (B1 section 8). No realized profit is claimed."""
    rng = np.random.default_rng(SEED)
    sizes = ev.groupby("lot").size()
    order = rng.permutation(sizes.index.to_numpy())          # whole lots in random order, across the whole window
    keep = order[np.cumsum(sizes.loc[order].to_numpy()) <= n_bids]
    sub = ev[ev["lot"].isin(set(keep))].copy()
    col = F.price_column(params["stage"])
    won_r = tr.loc[tr["won"] == 1]
    buyer_med = won_r.groupby("buyer_id", observed=True)[col].agg(["median", "size"])
    firm_med = tr.groupby("edrpou", observed=True)[col].agg(["median", "size"])
    mk = pd.to_numeric(sub["mk_win_ratio"], errors="coerce").fillna(params["mk_win_ratio"]).to_numpy()
    bm = sub["buyer_id"].map(buyer_med["median"].where(buyer_med["size"] >= 5)).astype(float).to_numpy()
    fm = sub["edrpou"].map(firm_med["median"].where(firm_med["size"] >= 5)).astype(float).to_numpy()
    rules = {"actual bid": sub[col].to_numpy(dtype=float), "market median": mk,
             "buyer's median winning price": np.where(np.isfinite(bm), bm, mk),
             "firm's median price": np.where(np.isfinite(fm), fm, mk)}
    pb = bundle["price_bins"]
    rel_all = F.relative_price(ev, params)
    bins = bin_index(pb, rel_all)
    obs_rate = pd.Series(ev["won"].to_numpy()).groupby(bins).mean().reindex(range(len(pb["win_rate"]))).to_numpy()
    budget = sub["budget"].to_numpy(dtype=float)
    out = {}
    for cost_name, cost in (("cost = 90% of the actual bid", 0.9 * sub[col].to_numpy(dtype=float) * budget),
                            ("cost = 80% of budget", 0.8 * budget)):
        res = {}
        # the model's expected-profit optimum inside support, bid by bid
        opt = np.full(len(sub), np.nan)
        ctxs = sub.to_dict("records")
        for i in range(0, len(sub), 500):
            block = ctxs[i:i + 500]
            sups = [E.support({"support": support}, c) for c in block]
            grids = [E.grid_for(s_) for s_ in sups]
            frames = pd.concat([E.context_frame(c, g, params["stage"]) for c, g in zip(block, grids)], ignore_index=True)
            p = M.calibrate(bundle.get("calibration"), score(bundle, info, frames).astype(float)).reshape(len(block), -1)
            for j, c in enumerate(block):
                o = E.optimize(grids[j], p[j], c["budget"], cost[i + j], allowed=E.inside_support(sups[j], grids[j]))
                opt[i + j] = o["best_ratio"] if o["best"] is not None else np.nan
        all_rules = dict(rules, **{"model optimum (simulated)": opt})
        for name, r in all_rules.items():
            bid_ok = np.isfinite(r) & (r * budget > cost)
            rr = np.where(bid_ok, r, np.nan)
            frame = sub.assign(**{col: np.where(bid_ok, r, sub[col].to_numpy(dtype=float))})
            p = np.where(bid_ok, M.calibrate(bundle.get("calibration"), score(bundle, info, frame).astype(float)), 0.0)
            ep = np.where(bid_ok, p * (rr * budget - cost), 0.0)
            rel = F.relative_price(frame, params)
            res[name] = {"bids_placed_share": float(bid_ok.mean()), "mean_price_to_budget": float(np.nanmean(rr)),
                         "mean_simulated_p_win": float(p[bid_ok].mean()) if bid_ok.any() else None,
                         "simulated_expected_profit_pct_of_budget": float(100 * ep.sum() / budget.sum()),
                         "observed_holdout_win_rate_of_chosen_price_bins": float(np.nanmean(obs_rate[bin_index(pb, rel)][bid_ok]))
                         if bid_ok.any() else None}
        out[cost_name] = res
    return {"bids": int(len(sub)), "lots": int(sub["lot"].nunique()), "label": "simulated", "results": out,
            "note": "expected profits use the model's own calibrated probabilities and an assumed cost; they are not realized"}


# ------------------------------------------------------------------ one stage
def holdout_guard(stage: str, correction: str | None) -> list[str]:
    """B1 (v2) section 5.4: the holdout is computed once. A rerun of the same stage under the same protocol needs a
    stated correction, which is recorded (review protocol-13)."""
    idx = EXP_ROOT / "index.jsonl"
    done = []
    if idx.exists():
        for line in idx.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("stage") == stage and r.get("protocol") == PROTOCOL and r.get("holdout"):
                done.append(r["id"])
    if done and not correction:
        raise SystemExit(f"the {stage} holdout under {PROTOCOL} was already computed ({', '.join(done)}); "
                         f"rerun only with --correction '<reason>'")
    return done


def run_stage(stage: str, df: pd.DataFrame, manifest: dict, run_id: str, correction: str | None = None) -> dict:
    say(f"\n=== stage {stage}")
    prior_runs = holdout_guard(stage, correction)
    ok = stage_ok(df, stage)
    ledger = {"sample_rows": int(len(df)), "pending_outcome": int(df["outcome_pending"].eq(1).sum()),
              f"{stage}_price_missing_or_outside": int((df["outcome_pending"].eq(0) & ~ok).sum()), "usable": int(ok.sum())}
    lot_u = np.random.default_rng(SEED).random(int(df["lot"].max()) + 1)
    W = WINDOWS[stage]
    exp = V.ExperimentWriter(EXP_ROOT, f"{run_id}_{stage}")
    exp.json("dataset_manifest.json", manifest)
    results = {"stage": stage, "ledger": ledger, "windows": {}, "dev": {}, "calibration_sets": {}}

    def save_preds(name, ev, raw, cal=None, sel=None):
        out = ev[OUT_IDS + ["won", "rejected", "lot_awarded"]].copy()
        out["stage"], out["window"] = stage, name
        for k, v in raw.items():
            out[f"raw_{k}"] = v
        for k, v in (cal or {}).items():
            out[f"cal_{k}"] = np.asarray(v, np.float32)
        if sel is not None:
            out["p_selected"] = np.asarray(sel, np.float32)
        exp.parquet(f"predictions_{name}.parquet", out)

    # development folds: models on the full training window, calibrators forward-only from its last quarter
    raw_dev, y_dev, cal_dev, ev_dev = {}, {}, {}, {}
    for fold in ("A", "B"):
        tr, ev, info = split(df, ok, W[fold], lot_u)
        results["windows"][fold] = info
        say(f"  fold {fold}: train {info['train_rows_used']:,} of {info['train_rows_window']:,}, eval {info['eval_rows']:,}")
        params = F.fit_params(tr, stage)
        base = float(tr["won"].mean())
        pb = fit_price_bins(tr, params, base)
        raw = benchmarks(ev, params, base, pb)
        fit_info = {}
        for m in MODELS:
            b, i = fit_model(m, tr, params, stage)
            raw[m] = score(b, i, ev)
            fit_info[m] = {k: v for k, v in i.items() if k != "native"}
            exp.json(f"model_{fold}_{m}.json", b)
            say(f"    {m}: {fit_info[m]['seconds']}s")
        cal_dev[fold], results["calibration_sets"][fold] = inner_calibrators(tr, stage)
        y = ev["won"].to_numpy().astype(int)
        results["dev"][fold] = {"raw_metrics": {k: V.metrics(y, v, base) for k, v in raw.items()}, "fits": fit_info}
        raw_dev[fold], y_dev[fold], ev_dev[fold] = raw, y, ev[OUT_IDS + ["won", "rejected", "lot_awarded"]].copy()
        del tr, ev

    # the mechanical choice: mean log loss over folds A and B, each calibrated forward-only
    dev = {}
    for m in MODELS:
        for c in CALS:
            ll = {f: log_loss(y_dev[f], M.calibrate(cal_dev[f][m][c], raw_dev[f][m].astype(float))) for f in ("A", "B")}
            dev[f"{m}|{c}"] = {**ll, "mean": (ll["A"] + ll["B"]) / 2}
    best_cal = {}
    for m in MODELS:
        lo = min(dev[f"{m}|{c}"]["mean"] for c in CALS)
        best_cal[m] = next(c for c in CALS if dev[f"{m}|{c}"]["mean"] <= lo + TIE)
    lls = {m: dev[f"{m}|{best_cal[m]}"]["mean"] for m in MODELS}
    lo = min(lls.values())
    winner = next(m for m in MODELS if lls[m] <= lo + TIE)
    bench_ll = {b: (log_loss(y_dev["A"], raw_dev["A"][b]) + log_loss(y_dev["B"], raw_dev["B"][b])) / 2 for b in BENCH}
    selection = {"stage": stage, "protocol": PROTOCOL, "model": winner, "calibration": best_cal[winner],
                 "best_calibration_by_model": best_cal, "mean_dev_log_loss": lls, "benchmark_mean_dev_log_loss": bench_ll,
                 "table": dev, "tie": TIE, "rule": "lowest mean log loss over folds A and B, calibrators fitted forward on the "
                 "last quarter of each training window; ties within 0.002 to the simpler (M1, M2, M4, M3; none, Platt, isotonic)",
                 "written_before_holdout": time.strftime("%Y-%m-%dT%H:%M:%S"), "earlier_runs_of_this_holdout": prior_runs,
                 "correction": correction}
    exp.json("selection.json", selection)
    results["selection"] = selection
    say(f"  selected {winner} + {best_cal[winner]} (dev log loss " + ", ".join(f"{m} {v:.4f}" for m, v in lls.items()) + ")")
    for fold in ("A", "B"):
        cal = {m: M.calibrate(cal_dev[fold][m][best_cal[m]], raw_dev[fold][m].astype(float)) for m in MODELS}
        save_preds(fold, ev_dev[fold].assign(**{"method": ev_dev[fold]["method"]}), raw_dev[fold], cal, cal[winner])
    del raw_dev, ev_dev

    # holdout: every candidate refit on the full pre-holdout window; reported, never used for a choice
    tr, ev, info = split(df, ok, W["holdout"], lot_u)
    results["windows"]["holdout"] = info
    say(f"  holdout: train {info['train_rows_used']:,} of {info['train_rows_window']:,}, eval {info['eval_rows']:,}")
    params = F.fit_params(tr, stage)
    base = float(tr["won"].mean())
    pb = fit_price_bins(tr, params, base)
    raw = benchmarks(ev, params, base, pb)
    hold_models = {}
    for m in MODELS:
        b, i = fit_model(m, tr, params, stage)
        raw[m] = score(b, i, ev)
        hold_models[m] = (b, i)
        exp.json(f"model_holdout_{m}.json", b)
    hold_cals, results["calibration_sets"]["holdout"] = inner_calibrators(tr, stage)
    cal = {m: M.calibrate(hold_cals[m][best_cal[m]], raw[m].astype(float)) for m in MODELS}
    y = ev["won"].to_numpy().astype(int)
    p_sel = cal[winner]
    rep = full_report(ev, tr, params, p_sel, base, p_m1=cal["M1"], stage=stage)
    g = gates(rep, V.metrics(y, cal["M1"], base)["roc_auc"], winner)
    results["holdout"] = {"selected": rep, "gates": g,
                          "all_candidates": {**{k: V.metrics(y, raw[k], base) for k in BENCH},
                                             **{m: V.metrics(y, cal[m], base) for m in MODELS}}}
    say(f"  holdout {winner}: auc {rep['overall']['roc_auc']:.4f} {tuple(round(x, 4) for x in rep['ci95_lot_bootstrap']['roc_auc'])}, "
        f"pred/obs {rep['overall']['pred_to_obs']:.3f}, slope {rep['overall']['cal_slope']:.3f}; gates {g['ranking']}/{g['calibration']}")
    say("  ablations (holdout, raw scores)")
    results["holdout"]["ablations"] = ablations(tr, ev, params, stage, base, raw)
    sup_hold, qid = support_table(stage, *W["holdout"][:2])
    pol_ev = ev[ev["method"] == "priceQuotation"] if stage == "final" else ev       # final prices are pre-bid only there
    pol_bundle = dict(hold_models[winner][0], calibration=hold_cals[winner][best_cal[winner]], price_bins=pb)
    results["holdout"]["policies"] = dict(policies(pol_ev, tr, params, pol_bundle, hold_models[winner][1], sup_hold),
                                          support_qid=qid, population="price quotations" if stage == "final" else "all procedures")
    save_preds("holdout", ev, raw, cal, p_sel)
    del tr, ev

    # production model: stage final refits through 2025 and is checked on 2026 Q1 (fresh); stage initial ships the holdout fit
    if "fresh" in W:
        tr, ev, info = split(df, ok, W["fresh"], lot_u)
        results["windows"]["fresh"] = info
        say(f"  fresh: train {info['train_rows_used']:,} of {info['train_rows_window']:,}, eval {info['eval_rows']:,}")
        params = F.fit_params(tr, stage)
        base = float(tr["won"].mean())
        pb = fit_price_bins(tr, params, base)
        prod = {}
        raw = benchmarks(ev, params, base, pb)
        for m in MODELS:
            b, i = fit_model(m, tr, params, stage)
            raw[m] = score(b, i, ev)
            prod[m] = (b, i)
        prod_cals, results["calibration_sets"]["fresh"] = inner_calibrators(tr, stage)
        y = ev["won"].to_numpy().astype(int)
        cal = {m: M.calibrate(prod_cals[m][best_cal[m]], raw[m].astype(float)) for m in MODELS}
        rep_f = full_report(ev, tr, params, cal[winner], base, p_m1=cal["M1"], stage=stage)
        g_f = gates(rep_f, V.metrics(y, cal["M1"], base)["roc_auc"], winner)
        results["fresh"] = {"selected": rep_f, "gates": g_f, "all": {m: V.metrics(y, cal[m], base) for m in MODELS}}
        say(f"  fresh {winner}: auc {rep_f['overall']['roc_auc']:.4f}, pred/obs {rep_f['overall']['pred_to_obs']:.3f}, "
            f"slope {rep_f['overall']['cal_slope']:.3f}; gates {g_f['ranking']}/{g_f['calibration']}")
        save_preds("fresh", ev, raw, cal, cal[winner])
        prod_window = W["fresh"][:2]
        # the shipped model must pass on its own out-of-time window as well as the configuration on the holdout (protocol-1)
        ship_gates = {"ranking": g["ranking"] and g_f["ranking"], "calibration": g["calibration"] and g_f["calibration"],
                      "unvalidated_procedures": sorted(set(g["unvalidated_procedures"]) | set(g_f["unvalidated_procedures"]))}
        gates_set_by, evaluation = ["holdout 2025 (configuration)", "fresh 2026 Q1 (shipped model)"], rep_f["overall"]
        del tr, ev
    else:
        prod, prod_cals, prod_window = hold_models, hold_cals, W["holdout"][:2]
        ship_gates = {k: g[k] for k in ("ranking", "calibration", "unvalidated_procedures")}
        gates_set_by, evaluation = ["holdout 2026 Q1 (shipped model)"], rep["overall"]

    # export the engine bundles
    support, sqid = support_table(stage, *prod_window)
    keys = ("roc_auc", "pred_to_obs", "cal_slope", "cal_intercept", "log_loss", "brier_skill")
    primary = dict(prod[winner][0], name=winner, calibration=prod_cals[winner][best_cal[winner]], support=support,
                   price_bins=pb, gates=ship_gates, gates_set_by=gates_set_by,
                   gate_detail={"holdout": g, **({"fresh": results["fresh"]["gates"]} if "fresh" in results else {})},
                   run=run_id, stage=stage, protocol=PROTOCOL, trained_window=list(prod_window),
                   calibration_fitted_on="last quarter of the training window (forward)", dataset_sha256=manifest.get("sample_sha256"),
                   evaluation_summary={k: evaluation[k] for k in keys}, holdout_summary={k: rep["overall"][k] for k in keys},
                   created=time.strftime("%Y-%m-%dT%H:%M:%S"), support_qid=sqid)
    alts = {"models": {m: prod[m][0] for m in ALTERNATIVES}, "calibrations": {m: prod_cals[m] for m in ALTERNATIVES}}
    out_dir = MODEL_ROOT / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, obj in ((f"{stage}_primary.json", primary), (f"{stage}_alternatives.json", alts)):
        p = out_dir / name
        if p.exists():
            raise FileExistsError(p)
        p.write_text(json.dumps(obj, default=V._jsonable), encoding="utf-8")
    exp.json("calibrators.json", {"development": cal_dev, "holdout": hold_cals, "production": prod_cals})
    exp.json(f"model_production_{winner}.json", prod[winner][0])
    config = {"model": winner, "stage": stage, "protocol": PROTOCOL, "correction": correction,
              "dataset": {k: manifest.get(k) for k in ("version", "pit_table", "sample_sha256", "file_sha256", "sample_pct_by_year", "rows")},
              "windows": W, "train_cap": TRAIN_CAP, "seed": SEED, "lgb": {k: v for k, v in LGB.items()}, "lr_c": LR_C,
              "candidates": list(BENCH) + list(MODELS), "calibrations": list(CALS), "bootstrap_reps": BOOT, "bundle_dir": str(out_dir)}
    exp.finish(config, results)
    if correction:
        with (HERE.parents[2] / "docs" / "bid" / "CORRECTIONS.md").open("a", encoding="utf-8") as fh:
            fh.write(f"- {time.strftime('%Y-%m-%d')} {run_id} stage {stage}: holdout recomputed after {', '.join(prior_runs)}. Reason: {correction}\n")
    say(f"  wrote {exp.d} and {out_dir}")
    results["ship_gates"] = ship_gates
    return results


def lag_check(run_id: str) -> dict:
    """History-lag sensitivity for a finished run: refit its chosen model on the lag30/60/90 samples (same lots, same
    windows) and compare RAW-score holdout metrics with the actual-date model refit the same way. No calibrator is
    reused across variants (review protocol-15). Its own process, so only one sample is in memory at a time."""
    out = {}
    for stage in WINDOWS:
        d0 = EXP_ROOT / f"{run_id}_{stage}"
        if not (d0 / "manifest.json").exists():
            continue
        sel = json.loads((d0 / "selection.json").read_text(encoding="utf-8"))
        res = {}
        for variant in ("actual", "lag30", "lag60", "lag90"):
            if not (DATA / variant / "sample.parquet").exists():
                res[variant] = f"unavailable: run build_bid_dataset_v2 --variant {variant}"
                continue
            d, man = load(variant)
            ok = stage_ok(d, stage)
            lot_u = np.random.default_rng(SEED).random(int(d["lot"].max()) + 1)
            tr, ev, info = split(d, ok, WINDOWS[stage]["holdout"], lot_u)
            params = F.fit_params(tr, stage)
            b, i = fit_model(sel["model"], tr, params, stage)
            p = score(b, i, ev).astype(float)
            m = V.metrics(ev["won"].to_numpy().astype(int), p, float(tr["won"].mean()))
            res[variant] = {"eval_rows": info["eval_rows"], "pit_table": man.get("pit_table"),
                            **{k: m[k] for k in ("roc_auc", "log_loss", "pred_to_obs", "cal_slope")}}
            say(f"  {stage} {variant}: raw auc {m['roc_auc']:.4f} log loss {m['log_loss']:.4f}")
            del d, tr, ev
        out[stage] = res
    path = EXP_ROOT / f"{run_id}_lag_check.json"
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(out, indent=2, default=V._jsonable), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("final", "initial", "both"), default="both")
    ap.add_argument("--lag-check", metavar="RUN_ID", help="history-lag sensitivity for a finished run")
    ap.add_argument("--correction", help="reason for recomputing a holdout already computed under this protocol")
    a = ap.parse_args()
    if a.lag_check:
        say(json.dumps(lag_check(a.lag_check), indent=1, default=V._jsonable))
        return
    run_id = time.strftime("bid_%Y%m%d_%H%M%S")
    df, manifest = load("actual")
    say(f"run {run_id}: {len(df):,} sample rows, {df['lot'].nunique():,} lots, sample sha {manifest.get('sample_sha256')}")
    stages = ("final", "initial") if a.stage == "both" else (a.stage,)
    summary = {}
    for s in stages:
        r = run_stage(s, df, manifest, run_id, a.correction)
        summary[s] = {"selected": r["selection"]["model"] + "+" + r["selection"]["calibration"], "gates": r["ship_gates"]}
    cur = MODEL_ROOT / "current.json"
    pointer = json.loads(cur.read_text(encoding="utf-8")) if cur.exists() else {}
    pointer.update({s: {"run": run_id, **summary[s]} for s in summary})
    cur.write_text(json.dumps(pointer, indent=2, default=V._jsonable), encoding="utf-8")
    say(json.dumps(summary, indent=1, default=V._jsonable))


if __name__ == "__main__":
    main()
