# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Evaluation and experiment preservation for the bid-intelligence models (imported by the study scripts).

Metrics put calibration first: Brier, Brier skill against the training base rate, log loss, calibration intercept and
slope, predicted-to-observed ratio, expected calibration error and a reliability table, next to ROC AUC and PR AUC.
Confidence intervals come from a bootstrap over lots (all bids of a lot stay together). Lot-level checks: whether the
highest-scored bidder won, and how far each lot's probabilities are from summing to one.

Every experiment is saved under data/gold/bid/experiments/<id>/ with its configuration, dataset hash, temporal
cutoffs, individual predictions with ids and outcomes, metrics and any calibrator, and indexed in index.jsonl, so new
evaluations never need retraining.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def calibration_line(y, p) -> tuple[float, float]:
    """Intercept and slope of a logistic recalibration y ~ a + b * logit(p) (ideal 0 and 1); logits bounded at +-12."""
    from sklearn.linear_model import LogisticRegression
    x = np.clip(logit(p), -12, 12).reshape(-1, 1); y = np.asarray(y, int)
    m = LogisticRegression(C=np.inf, max_iter=1000).fit(x, y)
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def metrics(y, p, base_rate_train: float | None = None) -> dict:
    from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
    y = np.asarray(y, int); p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    ref = base_rate_train if base_rate_train is not None else y.mean()
    brier = brier_score_loss(y, p)
    a, b = calibration_line(y, p)
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = sum(abs(p[bins == k].mean() - y[bins == k].mean()) * (bins == k).mean() for k in range(10) if (bins == k).any())
    return {"n": int(len(y)), "base_rate": float(y.mean()), "mean_p": float(p.mean()), "pred_to_obs": float(p.mean() / max(y.mean(), EPS)),
            "roc_auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else float("nan"),
            "pr_auc": float(average_precision_score(y, p)) if 0 < y.mean() < 1 else float("nan"),
            "brier": float(brier), "brier_skill": float(1 - brier / (ref * (1 - ref))),
            "log_loss": float(log_loss(y, p, labels=[0, 1])), "cal_intercept": a, "cal_slope": b, "ece": float(ece)}


def reliability(y, p, bins: int = 10) -> list[dict]:
    y = np.asarray(y, int); p = np.asarray(p, float)
    q = pd.qcut(p, bins, labels=False, duplicates="drop")
    out = []
    for k in sorted(set(q)):
        m = q == k
        out.append({"bin": int(k), "n": int(m.sum()), "mean_p": float(p[m].mean()), "observed": float(y[m].mean())})
    return out


def bootstrap_ci(df: pd.DataFrame, fn, reps: int = 200, seed: int = 7, cluster: str = "lot") -> tuple[float, float]:
    """95% interval of fn(sub-frame) over a bootstrap that resamples whole lots."""
    rng = np.random.default_rng(seed)
    groups = df.groupby(cluster).indices
    keys = np.array(list(groups.keys()), dtype=object)
    vals = []
    for _ in range(reps):
        pick = rng.integers(0, len(keys), len(keys))
        idx = np.concatenate([groups[k] for k in keys[pick]])
        try:
            vals.append(fn(df.iloc[idx]))
        except ValueError:
            continue
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def lot_checks(df: pd.DataFrame, pcol: str) -> dict:
    """Highest-scored bidder wins (awarded lots with 2+ bidders) and how far a lot's probabilities sum from 1."""
    g = df[df["eval_n_bids"] >= 2].groupby("lot")
    top = g.apply(lambda x: int(x.loc[x[pcol].idxmax(), "won"] == 1) if x["won"].sum() == 1 else np.nan, include_groups=False).dropna()
    sums = df.groupby("lot")[pcol].sum()
    aw = df.groupby("lot")["won"].max()
    return {"lots_with_2plus_and_one_winner": int(len(top)), "top_scored_bidder_won": float(top.mean()) if len(top) else float("nan"),
            "sum_p_per_lot_median": float(sums.median()), "sum_p_per_lot_p10": float(sums.quantile(0.1)),
            "sum_p_per_lot_p90": float(sums.quantile(0.9)), "share_lots_awarded": float(aw.mean())}


def slice_table(df: pd.DataFrame, pcol: str, slices: dict, base_rate_train: float) -> dict:
    out = {}
    for name, mask in slices.items():
        sub = df[mask]
        if len(sub) >= 200 and 0 < sub["won"].mean() < 1:
            out[name] = metrics(sub["won"], sub[pcol], base_rate_train)
    return out


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def git_state(root: Path) -> dict:
    try:
        sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], text=True).strip()
        dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip())
    except Exception:
        sha, dirty = "unknown", True
    return {"commit": sha, "dirty": dirty}


def save_experiment(root_dir: Path, exp_id: str, config: dict, preds: pd.DataFrame, results: dict, extra_files: dict | None = None) -> Path:
    """Write config, predictions (with ids and outcomes) and metrics for one experiment, and index it."""
    d = root_dir / exp_id
    d.mkdir(parents=True, exist_ok=True)
    import lightgbm, sklearn  # noqa: F401  (versions recorded)
    config = dict(config, saved_at=time.strftime("%Y-%m-%dT%H:%M:%S"), python=platform.python_version(),
                  packages={"numpy": np.__version__, "pandas": pd.__version__, "sklearn": __import__("sklearn").__version__,
                            "lightgbm": __import__("lightgbm").__version__})
    (d / "config.json").write_text(json.dumps(config, indent=2, default=str), encoding="utf-8")
    preds.to_csv(d / "predictions.csv.gz", index=False, compression="gzip")
    (d / "metrics.json").write_text(json.dumps(results, indent=2, default=float), encoding="utf-8")
    for name, payload in (extra_files or {}).items():
        (d / name).write_text(payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=float), encoding="utf-8")
    with (root_dir / "index.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": exp_id, "saved_at": config["saved_at"], "model": config.get("model"),
                            "dataset": config.get("dataset"), "test": results.get("test", {}).get("overall", {})}, default=float) + "\n")
    return d
