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


# ------------------------------------------------------------------ phase II: point-in-time design (panel_pit, experiments)
import panel_pit as PP  # noqa: E402
import experiments as EX  # noqa: E402
import intensity as IN  # noqa: E402


def _w_pit_expr(sql: str) -> str:
    i = sql.index("AS stratum,")
    return sql[i: sql.index("AS w_pit", i)]


def test_point_in_time_sample_uses_no_future_information():
    sql = PP.panel_sql()
    expr = _w_pit_expr(sql)
    assert "ever" not in expr and "e.code" not in expr          # the ever-named list only feeds w_old
    assert "own_pub" in expr and "cob_pub" in expr and "bids_12m_all" in expr
    assert "s.first_seen < p.t" in sql                           # own and co-bidder findings must be public at t


def test_publication_aware_history_features():
    sql = PP.panel_sql()
    assert "s.seen < p.t AND s.dd < p.t" in sql                  # prior findings counted once listed
    assert "sp.first_seen < r.t" in sql                          # co-bidders' findings counted once listed


def test_no_appeal_or_review_status_in_features_or_labels():
    sql = PP.panel_sql().lower()
    for bad in ("court_", "status_last", "review_"):
        assert bad not in sql


def test_finding_listed_after_the_cutoff_is_not_a_training_event():
    df = pd.DataFrame({"t": pd.to_datetime(["2022-07-01", "2022-07-01"]),
                       "next_dd": pd.to_datetime(["2022-09-01", "2022-09-01"]),
                       "next_seen": pd.to_datetime(["2022-09-05", "2023-05-15"])})
    tm, ev = EX.labels(df, pd.Timestamp("2023-01-01"), pd.Timestamp("2023-01-01"), "pub")
    assert ev.tolist() == [1, 0] and tm[1] == pytest.approx(6.0)
    tm, ev = EX.labels(df, pd.Timestamp("2023-01-01"), pd.Timestamp("2023-01-01"), "dd")
    assert ev.tolist() == [1, 1]                                 # the old rule counted it


def test_row_recalibration_keeps_curves_monotone():
    rng = np.random.default_rng(5)
    Fm = S.cumulative(rng.uniform(0, 0.2, size=(200, 4)))
    G = EX.recal_rows(Fm, rng.uniform(0.3, 3, 200))
    assert (np.diff(G, axis=1) >= -1e-12).all()


def test_intensity_series_uses_only_mature_listed_months():
    ev = pd.DataFrame({"code": ["a", "b", "c"], "dd": pd.to_datetime(["2023-01-10", "2023-02-10", "2023-03-10"]),
                       "seen": pd.to_datetime(["2023-01-15", "2023-06-01", "2023-03-12"])})
    ev["m"] = ev.dd.dt.to_period("M")
    expo = pd.Series(100.0, index=pd.period_range("2021-01", "2024-12", freq="M"))
    s = IN.series_at(ev, expo, pd.Timestamp("2023-05-01"))
    assert pd.Period("2023-03", "M") not in s.index              # month end + 60 days is after the cutoff
    assert s.loc[pd.Period("2023-02", "M"), "n"] == 0            # decided in Feb but listed in June: unknown at May 1
    assert s.loc[pd.Period("2023-01", "M"), "n"] == 1


# ------------------------------------------------------------------ prospective workflow
import prospective as PR  # noqa: E402


def test_prediction_date_is_the_first_of_the_month_all_sources_reach():
    fr = {"bids": "2026-10-19", "contacts": "2026-10-19", "officers": "2026-09-30"}
    assert PR.prediction_date(fr) == pd.Timestamp("2026-09-01")      # the lagging source decides


def test_freshness_state_rules():
    fr = {"register_snapshot": "2026-09-28", "dasu": "2026-05-18"}
    st = PR.freshness_state(fr, pd.Timestamp("2026-10-01"), pd.Timestamp("2026-11-24"))
    assert st["state"] == "stale" and st["prediction_date_age_days"] == 54 and st["dasu_lag_days"] == 136
    st2 = PR.freshness_state({"register_snapshot": "2026-10-10", "dasu": "2026-09-20"}, pd.Timestamp("2026-10-01"), pd.Timestamp("2026-10-20"))
    assert st2["state"] == "current"


def test_scoring_population_drops_outcome_columns():
    import inspect
    src = inspect.getsource(PR.population)
    assert 'drop(columns=["next_dd", "next_dk", "next_seen", "next_seen_src"])' in src   # outcomes are never inputs


