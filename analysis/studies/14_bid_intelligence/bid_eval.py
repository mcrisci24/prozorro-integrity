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
    import warnings
    from sklearn.linear_model import LogisticRegression
    x = np.clip(logit(p), -12, 12).reshape(-1, 1); y = np.asarray(y, int)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)      # sklearn notes that C=inf means no penalty
        m = LogisticRegression(C=np.inf, max_iter=1000).fit(x, y)
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def metrics(y, p, base_rate_train: float | None = None) -> dict:
    from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
    y = np.asarray(y, int); p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    ref = base_rate_train if base_rate_train is not None else y.mean()
    brier = brier_score_loss(y, p)
    ref_brier = float(np.mean((ref - y) ** 2))          # the base-rate forecast's Brier on these rows (review protocol-2)
    a, b = calibration_line(y, p)
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = sum(abs(p[bins == k].mean() - y[bins == k].mean()) * (bins == k).mean() for k in range(10) if (bins == k).any())
    return {"n": int(len(y)), "base_rate": float(y.mean()), "mean_p": float(p.mean()), "pred_to_obs": float(p.mean() / max(y.mean(), EPS)),
            "roc_auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else float("nan"),
            "pr_auc": float(average_precision_score(y, p)) if 0 < y.mean() < 1 else float("nan"),
            "brier": float(brier), "brier_skill": float(1 - brier / ref_brier) if ref_brier > 0 else float("nan"),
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
    """Highest-scored bidder wins (lots with 2+ bidders and one winner) and how far a lot's probabilities sum from 1."""
    d = df[["lot", "won", "eval_n_bids", pcol]]
    g = d.groupby("lot", sort=False)
    wins = g["won"].transform("sum")
    multi = d[(d["eval_n_bids"] >= 2) & (wins == 1)]
    top = multi.loc[multi.groupby("lot", sort=False)[pcol].idxmax(), "won"] if len(multi) else pd.Series(dtype=float)
    sums, aw = g[pcol].sum(), g["won"].max()
    return {"lots_with_2plus_and_one_winner": int(len(top)), "top_scored_bidder_won": float(top.mean()) if len(top) else float("nan"),
            "sum_p_per_lot_median": float(sums.median()), "sum_p_per_lot_p10": float(sums.quantile(0.1)),
            "sum_p_per_lot_p90": float(sums.quantile(0.9)), "share_lots_awarded": float(aw.mean())}


# weighted statistics for the Poisson lot bootstrap: fn(y, p, w)
def w_auc(y, p, w):
    from sklearn.metrics import roc_auc_score
    return roc_auc_score(y, p, sample_weight=w)


def w_pred_obs(y, p, w):
    return float((w * p).sum() / max((w * y).sum(), EPS))


def w_log_loss(y, p, w):
    p = np.clip(p, EPS, 1 - EPS)
    return float(-(w * (y * np.log(p) + (1 - y) * np.log(1 - p))).sum() / w.sum())


def w_brier(y, p, w):
    return float((w * (p - y) ** 2).sum() / w.sum())


def w_pr_auc(y, p, w):
    from sklearn.metrics import average_precision_score
    return float(average_precision_score(y, p, sample_weight=w))


def w_brier_skill(y, p, w, ref):
    r = float((w * (ref - y) ** 2).sum() / w.sum())
    return 1.0 - w_brier(y, p, w) / r if r > 0 else float("nan")


def w_cal_line(y, p, w):
    import warnings
    from sklearn.linear_model import LogisticRegression
    x = np.clip(logit(p), -12, 12).reshape(-1, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        m = LogisticRegression(C=np.inf, max_iter=1000).fit(x, y, sample_weight=w)
    return float(m.intercept_[0]), float(m.coef_[0, 0])


def w_ece(y, p, w):
    bins = np.clip((p * 10).astype(int), 0, 9)
    tot = w.sum()
    out = 0.0
    for k in range(10):
        m = bins == k
        wk = w[m].sum()
        if wk > 0:
            out += abs((w[m] * p[m]).sum() / wk - (w[m] * y[m]).sum() / wk) * wk / tot
    return float(out)


def top_bidder_by_lot(df: pd.DataFrame, pcol: str) -> pd.Series:
    """Per eligible lot (2+ bids, one winner): 1 if the highest-scored bid won, else 0; indexed by lot."""
    d = df[["lot", "won", "eval_n_bids", pcol]]
    wins = d.groupby("lot", sort=False)["won"].transform("sum")
    multi = d[(d["eval_n_bids"] >= 2) & (wins == 1)]
    if not len(multi):
        return pd.Series(dtype=float)
    top = multi.loc[multi.groupby("lot", sort=False)[pcol].idxmax(), ["lot", "won"]]
    return top.set_index("lot")["won"].astype(float)


def lot_bootstrap(lot: np.ndarray, stats, reps: int = 200, seed: int = 7, lot_stats=None) -> dict:
    """95% intervals under a Poisson bootstrap over lots: every bid of a lot shares one Poisson(1) weight.

    `lot` holds integer lot codes. `stats` is fn(w) -> {name: value} for row weights w (one call per replicate, so
    paired differences use the same resample), or a dict {name: fn(w) -> value}. `lot_stats(codes, wl)`, optional,
    gets the sorted unique lot codes and their weights in the same replicate, for lot-level statistics."""
    fn = stats if callable(stats) else (lambda w: {k: f(w) for k, f in stats.items()})
    rng = np.random.default_rng(seed)
    codes, lot = np.unique(lot, return_inverse=True)
    vals: dict[str, list] = {}
    for _ in range(reps):
        wl = rng.poisson(1.0, len(codes)).astype(float)
        w = wl[lot]
        try:
            out = fn(w)
            if lot_stats is not None:
                out.update(lot_stats(codes, wl))
        except ValueError:
            continue
        for k, v in out.items():
            vals.setdefault(k, []).append(v)
    return {k: (float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))) for k, v in vals.items()}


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


