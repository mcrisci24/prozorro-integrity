# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Unit and leakage-prevention tests for the sanction forecast (analysis/studies/12_sanction_forecast).

Synthetic data only: these test the code paths, never stand in for warehouse results (CLAUDE.md).

    py -3.12 -m pytest analysis/tests/test_sanction_forecast.py -q
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1] / "studies" / "12_sanction_forecast"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import panel as P  # noqa: E402
import survival as S  # noqa: E402


# ------------------------------------------------------------------ leakage: the SQL itself
def test_every_feature_join_is_strictly_before_t():
    sql = P.panel_sql()
    # every join of the bid CTE used for features is bounded by "< p.t" (or "< o.t" for the contacts)
    for m in re.finditer(r"JOIN bid b ON ([^\n]+)", sql):
        assert "b.d < p.t" in m.group(1) or "b.d < o.t" in m.group(1), m.group(0)
    assert "cd.d < o.t" in sql                                   # contacts as of t, every t
    assert f"s.dd < DATEADD(day, -{P.PUB_LAG}, p.t)" in sql      # own prior decisions, with publication lag
    assert f"s.first_dd < DATEADD(day, -{P.PUB_LAG}, r.t)" in sql  # co-bidders' prior decisions
    assert "m.dp < p.t" in sql                                   # DASU conclusions published before t
    assert "s.dd >= p.t" in sql                                  # outcomes only on or after t


def test_registry_status_and_owners_are_not_features():
    sql = P.panel_sql()
    assert "STAN" not in sql.upper().replace("STANDARD", "")
    assert "OWNERS" not in sql.upper()


def test_score_population_is_not_sampled():
    assert "HASH(" not in P.panel_sql(score=True)
    assert "HASH(" in P.panel_sql(score=False)


def _frame(**over):
    t = pd.Timestamp("2023-01-01")
    row = {"t": t, "edrpou": "12345678", "w": 1.0, "bids_12m": 3.0, "last_bid": t - pd.Timedelta(days=5),
           "first_bid": t - pd.Timedelta(days=300), "next_dd": t + pd.Timedelta(days=100), "days_since_decision": np.nan,
           "reg": pd.Timestamp("2010-01-01")}
    row.update(over)
    return pd.DataFrame([row])


def test_check_accepts_a_clean_row():
    P.check(_frame())


@pytest.mark.parametrize("over, msg", [
    ({"last_bid": pd.Timestamp("2023-01-01")}, "feature bid on or after t"),
    ({"next_dd": pd.Timestamp("2022-12-31")}, "outcome before t"),
    ({"days_since_decision": 10.0}, "publication lag"),
    ({"bids_12m": 0.0}, "ineligible"),
])
def test_check_rejects_leakage(over, msg):
    with pytest.raises(AssertionError, match=msg):
        P.check(_frame(**over))


# ------------------------------------------------------------------ censoring and labels
def test_decision_after_cutoff_is_censored_not_negative():
    t = pd.Series(pd.to_datetime(["2022-10-01"]))
    nd = pd.Series(pd.to_datetime(["2023-03-01"]))
    time, event = S.outcome(t, nd, pd.Timestamp("2023-01-01"), pd.Timestamp("2026-08-31"))
    assert event[0] == 0 and time[0] == pytest.approx(3.0)
    y, known = S.horizon_label(time, event, 12)
    assert not known[0]                       # unknown at 12 months, so it can never be a negative


def test_follow_up_to_a_cutoff_reaches_the_interval_end():
    # the first run's defect: 1 Jan 2021 to 1 Jan 2023 must be exactly 24 months, not 23.98
    t = pd.Series(pd.to_datetime(["2021-01-01", "2022-01-01", "2024-01-01"]))
    time, event = S.outcome(t, pd.Series([pd.NaT] * 3), pd.Timestamp("2023-01-01"), pd.Timestamp("2026-08-31"))
    assert time[:2].tolist() == [24.0, 12.0]
    idx, k, y = S.expand(time[:2], event[:2])
    assert (k[idx == 0] == 3).any() and (k[idx == 1] == 2).any() and y.sum() == 0


def test_decision_on_the_cutoff_day_is_not_known():
    t = pd.Series(pd.to_datetime(["2022-01-01"]))
    time, event = S.outcome(t, pd.Series(pd.to_datetime(["2023-01-01"])), pd.Timestamp("2023-01-01"), pd.Timestamp("2026-08-31"))
    assert event[0] == 0


def test_follow_up_capped_at_24_months():
    t = pd.Series(pd.to_datetime(["2021-01-01"]))
    time, event = S.outcome(t, pd.Series([pd.NaT]), pd.Timestamp("2026-08-31"), pd.Timestamp("2026-08-31"))
    assert event[0] == 0 and time[0] == 24


