# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Aggregate AMCU enforcement intensity: the monthly rate of new liability findings, and forecasts of it made
with information available at each cutoff only.

  lambda(m) = companies first named in a finding dated in month m / eligible companies (exposure)

At a cutoff c a month counts only if it is mature (its end + MATURE_DAYS <= c) and only findings already listed
in a weekly snapshot before c are counted (point-in-time register). Immature months are left out of the fit; they
are never treated as quiet.

Forecast methods (all fitted on mature months only):
  recent6         mean of the last 6 mature months
  hist_mean       mean of all mature months since 2021-01
  seasonal_naive  the same calendar month in the latest mature year
  same_quarter    mean of the same calendar quarter over the last two mature years
  poisson_trend   Poisson regression, log rate = trend + quarter-of-year, exposure-weighted
  poisson_level   Poisson regression with quarter-of-year and a level for the last 12 months (no trend)
  ets_season      exponential smoothing of the deseasonalized log rate (alpha 0.3) plus quarter effects
SARIMA and state-space models were not fitted: statsmodels is not installed (adding it needs a download), and
with 30-60 mature monthly points their extra parameters are poorly identified. Negative binomial regression
gives the same mean structure as Poisson here; it changes intervals, not point forecasts.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

MATURE_DAYS = 60
METHODS = ["recent6", "hist_mean", "seasonal_naive", "same_quarter", "poisson_trend", "poisson_level", "ets_season"]


def monthly_counts(pit: pd.DataFrame) -> pd.DataFrame:
    """One row per (month, company) first named in that month, with when it became listed."""
    x = pit[["code", "dd", "first_seen", "left_censored"]].copy()
    x["seen"] = np.where(x.left_censored, x.dd + pd.Timedelta(days=30), x.first_seen)
    x["seen"] = pd.to_datetime(x.seen)
    x["m"] = x.dd.dt.to_period("M")
    return x.sort_values("dd").drop_duplicates(["code", "m"])


def series_at(events: pd.DataFrame, exposure: pd.Series, cutoff: pd.Timestamp, start="2021-01") -> pd.DataFrame:
    """Mature monthly rates as known at the cutoff."""
    months = pd.period_range(start, (cutoff - pd.Timedelta(days=MATURE_DAYS)).to_period("M") - 1, freq="M")
    months = [m for m in months if m.end_time + pd.Timedelta(days=MATURE_DAYS) <= cutoff]
    known = events[events.seen < cutoff]
    n = known.groupby("m").size().reindex(months, fill_value=0)
    e = exposure.reindex(months).interpolate().bfill().ffill()
    return pd.DataFrame({"n": n.values, "e": e.values, "rate": n.values / e.values}, index=pd.PeriodIndex(months))


def forecast(s: pd.DataFrame, months: list, method: str) -> np.ndarray:
    """Rates for the requested future months from the mature series s."""
    if len(s) == 0:
        return np.full(len(months), np.nan)
    q = np.array([m.quarter for m in months])
    if method == "recent6":
        return np.full(len(months), s.rate.iloc[-6:].mean())
    if method == "hist_mean":
        return np.full(len(months), s.n.sum() / s.e.sum())
    if method == "seasonal_naive":
        last = {m.month: r for m, r in zip(s.index, s.rate)}
        return np.array([last.get(m.month, s.rate.mean()) for m in months])
    if method == "same_quarter":
        recent = s[s.index >= s.index[-1] - 23]
        qm = recent.groupby([p.quarter for p in recent.index]).apply(lambda g: g.n.sum() / g.e.sum())
        return np.array([qm.get(x, s.rate.mean()) for x in q])
    t0 = s.index[0]
    tt = np.array([(p - t0).n for p in s.index], float)
    Q = np.eye(4)[[p.quarter - 1 for p in s.index]][:, 1:]
    if method in ("poisson_trend", "poisson_level"):
        if method == "poisson_trend":
            X = np.column_stack([tt / 12, Q])
            Xf = np.column_stack([np.array([(m - t0).n for m in months], float) / 12, np.eye(4)[q - 1][:, 1:]])
        else:
            recent = (np.arange(len(s)) >= len(s) - 12).astype(float)
            X = np.column_stack([recent, Q])
            Xf = np.column_stack([np.ones(len(months)), np.eye(4)[q - 1][:, 1:]])
        m = PoissonRegressor(alpha=1e-4, max_iter=1000).fit(X, s.rate.values, sample_weight=s.e.values)
        return m.predict(Xf)
    if method == "ets_season":
        lr = np.log(np.maximum(s.rate.values, 0.5 / s.e.values))
        qs = np.array([p.quarter for p in s.index])
        eff = {k: lr[qs == k].mean() - lr.mean() for k in range(1, 5)}
        des = lr - np.array([eff[k] for k in qs])
        level = des[0]
        for v in des[1:]:
            level = 0.3 * v + 0.7 * level
        return np.exp(level + np.array([eff.get(k, 0.0) for k in q]))
    raise ValueError(method)


def window_months(t: pd.Timestamp, a: int, b: int) -> list:
    """Calendar months of the interval (a, b] months after t (t is the 1st of a month)."""
    start = (t + pd.DateOffset(months=a)).to_period("M")
    return list(pd.period_range(start, periods=b - a, freq="M"))


def evaluate_methods(events: pd.DataFrame, exposure: pd.Series, cutoffs: list, horizons=(3, 6, 12), end="2026-07") -> pd.DataFrame:
    """Rolling-origin accuracy of the cumulative rate over the next h months: log(forecast / actual)."""
    full = series_at(events, exposure, pd.Timestamp("2026-09-28"))
    rows = []
    for c in cutoffs:
        c = pd.Timestamp(c)
        s = series_at(events, exposure, c)
        for h in horizons:
            ms = window_months(c, 0, h)
            if ms[-1] > pd.Period(end, "M"):
                continue
            actual = full.reindex(ms)
            if actual.rate.isna().any():
                continue
            for meth in METHODS:
                f = forecast(s, ms, meth)
                rows.append({"cutoff": str(c.date()), "h": h, "method": meth, "forecast": float(f.sum()),
                             "actual": float(actual.rate.sum()), "log_ratio": float(np.log(f.sum() / actual.rate.sum()))})
    return pd.DataFrame(rows)
