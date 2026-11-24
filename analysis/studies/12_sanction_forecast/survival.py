# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Survival models and metrics for the sanction forecast. Importable, tested (analysis/tests).

Every model returns cumulative probabilities F(h) = P(first AMCU decision within h months | features at t)
for h in HORIZONS, monotone in h by construction. Weights carry the case-cohort sampling (panel.py).

Models
  KMBaseline        weighted Kaplan-Meier: one curve for everyone (optionally per stratum)
  CoxL2             Cox proportional hazards, ridge penalty, Breslow ties and baseline
  DiscreteHazard    discrete-time hazard over the intervals (0,3], (3,6], (6,12], (12,24]:
                    logistic regression, or LightGBM (gradient-boosted survival)
Metrics
  cindex            weighted Harrell concordance (follow-up truncated at 24 months)
  horizon_metrics   ROC-AUC, PR-AUC, Brier, calibration, precision / recall / lift at budgets
  cluster_bootstrap resampling clusters (companies, or companies joined by a shared decision)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

HORIZONS = (3, 6, 12, 24)
INTERVALS = ((0, 3), (3, 6), (6, 12), (12, 24))
MONTH = 30.4375


# ------------------------------------------------------------------------------------ outcomes
def months_between(t: pd.Series, d: pd.Series) -> np.ndarray:
    """Calendar months from t to d: t + h months maps to exactly h (prediction dates fall on the 1st).

    A day count over 30.44 would put a row followed exactly to a cutoff two days short of the interval
    end, drop it as censored, and leave only the events in that interval (the defect of the first run)."""
    m = (d.dt.year - t.dt.year) * 12 + (d.dt.month - t.dt.month) + (d.dt.day - t.dt.day) / d.dt.days_in_month
    return m.to_numpy(float)


def outcome(t: pd.Series, next_dd: pd.Series, cutoff: pd.Timestamp, admin_end: pd.Timestamp) -> tuple[np.ndarray, np.ndarray]:
    """Time (months) and event, using only decisions dated before min(cutoff, admin_end).

    A decision on or after the cutoff is not yet known when the model is trained: the row is censored at
    the cutoff, never a negative. Follow-up is capped at 24 months."""
    end = min(cutoff, admin_end)
    follow = np.minimum(months_between(t, pd.Series(end, index=t.index)), HORIZONS[-1])
    ev_t = months_between(t, next_dd)
    event = np.isfinite(ev_t) & (next_dd < end).to_numpy() & (ev_t <= HORIZONS[-1])
    time = np.where(event, ev_t, np.maximum(follow, 0))
    return time, event.astype(int)


def horizon_label(time: np.ndarray, event: np.ndarray, h: float) -> tuple[np.ndarray, np.ndarray]:
    """Binary label at horizon h and whether it is known (event by h, or follow-up of at least h)."""
    y = (event == 1) & (time <= h)
    known = y | (time >= h)
    return y.astype(int), known


# ------------------------------------------------------------------------------------ helpers
def cumulative(hazards: np.ndarray) -> np.ndarray:
    """Per-interval hazards (n, k) -> cumulative incidence at each interval end (n, k), monotone."""
    hz = np.clip(hazards, 0, 1)
    return 1 - np.cumprod(1 - hz, axis=1)