def git_state(root: Path, scope: Path | None = None) -> dict:
    """Commit, and whether files under scope (default: this study folder) differ from it."""
    scope = scope or Path(__file__).resolve().parent
    try:
        sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], text=True).strip()
        dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--", str(scope)], text=True).strip())
    except Exception:
        sha, dirty = "unknown", True
    return {"commit": sha, "dirty_in_scope": dirty, "scope": str(scope)}


def _versions() -> dict:
    out = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}
    for mod in ("sklearn", "lightgbm", "pyarrow"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception:
            out[mod] = None
    return out


ID_COLS = ("tid", "tender_id", "lot_id", "bid_id", "edrpou", "buyer_id", "cpv", "cpv2", "region", "method")


def _jsonable(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


class ExperimentWriter:
    """Write one experiment once, file by file; manifest.json (checksums) last, then one line in index.jsonl.

    An existing experiment id is never overwritten: a correction gets a new id. A folder without manifest.json is
    an incomplete run."""

    def __init__(self, root_dir: Path, exp_id: str):
        self.root, self.id, self.d = root_dir, exp_id, root_dir / exp_id
        if self.d.exists():
            raise FileExistsError(f"experiment {exp_id} already exists; use a new id")
        self.d.mkdir(parents=True)
        self.files, self.rows = [], 0

    def parquet(self, name: str, df: pd.DataFrame) -> None:
        df = df.copy()
        for c in ID_COLS:
            if c in df.columns:
                df[c] = df[c].astype("string")
        df.to_parquet(self.d / name, index=False)
        self.files.append(name); self.rows += len(df)

    def json(self, name: str, obj) -> None:
        (self.d / name).write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=2, default=_jsonable), encoding="utf-8")
        self.files.append(name)

    def finish(self, config: dict, results: dict) -> Path:
        config = dict(config, saved_at=time.strftime("%Y-%m-%dT%H:%M:%S"), versions=_versions(),
                      git=git_state(Path(__file__).resolve().parents[3]))
        self.json("config.json", config)
        self.json("metrics.json", results)
        manifest = {"id": self.id, "files": {n: file_hash(self.d / n) for n in self.files}, "rows": int(self.rows),
                    "saved_at": config["saved_at"]}
        (self.d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        with (self.root / "index.jsonl").open("a", encoding="utf-8") as f:
            hold = results.get("holdout", {})
            f.write(json.dumps({"id": self.id, "saved_at": config["saved_at"], "model": config.get("model"), "stage": config.get("stage"),
                                "protocol": config.get("protocol"), "dataset": config.get("dataset"),
                                "holdout": hold.get("selected", {}).get("overall", hold.get("overall", {})),
                                "gates": {k: hold.get("gates", {}).get(k) for k in ("ranking", "calibration")}},
                               default=_jsonable) + "\n")
        return self.d


def save_experiment(root_dir: Path, exp_id: str, config: dict, preds: pd.DataFrame, results: dict,
                    extra_files: dict | None = None) -> Path:
    """One-call form of ExperimentWriter: predictions.parquet, metrics, extras, config, manifest last."""
    w = ExperimentWriter(root_dir, exp_id)
    w.parquet("predictions.parquet", preds)
    for name, payload in (extra_files or {}).items():
        w.json(name, payload)
    return w.finish(config, results)


def gates_v3(df: pd.DataFrame, p: np.ndarray, base: float, reps: int = 200, seed: int = 7, baseline_p=None) -> dict:
    """B1 v3 section 2 and 7A (as revised in v3.1). df needs won, lot, method, fb_bids. Ranking compares with
    `baseline_p`, the pre-bid price-only M1; the post-bid price position (eval_cheapest, if present) is context only."""
    y = df["won"].to_numpy().astype(int)
    p = np.asarray(p, float)
    lot = df["lot"].to_numpy()
    if baseline_p is None:
        raise ValueError("B1 v3.1: ranking needs the pre-bid baseline (M1) scores")
    base_score = np.asarray(baseline_p, float)
    post = df["eval_cheapest"].to_numpy().astype(float) if "eval_cheapest" in df else None
    o = metrics(y, p, base)

    def stats(w):
        a, b = w_cal_line(y, p, w)
        return {"pred_to_obs": w_pred_obs(y, p, w), "roc_auc": w_auc(y, p, w), "cal_slope": b, "cal_intercept": a,
                "auc_minus_baseline": w_auc(y, p, w) - w_auc(y, base_score, w)}
    ci = lot_bootstrap(lot, stats, reps=reps, seed=seed)
    masks = {f"procedure {m}": (df["method"] == m).to_numpy() for m in df["method"].astype(str).unique()}
    masks.update({"new supplier at buyer": (df["fb_bids"] == 0).to_numpy(), "returning supplier at buyer": (df["fb_bids"] > 0).to_numpy()})
    sl = {}
    for name, m in masks.items():
        if m.sum() >= 1000 and 0 < y[m].mean() < 1:
            sci = lot_bootstrap(lot[m], lambda w, m=m: {"po": w_pred_obs(y[m], p[m], w)}, reps=reps, seed=seed)["po"]
            sl[name] = {"n": int(m.sum()), "pred_to_obs": float(p[m].mean() / y[m].mean()), "ci95": sci, "inside": 0.8 <= sci[0] and sci[1] <= 1.25}
        else:
            sl[name] = {"n": int(m.sum()), "note": "under 1,000 resolved bids: not validated"}
    calibration = bool(0.9 <= ci["pred_to_obs"][0] and ci["pred_to_obs"][1] <= 1.1 and 0.8 <= o["cal_slope"] <= 1.2
                       and abs(o["cal_intercept"]) <= 0.2 and all(v.get("inside", True) for v in sl.values()))
    ranking = bool(o["roc_auc"] >= 0.70 and ci["auc_minus_baseline"][0] > 0)
    context = {"baseline_auc": float(roc_auc_score_safe(y, base_score)),
               "postbid_price_position_auc": float(roc_auc_score_safe(y, post)) if post is not None else None}
    return {"ranking": ranking, "calibration": calibration, "overall": o, "ci95": ci, "slices": sl, "context": context,
            "not_validated": [k for k, v in sl.items() if "note" in v]}


def roc_auc_score_safe(y, s):
    from sklearn.metrics import roc_auc_score
    return roc_auc_score(y, s) if 0 < np.mean(y) < 1 else float("nan")