def test_expand_boundaries():
    time = np.array([3.0, 4.0, 4.0, 30.0, 0.0])
    event = np.array([1, 1, 0, 0, 1])
    idx, k, y = S.expand(time, event)
    got = sorted(zip(idx.tolist(), k.tolist(), y.tolist()))
    # row 0: event exactly at 3 -> interval 0; row 1: event in (3, 6]; row 2: censored inside (3, 6) -> only interval 0
    # row 3: survived all four; row 4: event at time 0 -> interval 0
    assert got == [(0, 0, 1), (1, 0, 0), (1, 1, 1), (2, 0, 0), (3, 0, 0), (3, 1, 0), (3, 2, 0), (3, 3, 0), (4, 0, 1)]


def test_cumulative_is_monotone_and_recalibration_keeps_it():
    rng = np.random.default_rng(0)
    hz = rng.uniform(0, 0.3, size=(500, 4))
    F = S.cumulative(hz)
    assert (np.diff(F, axis=1) >= 0).all()
    G = S.recalibrate(F, 2.5)
    assert (np.diff(G, axis=1) >= -1e-12).all() and (G >= F - 1e-12).all()
    assert np.allclose(S.recalibrate(F, 1.0), F)


# ------------------------------------------------------------------ models
def test_km_without_censoring_equals_the_fraction():
    time = np.array([1, 2, 5, 10, 30, 30, 30, 30.0])
    event = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    F = S.km_curve(time, event, np.ones(8))
    assert F.tolist() == pytest.approx([2 / 8, 3 / 8, 4 / 8, 4 / 8])


def test_cox_recovers_the_sign_and_predicts_monotone():
    rng = np.random.default_rng(1)
    n = 3000
    x = rng.normal(size=(n, 2))
    T = rng.exponential(30 / np.exp(0.8 * x[:, 0]))
    event = (T < 24).astype(int)
    time = np.minimum(T, 24)
    m = S.CoxL2(l2=1e-4).fit(x, time, event, np.ones(n))
    assert m.beta[0] == pytest.approx(0.8, abs=0.12) and abs(m.beta[1]) < 0.12
    F = m.predict(x)
    assert (np.diff(F, axis=1) >= 0).all()


def test_discrete_logit_ranks_the_signal():
    rng = np.random.default_rng(2)
    n = 4000
    x = rng.normal(size=(n, 1))
    T = rng.exponential(40 / np.exp(1.0 * x[:, 0]))
    event = (T < 24).astype(int)
    time = np.minimum(T, 24)
    F = S.DiscreteHazard("logit", C=10).fit(x, time, event, np.ones(n)).predict(x)
    assert np.corrcoef(F[:, 2], x[:, 0])[0, 1] > 0.9


# ------------------------------------------------------------------ metrics
def _brute_c(time, event, risk, w):
    num = den = 0.0
    for i in range(len(time)):
        if not event[i]:
            continue
        for j in range(len(time)):
            if time[j] > time[i]:
                den += w[i] * w[j]
                num += w[i] * w[j] * (1.0 if risk[i] > risk[j] else 0.5 if risk[i] == risk[j] else 0.0)
    return num / den


def test_cindex_matches_brute_force_with_ties_and_weights():
    rng = np.random.default_rng(3)
    time = rng.integers(1, 10, 60).astype(float)
    event = rng.integers(0, 2, 60)
    risk = rng.integers(0, 5, 60).astype(float)
    w = rng.uniform(0.5, 3, 60)
    assert S.cindex(time, event, risk, w) == pytest.approx(_brute_c(time, event, risk, w))


def test_cindex_perfect_and_reversed():
    time = np.arange(1, 11, dtype=float)
    event = np.ones(10, int)
    assert S.cindex(time, event, -time) == pytest.approx(1.0)
    assert S.cindex(time, event, time) == pytest.approx(0.0)


def test_lift_at_budget():
    p = np.linspace(0, 1, 100)
    y = (p > 0.9).astype(int)
    m = S.horizon_metrics(p, y, np.ones(100))
    assert m["top10pct"]["precision"] == pytest.approx(1.0)
    assert m["top10pct"]["lift"] == pytest.approx(1 / y.mean())


def test_cluster_bootstrap_keeps_clusters_together():
    clusters = np.array(["a", "a", "b", "b"])
    w = np.ones(4)
    vals = S.cluster_bootstrap(lambda ww: (ww[0] == ww[1]) and (ww[2] == ww[3]), clusters, w, n=50)
    assert vals.all()