def expand(time: np.ndarray, event: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Person-period rows for the discrete-time hazard: (row index, interval index, y).

    Interval k = (a, b] (the first includes 0). A row is in interval k if it was at risk at a and is observed
    to b: it survived past b, or had its event inside. A row censored inside (a, b) is dropped there."""
    rows, ks, ys = [], [], []
    for k, (a, b) in enumerate(INTERVALS):
        at_risk = (time > a) if k else np.ones(len(time), bool)
        inside = (event == 1) & (time <= b)
        keep = at_risk & ((time >= b) | inside)
        idx = np.flatnonzero(keep)
        rows.append(idx)
        ks.append(np.full(len(idx), k))
        ys.append(inside[idx].astype(int))
    return np.concatenate(rows), np.concatenate(ks), np.concatenate(ys)


class Design:
    """Numeric matrix for the linear models: train medians for gaps, a missing flag where gaps exist,
    standardization from the training rows, one-hot categories with training levels only."""

    def __init__(self, numeric: list[str], cats: list[str] = (), max_levels: int = 25):
        self.numeric, self.cats, self.max_levels = list(numeric), list(cats), max_levels

    def fit(self, X: pd.DataFrame, w: np.ndarray | None = None) -> "Design":
        self.med = X[self.numeric].median()
        self.flag = [c for c in self.numeric if X[c].isna().any()]
        self.levels = {c: list(X[c].value_counts().index[: self.max_levels]) for c in self.cats}
        M = self._raw(X)
        self.mu, self.sd = M.mean(0), M.std(0)
        self.sd[self.sd == 0] = 1
        self.names = (self.numeric + [f"{c} missing" for c in self.flag]
                      + [f"{c}={v}" for c in self.cats for v in self.levels[c]])
        return self

    def _raw(self, X: pd.DataFrame) -> np.ndarray:
        parts = [X[self.numeric].fillna(self.med).to_numpy(float),
                 X[self.flag].isna().to_numpy(float)]
        for c in self.cats:
            parts.append(np.column_stack([(X[c] == v).to_numpy(float) for v in self.levels[c]]))
        return np.column_stack(parts)

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        return (self._raw(X) - self.mu) / self.sd


# ------------------------------------------------------------------------------------ models
def km_curve(time: np.ndarray, event: np.ndarray, w: np.ndarray, points=HORIZONS) -> np.ndarray:
    """Weighted Kaplan-Meier cumulative incidence at the given points."""
    order = np.argsort(time)
    t, e, ww = time[order], event[order], w[order]
    uniq = np.unique(t[e == 1])
    at_risk_w = np.array([ww[t >= u].sum() for u in uniq]) if len(uniq) < 5000 else None
    if at_risk_w is None:  # vectorized for long curves
        rev = np.cumsum(ww[::-1])[::-1]
        at_risk_w = rev[np.searchsorted(t, uniq, side="left")]
    d = np.array([ww[(t == u) & (e == 1)].sum() for u in uniq])
    s = np.cumprod(1 - d / at_risk_w)
    out = []
    for p in points:
        i = np.searchsorted(uniq, p, side="right") - 1
        out.append(0.0 if i < 0 else 1 - s[i])
    return np.array(out)


class KMBaseline:
    """Historical event rate: one Kaplan-Meier curve, or one per stratum (e.g. previously sanctioned)."""

    def fit(self, time, event, w, strata=None):
        self.curve = km_curve(time, event, w)
        self.by = {}
        if strata is not None:
            for s in np.unique(strata):
                m = strata == s
                self.by[s] = km_curve(time[m], event[m], w[m])
        return self

    def predict(self, n: int, strata=None) -> np.ndarray:
        if strata is None or not self.by:
            return np.tile(self.curve, (n, 1))
        return np.vstack([self.by.get(s, self.curve) for s in strata])


class CoxL2:
    """Weighted Cox proportional hazards with a ridge penalty; Breslow ties and baseline hazard."""

    def __init__(self, l2: float = 1.0):
        self.l2 = l2

    @staticmethod
    def _order(time):
        o = np.argsort(-time, kind="mergesort")
        ts = time[o]
        # index of the last row (in descending order) with the same time: the full risk set for ties
        last = np.searchsorted(-ts, -ts, side="right") - 1
        return o, last

    def fit(self, X: np.ndarray, time: np.ndarray, event: np.ndarray, w: np.ndarray) -> "CoxL2":
        o, last = self._order(time)
        Xs, es, ws = X[o], event[o].astype(bool), w[o]
        W = ws[es].sum()

        def f(beta):
            eta = Xs @ beta
            eta -= eta.max()
            r = ws * np.exp(eta)
            S0 = np.cumsum(r)[last]
            S1 = np.cumsum(r[:, None] * Xs, axis=0)[last]
            ll = (ws[es] * (eta[es] - np.log(S0[es]))).sum()
            g = (ws[es, None] * (Xs[es] - S1[es] / S0[es, None])).sum(0)
            return -ll / W + 0.5 * self.l2 * beta @ beta, -g / W + self.l2 * beta

        res = minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 500})
        self.beta, self.converged, self.n_iter = res.x, bool(res.success), int(res.nit)
        # Breslow baseline cumulative hazard at the horizons
        eta = X @ self.beta
        self.shift = eta.max()
        r = w * np.exp(eta - self.shift)
        ev_times = np.unique(time[event == 1])
        rev = np.cumsum(r[np.argsort(time)][::-1])[::-1]
        S0 = rev[np.searchsorted(np.sort(time), ev_times, side="left")]
        dw = pd.Series(w[event == 1]).groupby(time[event == 1]).sum().reindex(ev_times).to_numpy()
        H = np.cumsum(dw / S0)
        self.H0 = np.array([H[np.searchsorted(ev_times, h, side="right") - 1] if (ev_times <= h).any() else 0.0
                            for h in HORIZONS])
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        rel = np.exp(X @ self.beta - self.shift)
        return 1 - np.exp(-np.outer(rel, self.H0))


class DiscreteHazard:
    """Discrete-time hazard on person-periods; kind 'logit' (ridge logistic) or 'lgbm' (boosted trees)."""

    def __init__(self, kind: str = "logit", C: float = 1.0, lgbm_params: dict | None = None):
        self.kind, self.C = kind, C
        self.params = {"objective": "binary", "learning_rate": 0.05, "num_leaves": 15, "min_child_samples": 200,
                       "subsample": 0.8, "subsample_freq": 1, "colsample_bytree": 0.8, "reg_lambda": 5.0,
                       "n_estimators": 1500, "num_threads": 4, "verbose": -1, "random_state": 2026}
        self.params.update(lgbm_params or {})

    def _pp(self, X, idx, k):
        K = np.zeros((len(idx), len(INTERVALS)))
        K[np.arange(len(idx)), k] = 1
        if self.kind == "logit":
            return np.column_stack([X[idx], K])
        return np.column_stack([X[idx], k])

    def fit(self, X, time, event, w, eval_set=None):
        idx, k, y = expand(time, event)
        Z, ww = self._pp(X, idx, k), w[idx]
        if self.kind == "logit":
            self.m = LogisticRegression(C=self.C, max_iter=3000).fit(Z, y, sample_weight=ww)
            self.rounds = None
        else:
            import lightgbm as lgb
            self.m = lgb.LGBMClassifier(**self.params)
            fit_kw = {"sample_weight": ww}
            if eval_set is not None:
                Xv, tv, ev, wv = eval_set
                iv, kv, yv = expand(tv, ev)
                fit_kw.update(eval_set=[(self._pp(Xv, iv, kv), yv)], eval_sample_weight=[wv[iv]],
                              callbacks=[lgb.early_stopping(100, verbose=False)])
            self.m.fit(Z, y, **fit_kw)
            self.rounds = int(self.m.best_iteration_ or self.params["n_estimators"])
        return self

    def hazards(self, X) -> np.ndarray:
        n = len(X)
        out = np.empty((n, len(INTERVALS)))
        for k in range(len(INTERVALS)):
            Z = self._pp(X, np.arange(n), np.full(n, k))
            out[:, k] = self.m.predict_proba(Z)[:, 1]
        return out

    def predict(self, X) -> np.ndarray:
        return cumulative(self.hazards(X))


def recalibrate(F: np.ndarray, factor: float) -> np.ndarray:
    """Scale every interval hazard by a common odds factor (intercept recalibration), keep monotone."""
    F = np.clip(F, 1e-9, 1 - 1e-9)
    S = 1 - F
    surv_prev = np.column_stack([np.ones(len(F)), S[:, :-1]])
    hz = 1 - S / surv_prev
    odds = hz / (1 - hz) * factor
    return cumulative(odds / (1 + odds))


# ------------------------------------------------------------------------------------ metrics
def cindex(time: np.ndarray, event: np.ndarray, risk: np.ndarray, w: np.ndarray | None = None) -> float:
    """Weighted Harrell C: among pairs where i had its event before j's time, the weight share with
    risk_i > risk_j (ties in risk count one half). O(n log n) with a Fenwick tree on risk ranks."""
    n = len(time)
    w = np.ones(n) if w is None else np.asarray(w, float)
    ranks = np.unique(risk, return_inverse=True)[1] + 1
    m = ranks.max()
    tree = np.zeros(m + 1)

    def add(i, v):
        while i <= m:
            tree[i] += v
            i += i & -i

    def pref(i):
        s = 0.0
        while i > 0:
            s += tree[i]
            i -= i & -i
        return s

    order = np.argsort(-time, kind="mergesort")
    num = den = total = 0.0
    i = 0
    while i < n:
        j = i
        while j < n and time[order[j]] == time[order[i]]:
            j += 1
        grp = order[i:j]
        for g in grp:                       # compare events at this time with rows strictly later
            if event[g] == 1 and total > 0:
                r = ranks[g]
                lower, upto = pref(r - 1), pref(r)
                num += w[g] * (lower + 0.5 * (upto - lower))
                den += w[g] * total
        for g in grp:
            add(ranks[g], w[g])
            total += w[g]
        i = j
    return num / den if den else float("nan")


def wquantile_bins(p: np.ndarray, w: np.ndarray, q: int = 10) -> np.ndarray:
    o = np.argsort(p)
    cw = np.cumsum(w[o]) / w.sum()
    b = np.empty(len(p), int)
    b[o] = np.minimum((cw * q).astype(int), q - 1)
    return b


def horizon_metrics(p: np.ndarray, y: np.ndarray, w: np.ndarray, budgets=(0.01, 0.05, 0.10)) -> dict:
    base = float(np.average(y, weights=w))
    out = {"n": int(len(y)), "weighted_n": float(w.sum()), "events": int(y.sum()), "base_rate": base,
           "roc_auc": float(roc_auc_score(y, p, sample_weight=w)) if 0 < y.sum() < len(y) else None,
           "pr_auc": float(average_precision_score(y, p, sample_weight=w)) if y.sum() else None,
           "brier": float(np.average((p - y) ** 2, weights=w)),
           "brier_null": float(np.average((base - y) ** 2, weights=w)),
           "mean_predicted": float(np.average(p, weights=w))}
    out["calibration_in_the_large"] = out["mean_predicted"] / base if base else None
    lp = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))
    if 0 < y.sum() < len(y):
        lr = LogisticRegression(C=1e6, max_iter=2000).fit(lp[:, None], y, sample_weight=w)
        out["calibration_slope"] = float(lr.coef_[0, 0])
    b = wquantile_bins(p, w)
    out["deciles"] = [{"bin": int(k), "predicted": float(np.average(p[b == k], weights=w[b == k])),
                       "observed": float(np.average(y[b == k], weights=w[b == k])),
                       "weighted_n": float(w[b == k].sum())} for k in range(10) if (b == k).any()]
    o = np.argsort(-p, kind="mergesort")
    cw = np.cumsum(w[o]) / w.sum()
    for bud in budgets:
        top = o[cw <= bud]
        if len(top) == 0:
            continue
        prec = float(np.average(y[top], weights=w[top]))
        out[f"top{int(bud * 100)}pct"] = {"precision": prec, "lift": prec / base if base else None,
                                          "recall": float((w[top] * y[top]).sum() / (w * y).sum()) if y.sum() else None}
    return out


def cluster_bootstrap(stat, clusters: np.ndarray, w: np.ndarray, n: int = 200, seed: int = 2026) -> np.ndarray:
    """stat(weights) on resampled clusters: each cluster's rows get weight x (times drawn)."""
    rng = np.random.default_rng(seed)
    u, inv = np.unique(clusters, return_inverse=True)
    vals = []
    for _ in range(n):
        cnt = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
        vals.append(stat(w * cnt[inv]))
    return np.array(vals, float)