# ------------------------------------------------------------------ scheduled job: idempotency, retries, overrides
import json  # noqa: E402
import datetime as _dt  # noqa: E402
import monthly as MJ  # noqa: E402


class _FakeConn:
    def cursor(self):
        return None

    def close(self):
        pass


def _fake_sources(monkeypatch):
    fr = {"bids": "2026-11-03", "contacts": "2026-11-03", "officers": "2026-11-03", "dasu": "2026-05-18",
          "register_snapshot": "2026-09-28"}
    monkeypatch.setattr(PR, "connect", lambda: _FakeConn())
    monkeypatch.setattr(PR, "freshness", lambda cur: fr)


def test_existing_snapshot_is_never_rewritten(tmp_path, monkeypatch):
    _fake_sources(monkeypatch)
    snap = tmp_path / "2026-11-01"
    snap.mkdir()
    (snap / "manifest.json").write_text("{}", encoding="utf-8")
    (snap / "scores.parquet").write_bytes(b"original")

    def must_not_fit(*a, **k):
        raise AssertionError("an existing snapshot must not be refitted")
    monkeypatch.setattr(PR, "fit_frozen", must_not_fit)
    r = PR.score(snaps_dir=tmp_path, write_api=False)
    assert r["status"] == "exists"
    assert (snap / "scores.parquet").read_bytes() == b"original"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-11-01"]


def test_partial_snapshot_from_a_crash_is_moved_aside(tmp_path, monkeypatch):
    _fake_sources(monkeypatch)
    snap = tmp_path / "2026-11-01"
    snap.mkdir()
    (snap / "scores.parquet").write_bytes(b"partial")         # no manifest: the run died before finishing

    class Stop(Exception):
        pass

    def stop(*a, **k):
        raise Stop
    monkeypatch.setattr(PR, "fit_frozen", stop)
    with pytest.raises(Stop):
        PR.score(snaps_dir=tmp_path, write_api=False)
    names = [p.name for p in tmp_path.iterdir()]
    assert "2026-11-01" not in names                           # the next run starts clean
    kept = [n for n in names if n.startswith("2026-11-01_incomplete_")]
    assert len(kept) == 1 and (tmp_path / kept[0] / "scores.parquet").read_bytes() == b"partial"


def test_month_is_complete_only_with_a_snapshot_for_its_first_day():
    assert MJ.outcome(_dt.date(2026, 12, 1), _dt.date(2026, 12, 5)) == "complete"
    assert MJ.outcome(_dt.date(2026, 11, 1), _dt.date(2026, 12, 5)) == "behind"   # stale data: retry, no marker


def test_failure_cap_counts_only_scheduled_failures(tmp_path):
    log = tmp_path / "runs.jsonl"
    rows = [{"started": "2026-12-05T07:00:01", "status": "error: OperationalError"},
            {"started": "2026-12-05T08:00:01", "status": "error: x", "manual_overrides": ["test_dir"]},
            {"started": "2026-12-05T09:00:01", "status": "error: x", "dry_run": True},
            {"started": "2026-12-05T10:00:01", "status": "deferred: a Prozorro refresh holds its lock"},
            {"started": "2026-11-12T10:00:01", "status": "error: last month"}]
    log.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n", encoding="utf-8")
    assert MJ.failures_this_month("2026-12", log) == 1


def test_classification_rule():
    assert MJ.classify("2026-12-01", "2026-12-05T07:00:00", "2026-11-24")["class"] == "prospective"
    assert MJ.classify("2026-11-01", "2026-11-24T19:37:16", "2026-11-24")["class"] == "reconstructed as-of"  # before freeze
    assert MJ.classify("2026-12-01", "2027-01-15T07:00:00", "2026-11-24")["class"] == "reconstructed as-of"  # generated late


def test_scheduled_task_runs_without_manual_overrides():
    ps1 = (HERE / "ops" / "register_monthly_task.ps1").read_text(encoding="utf-8")
    args = re.search(r'^\$args_\s*=\s*"(.+)"\s*$', ps1, re.M).group(1)
    for flag in ("--allow-concurrent-refresh", "--test-dir", "--dry-run"):
        assert flag not in args
    for setting in ("<MultipleInstancesPolicy>IgnoreNew<", "<StartWhenAvailable>true<", "<Interval>PT1H</Interval><Duration>PT12H<",
                    "<ExecutionTimeLimit>PT3H<", "<DisallowStartIfOnBatteries>false<"):
        assert setting in ps1, setting
    assert "password" not in ps1.lower() and "SNOWFLAKE_PASSWORD" not in ps1
