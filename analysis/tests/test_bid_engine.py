# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Unit and leakage-prevention tests for the bid engine (analysis/lib/bidintel, analysis/studies/14_bid_intelligence).

Synthetic data only: these test the code paths, never stand in for warehouse results (CLAUDE.md).

    py -3.12 -m pytest analysis/tests/test_bid_engine.py -q
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "studies" / "14_bid_intelligence"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(STUDY))
from lib.bidintel import engine as E  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import model as M  # noqa: E402
import bid_eval as V  # noqa: E402
import build_bid_dataset_v2 as B  # noqa: E402

OUTCOME_COLS = ("won", "rejected", "lot_awarded", "bid_status", "outcome_pending", "eval_n_bids", "eval_awarded",
                "eval_cheapest_final", "eval_cheapest_initial", "final_amount", "initial_amount")


def synth(n_lots: int = 600, seed: int = 0) -> pd.DataFrame:
    """Synthetic bids shaped like the PIT table: the cheapest bid usually wins."""
    rng = np.random.default_rng(seed)
    rows = []
    for lot in range(n_lots):
        k = int(rng.integers(1, 6))
        budget = float(10 ** rng.uniform(4, 7))
        ratios = np.clip(rng.normal(0.9, 0.07, k), 0.3, 1.0)
        u = rng.random()                                  # cheapest wins; sometimes it is disqualified; sometimes no award
        winner = int(np.argmin(ratios)) if u < 0.8 else (int(rng.integers(0, k)) if u < 0.9 else -1)
        cpv2, method = str(rng.choice(["09", "33", "45", "15"])), str(rng.choice(F.METHODS))
        mb = float(rng.uniform(1, 5))
        for j in range(k):
            fb = int(rng.integers(0, 10))
            f_bids = fb + int(rng.integers(0, 50))
            rows.append({"tid": f"{lot:032x}", "lot_id": "__single", "bid_id": f"b{lot}_{j}", "edrpou": f"{rng.integers(0, 300):08d}",
                         "buyer_id": f"{rng.integers(0, 50):08d}", "method": method, "cpv2": cpv2, "region": "R",
                         "buyer_kind": "general", "y": 2022 + lot * 4 // n_lots, "m": int(rng.integers(1, 13)), "budget": budget,
                         "ratio_final": float(ratios[j]), "ratio_initial": float(min(ratios[j] * 1.02, 1.0)),
                         "won": int(j == winner), "rejected": int(rng.random() < 0.05), "lot_awarded": int(winner >= 0),
                         "bid_status": "active", "outcome_pending": 0, "eval_n_bids": k, "eval_awarded": int(winner >= 0),
                         "eval_cheapest_final": int(j == np.argmin(ratios)), "eval_cheapest_initial": 0,
                         "final_amount": float(ratios[j] * budget), "initial_amount": np.nan,
                         "f_bids": f_bids, "f_wins": int(rng.integers(0, f_bids + 1)) // 3, "f_rejected": 0,
                         "fc_bids": f_bids // 2, "fc_wins": 0, "fr_bids": f_bids // 3, "fb_bids": fb,
                         "fb_wins": fb // 4, "fb_rejected": 0, "fb_days_since": float(rng.integers(1, 400)) if fb else np.nan,
                         "b_lots": int(rng.integers(0, 200)), "b_mean_bidders": mb, "b_award_rate": 0.9, "b_rejection_rate": 0.1,
                         "mk_win_ratio": 0.92, "mk_bidders": 2.5})
    df = pd.DataFrame(rows)
    df["lot"] = df["tid"] + "|" + df["lot_id"]
    return df


def pq_ctx(df):
    """A price-quotation context: final prices are pre-bid only there (auctions return conditional_auction)."""
    return df[df["method"] == "priceQuotation"].iloc[0].to_dict()


@pytest.fixture(scope="module")
def data():
    df = synth()
    return df, F.fit_params(df, "final")


def logistic_from(df, params, families=F.FAMILIES):
    from sklearn.linear_model import LogisticRegression
    X = F.build(df, params, families)
    mu, sd = X.mean().to_numpy(), X.std(ddof=0).replace(0, 1).to_numpy()
    lr = LogisticRegression(C=1.0, max_iter=2000).fit((X.to_numpy() - mu) / sd, df["won"])
    b = M.logistic_bundle(X.columns, mu, sd, lr.coef_[0], lr.intercept_[0])
    b.update(params=params, families=list(families))
    return b, lr, X, mu, sd


def with_support(bundle, df):
    bundle = dict(bundle)
    sup = {}
    for key, g in df.assign(key=[E.support_key(r) for r in df[["cpv2", "method", "budget"]].to_dict("records")]).groupby("key"):
        sup[key] = {"n": 10_000, "q": np.percentile(g["ratio_final"], E.QUANTILES).tolist()}
    bundle["support"] = sup
    bundle["gates"] = {"ranking": True, "calibration": True, "recommendation": True}
    return bundle


# ------------------------------------------------------------------ dataset build: sample schema
def test_sample_schema_survives_narrow_and_null_batches():
    pa = pytest.importorskip("pyarrow")
    from decimal import Decimal
    declared = {"won": "NUMBER(1,0)", "f_bids": "NUMBER(18,0)", "b_award_rate": "NUMBER(38,6)", "ratio_initial": "FLOAT",
                "edrpou": "VARCHAR(16777216)", "deadline": "TIMESTAMP_NTZ(9)"}
    schema = pa.schema([pa.field(c, B._arrow_type(t, c)) for c, t in declared.items()])
    batches = [pa.record_batch([pa.array([0, 1], pa.int8()), pa.array([5, 7], pa.int8()),
                                pa.array([Decimal("0.5"), None], pa.decimal128(38, 6)), pa.nulls(2),
                                pa.array(["00012345", "00000001"]), pa.array([1, 2], pa.timestamp("ns"))], names=list(declared)),
               pa.record_batch([pa.array([1], pa.int16()), pa.array([40_000], pa.int32()),
                                pa.array([Decimal("0.25")], pa.decimal128(38, 6)), pa.array([0.91]),
                                pa.array(["40000000"]), pa.array([3], pa.timestamp("ns"))], names=list(declared))]
    out = pa.concat_tables([pa.Table.from_arrays([b[c].cast(schema.field(c).type, safe=False) for c in declared], schema=schema)
                            for b in batches])
    assert out.column("f_bids").to_pylist() == [5, 7, 40_000]
    assert out.column("ratio_initial").to_pylist() == [None, None, 0.91]
    assert out.column("edrpou").to_pylist()[0] == "00012345"
    assert out.column("b_award_rate").type == pa.float64()


# ------------------------------------------------------------------ leakage: the SQL itself
def test_every_history_join_is_strictly_before_the_deadline():
    _, sql = B.pit_sql("actual")
    joins = re.findall(r"ASOF JOIN (\w+) MATCH_CONDITION \(([^)]*)\)", sql)
    assert {j for j, _ in joins} == {"fdc", "fbc", "fcc", "frc", "bc"}
    for j, cond in joins:
        assert cond.strip() == f"t.deadline > {j}.av", (j, cond)


def test_history_availability_never_precedes_own_deadline():
    for variant in B.AVAIL:
        _, sql = B.pit_sql(variant)
        av = f"GREATEST({B.AVAIL[variant]}, DATEADD(second, 1, deadline))"
        assert f"{av} AS av" in sql                      # history and market rows both use it
        assert sql.count(f"{av} AS av") == 2


def test_market_statistics_come_from_the_previous_availability_year():
    _, sql = B.pit_sql("actual")
    assert "YEAR(av) + 1 AS y_apply" in sql
    assert "mk.y_apply = YEAR(t.deadline)" in sql
    assert "deadline >= '2020-01-01'" in sql            # 2022 targets get 2021 market rows


def test_evaluation_columns_are_not_features(data):
    df, params = data
    X = F.build(df, params)
    rng = np.random.default_rng(1)
    scrambled = df.copy()
    for c in OUTCOME_COLS:
        scrambled[c] = rng.permutation(scrambled[c].to_numpy())
    pd.testing.assert_frame_equal(X, F.build(scrambled, params))
    assert not any(c.startswith("eval_") for c in X.columns)


def test_categories_are_learned_from_training_rows_only(data):
    df, params = data
    test = df.head(50).copy()
    test["cpv2"] = "99"                                  # unseen division
    X = F.build(test, params)
    assert not any(c == "cpv2=99" for c in X.columns)
    assert (X[[c for c in X.columns if c.startswith("cpv2=")]].sum(axis=1) == 0).all()


def test_ablation_removes_whole_families(data):
    df, params = data
    X = F.build(df, params, tuple(f for f in F.FAMILIES if f != "familiarity"))
    assert not any(c.startswith("fb_") or c.startswith("log_fb") for c in X.columns)
    assert "f_win_rate" in X.columns
    assert list(F.build(df, params, ("price",)).columns)[0] == "lr"


def test_shrinkage_pulls_thin_histories_to_the_prior(data):
    df, params = data
    one = df.head(1).copy()
    one[["fb_bids", "fb_wins"]] = [1, 1]                  # one bid with this buyer, won
    X = F.build(one, params)
    firm = X["f_win_rate"].iloc[0]
    assert firm < X["fb_win_rate"].iloc[0] < 1.0
    assert X["fb_win_rate"].iloc[0] == pytest.approx((1 + F.PSEUDO["buyer_pair"] * firm) / (1 + F.PSEUDO["buyer_pair"]))


# ------------------------------------------------------------------ bundles score exactly like the fitted models
def test_logistic_bundle_matches_sklearn(data):
    df, params = data
    b, lr, X, mu, sd = logistic_from(df, params)
    np.testing.assert_allclose(M.predict(b, df), lr.predict_proba((X.to_numpy() - mu) / sd)[:, 1], atol=1e-9)
    json.dumps(b)                                        # plain JSON, no pickles


def test_lgbm_bundle_matches_booster(data):
    lgb = pytest.importorskip("lightgbm")
    df, params = data
    X = F.build(df, params)
    mono = [-1 if c in ("lr", "lr_rel") or c.startswith("lr_h") else 0 for c in X.columns]
    booster = lgb.train({"objective": "binary", "num_leaves": 15, "learning_rate": 0.1, "verbose": -1, "num_threads": 1,
                         "monotone_constraints": mono, "seed": 1}, lgb.Dataset(X, df["won"]), num_boost_round=30)
    b = M.lgbm_bundle(booster, X.columns)
    b.update(params=params, families=list(F.FAMILIES))
    np.testing.assert_allclose(M.predict(b, df), booster.predict(X), atol=1e-9)
    json.loads(json.dumps(b))
    X32 = X.astype(np.float32)                           # trained on float32 inputs, scored from float64 rows
    b32 = dict(M.lgbm_bundle(lgb.train({"objective": "binary", "num_leaves": 15, "verbose": -1, "num_threads": 1, "seed": 1},
                                       lgb.Dataset(X32, df["won"]), num_boost_round=20), X.columns, "float32"),
               params=params, families=list(F.FAMILIES))
    booster32 = lgb.Booster(model_str=lgb.train({"objective": "binary", "num_leaves": 15, "verbose": -1, "num_threads": 1, "seed": 1},
                                                lgb.Dataset(X32, df["won"]), num_boost_round=20).model_to_string())
    np.testing.assert_allclose(M.predict(b32, df), booster32.predict(X32), atol=1e-9)


def test_structural_model_falls_with_price(data):
    df, params = data
    low = df["eval_cheapest_final"] == 1
    q1, *_ = logistic_from(df[low], params, ("firm", "buyer"))
    q0, *_ = logistic_from(df[~low], params, ("firm", "buyer"))
    rivals = {"__all__": np.sort(df["ratio_final"]).tolist()}
    b = {"kind": "structural", "params": params, "families": list(F.FAMILIES), "rivals": rivals,
         "win_if_lowest": q1, "win_if_not_lowest": q0}
    ctx = pq_ctx(df)
    p = E.curve(b, ctx, E.GRID)
    assert np.all(np.diff(p) <= 1e-12)
    lone = E.curve(b, E.scenario(dict(ctx, b_lots=100, b_mean_bidders=1.0), 1.0), E.GRID)
    assert lone[0] == pytest.approx(lone[-1], rel=0.06)   # almost no rivals: price barely matters


def test_calibration_maps():
    p = np.array([0.1, 0.5, 0.9])
    assert np.allclose(M.calibrate({"kind": "none"}, p), p)
    assert np.allclose(M.calibrate({"kind": "platt", "a": 0.0, "b": 1.0}, p), p)
    assert np.allclose(M.calibrate({"kind": "isotonic", "x": [0, 1], "y": [0, 0.5]}, p), p / 2)


# ------------------------------------------------------------------ engine: optimizer, support, gates
def test_optimizer_matches_brute_force():
    r = E.GRID
    p = 1 / (1 + np.exp(25 * (r - 0.85)))
    o = E.optimize(r, p, 1_000_000, cost=700_000, prep_cost=5_000)
    ep = p * (r * 1_000_000 - 700_000) - 5_000
    ok = r * 1_000_000 > 700_000
    assert o["best"] == int(np.argmax(np.where(ok, ep, -np.inf)))
    assert o["best_expected_profit"] == pytest.approx(ep[o["best"]])
    assert o["near_ratio"][0] <= o["best_ratio"] <= o["near_ratio"][1]


def test_no_bid_when_cost_exceeds_budget(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    res = E.recommend(b, ctx, cost=ctx["budget"] * 1.05, alternatives=[b])
    assert res["state"] == "no_bid" and "optimum" not in res and res["reason"]


def test_no_bid_when_prep_cost_swamps_the_margin(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    res = E.recommend(b, ctx, cost=ctx["budget"] * 0.5, prep_cost=ctx["budget"] * 10, alternatives=[b])
    assert res["state"] == "no_bid"


def test_abstains_outside_historical_support(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = dict(pq_ctx(df), cpv2="99")           # no comparable bids
    assert E.recommend(b, ctx, cost=ctx["budget"] * 0.6)["state"] == "extrapolation"
    thin = dict(b, support={k: dict(v, n=E.MIN_SUPPORT - 1) for k, v in b["support"].items()})
    assert E.recommend(thin, pq_ctx(df), cost=1.0)["state"] == "extrapolation"


def test_failed_gates_withhold_probabilities(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    r1 = E.recommend(dict(b, gates={"ranking": False, "calibration": True}), ctx, cost=ctx["budget"] * 0.6)
    assert r1["state"] == "benchmarks_only" and "p" not in r1 and "optimum" not in r1
    r2 = E.recommend(dict(b, gates={"ranking": True, "calibration": False}), ctx, cost=ctx["budget"] * 0.6)
    assert r2["state"] == "relative_only" and "p" not in r2 and "optimum" not in r2
    assert r2["percentile"] is not None


def test_recommendation_requires_agreement_across_models(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    cost = ctx["budget"] * 0.6
    base = E.recommend(b, ctx, cost=cost)
    assert base["state"] == "range"                       # no alternatives: never a point recommendation
    same = E.recommend(b, ctx, cost=cost, alternatives=[b])
    assert same["state"] == "recommend" and same["stability"]["spread_pp"] == 0
    shifted = dict(b, calibration={"kind": "platt", "a": 3.0, "b": 0.2})   # a very different calibration variant
    moved = E.recommend(b, ctx, cost=cost, alternatives=[shifted])
    assert moved["state"] in ("range", "unstable") and moved["stability"]["spread_pp"] > E.STABLE_PP


def test_sensitivity_is_reported_not_gating(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    res = E.recommend(b, ctx, cost=ctx["budget"] * 0.6, alternatives=[b])
    assert set(res["sensitivity"]["cost"]) == {"-10%", "-5%", "+5%", "+10%"}
    assert set(res["sensitivity"]["competition"]) == {"x0.5", "x2"}
    assert res["state"] == "recommend"


# ------------------------------------------------------------------ the validation script, end to end (synthetic)
def synth_sample(n_lots: int = 3000, seed: int = 11) -> pd.DataFrame:
    """Synthetic PIT-shaped sample with deadlines 2022-01..2026-10 and initial prices from 2025."""
    rng = np.random.default_rng(seed)
    days = rng.integers(0, (pd.Timestamp("2026-10-31") - pd.Timestamp("2022-01-01")).days, n_lots)
    rows = []
    for lot in range(n_lots):
        dl = pd.Timestamp("2022-01-01") + pd.Timedelta(days=int(days[lot]), hours=10)
        k = int(rng.integers(1, 6))
        budget = float(10 ** rng.uniform(4, 7))
        ratios = np.clip(rng.normal(0.9, 0.07, k), 0.3, 1.0)
        u = rng.random()
        winner = int(np.argmin(ratios)) if u < 0.8 else (int(rng.integers(0, k)) if u < 0.9 else -1)
        cpv2, method = str(rng.choice(["09", "33", "45", "15"])), str(rng.choice(F.METHODS))
        init = np.minimum(ratios * rng.uniform(1.0, 1.05, k), 1.0) if dl >= pd.Timestamp("2025-01-01") else np.full(k, np.nan)
        for j in range(k):
            fb = int(rng.integers(0, 8))
            fbid = fb + int(rng.integers(0, 40))
            rows.append({"tid": f"{lot:032x}", "lot_id": "__single", "bid_id": f"{lot:016x}{j:016x}", "edrpou": f"{rng.integers(0, 300):08d}",
                         "buyer_id": f"{rng.integers(0, 60):08d}", "method": method, "cpv2": cpv2, "region": str(rng.choice(["Kyiv", "Lviv"])),
                         "buyer_kind": "general", "deadline": dl, "y": dl.year, "m": dl.month, "budget": budget,
                         "ratio_final": float(ratios[j]), "ratio_initial": float(init[j]), "won": int(j == winner),
                         "rejected": int(rng.random() < 0.05), "lot_awarded": int(winner >= 0), "outcome_pending": 0,
                         "f_bids": fbid, "f_wins": fbid // 3, "f_rejected": 0, "fb_bids": fb, "fb_wins": fb // 3, "fb_rejected": 0,
                         "fb_days_since": float(rng.integers(1, 300)) if fb else np.nan, "fc_bids": fbid // 2, "fc_wins": fbid // 6,
                         "fr_bids": fbid // 2, "b_lots": int(rng.integers(0, 300)), "b_mean_bidders": float(rng.uniform(1, 5)),
                         "b_award_rate": 0.9, "b_rejection_rate": 0.1, "mk_win_ratio": 0.9, "mk_bidders": 2.8, "eval_n_bids": k,
                         "eval_cheapest_final": int(j == int(np.argmin(ratios))),
                         "eval_cheapest_initial": int(np.isfinite(init[j]) and j == int(np.nanargmin(init))) if np.isfinite(init).any() else 0})
    return pd.DataFrame(rows)


def test_fit_validate_end_to_end_on_synthetic_sample(tmp_path, monkeypatch):
    import fit_validate as FV
    raw = synth_sample()
    d = tmp_path / "v2" / "actual"
    d.mkdir(parents=True)
    raw.to_parquet(d / "sample.parquet", index=False)
    (d / "manifest.json").write_text(json.dumps({"version": "SYNTHETIC", "sample_sha256": "synthetic"}), encoding="utf-8")

    def fake_support(stage, start, end):
        g = raw[(raw["deadline"] >= start) & (raw["deadline"] < end)]
        col = F.price_column(stage)
        g = g[g[col].notna()]
        keys = [E.support_key(r) for r in g[["cpv2", "method", "budget"]].to_dict("records")]
        return {k: {"n": 10_000, "q": np.percentile(x[col], E.QUANTILES).tolist()} for k, x in g.assign(key=keys).groupby("key")}, "synthetic"

    monkeypatch.setattr(FV, "DATA", tmp_path / "v2")
    monkeypatch.setattr(FV, "EXP_ROOT", tmp_path / "experiments")
    monkeypatch.setattr(FV, "MODEL_ROOT", tmp_path / "models")
    monkeypatch.setattr(FV, "support_table", fake_support)
    monkeypatch.setattr(FV, "TRAIN_CAP", 4000)
    monkeypatch.setattr(FV, "BOOT", 5)
    monkeypatch.setattr(FV, "LGB", dict(FV.LGB, learning_rate=0.3, min_data_in_leaf=20, num_threads=2))
    df, manifest = FV.load("actual")
    assert df["edrpou"].iloc[0].startswith("0")
    out = {}
    for stage in ("final", "initial"):
        r = out[stage] = FV.run_stage(stage, df, manifest, "smoke")
        assert r["selection"]["model"] in FV.MODELS
        exp = tmp_path / "experiments" / f"smoke_{stage}"
        assert (exp / "manifest.json").exists() and (exp / "selection.json").exists()
        listed = json.loads((exp / "manifest.json").read_text(encoding="utf-8"))["files"]
        assert list(listed).index("selection.json") < list(listed).index("predictions_holdout.parquet")
        primary, alts = M.load_run(tmp_path / "models" / "smoke", stage)
        assert len(alts) == (5 if primary["name"] in FV.ALTERNATIVES else 6) and primary["stage"] == stage
        ctx = df[df["deadline"] >= "2026-01-01"].iloc[0].to_dict()
        res = E.recommend(primary, ctx, cost=ctx["budget"] * 0.6, alternatives=alts)
        assert res["state"] in ("benchmarks_only", "relative_only", "conditional_auction", "extrapolation", "explore", "no_bid",
                                "range", "unstable", "recommend")
        preds = pd.read_parquet(exp / "predictions_holdout.parquet")
        assert preds["edrpou"].str.len().eq(8).all() and "p_selected" in preds
    pol = out["final"]["holdout"]["policies"]
    assert pol["label"] == "simulated" and "model optimum (simulated)" in pol["results"]["cost = 80% of budget"]
    assert out["initial"]["holdout"]["policies"]["population"] == "all procedures"
    assert out["final"]["holdout"]["policies"]["population"] == "price quotations"
    assert "groups" in out["final"]["holdout"]["selected"] and "top_scored_bidder_won" in out["final"]["holdout"]["selected"]["ci95_lot_bootstrap"]
    assert set(out["final"]["ship_gates"]) == {"ranking", "calibration", "unvalidated_procedures"}
    with pytest.raises(SystemExit):                               # the holdout is computed once per protocol
        FV.run_stage("final", df, manifest, "smoke2")
    assert set(out["final"]["holdout"]["ablations"]) == set(FV.ALTERNATIVES)
    import report_b2 as RB                                        # the tables render from the experiment files
    monkeypatch.setattr(RB, "EXP", tmp_path / "experiments")
    for stage in ("final", "initial"):
        md = "\n".join(RB.stage_section("smoke", stage))
        assert "Mechanical choice" in md and "### Gates" in md and "Selected:" in md
    assert "Fresh window" in "\n".join(RB.stage_section("smoke", "final"))


# ------------------------------------------------------------------ evaluation and preservation
def test_metrics_of_a_calibrated_score():
    rng = np.random.default_rng(3)
    p = rng.uniform(0.02, 0.9, 200_000)
    y = (rng.random(len(p)) < p).astype(int)
    m = V.metrics(y, p, base_rate_train=y.mean())
    assert abs(m["cal_slope"] - 1) < 0.03 and abs(m["cal_intercept"]) < 0.03
    assert abs(m["pred_to_obs"] - 1) < 0.01 and m["ece"] < 0.01


def test_lot_bootstrap_keeps_lots_together(data):
    df, _ = data
    sizes = df.groupby("lot").size()

    def partial_lots(d):                                  # rows per lot in a resample are whole multiples of the lot
        n = d.groupby("lot").size()
        return float((n % sizes.reindex(n.index)).max())

    assert V.bootstrap_ci(df, partial_lots, reps=20) == (0.0, 0.0)


def test_poisson_lot_bootstrap_brackets_the_estimate(data):
    df, _ = data
    rng = np.random.default_rng(5)
    p = np.clip(0.3 + 0.4 * (df["eval_cheapest_final"] - 0.3) + rng.normal(0, 0.05, len(df)), 0.01, 0.99)
    y = df["won"].to_numpy()
    ci = V.lot_bootstrap(df["lot"].factorize()[0], {"auc": lambda w: V.w_auc(y, p, w),
                                                    "po": lambda w: V.w_pred_obs(y, p, w)}, reps=100)
    from sklearn.metrics import roc_auc_score
    assert ci["auc"][0] < roc_auc_score(y, p) < ci["auc"][1]
    assert ci["po"][0] < p.mean() / y.mean() < ci["po"][1]


def test_lot_checks_vectorized(data):
    df, _ = data
    d = df.assign(p=df["eval_cheapest_final"] * 0.8 + 0.1)
    out = V.lot_checks(d, "p")
    multi = d[(d["eval_n_bids"] >= 2) & (d.groupby("lot")["won"].transform("sum") == 1)]
    expected = multi.loc[multi.groupby("lot")["p"].idxmax(), "won"].mean()
    assert out["top_scored_bidder_won"] == pytest.approx(expected)
    assert 0 < out["share_lots_awarded"] <= 1


def test_experiments_are_immutable_and_keep_string_ids(tmp_path, data):
    df, _ = data
    preds = df[["tid", "lot_id", "bid_id", "edrpou", "won"]].head(20).assign(p=0.3)
    d = V.save_experiment(tmp_path, "exp_1", {"model": "M1", "stage": "final"}, preds, {"holdout": {"overall": {}}})
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["files"]) == {"config.json", "predictions.parquet", "metrics.json"}
    back = pd.read_parquet(d / "predictions.parquet")
    assert back["edrpou"].tolist() == preds["edrpou"].tolist()          # leading zeros kept
    with pytest.raises(FileExistsError):
        V.save_experiment(tmp_path, "exp_1", {"model": "M1"}, preds, {})
    assert len((tmp_path / "index.jsonl").read_text(encoding="utf-8").splitlines()) == 1


# ------------------------------------------------------------------ review 2026-11-30 guarantees
def test_auction_final_price_is_conditional(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = df[df["method"] == "aboveThreshold"].iloc[0].to_dict()
    res = E.recommend(b, ctx, cost=ctx["budget"] * 0.6, alternatives=[b])
    assert res["state"] == "conditional_auction" and "optimum" not in res


def test_only_recommend_carries_a_single_price(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    ctx = pq_ctx(df)
    shifted = dict(b, calibration={"kind": "platt", "a": 3.0, "b": 0.2})
    for alts in ([], [shifted]):
        res = E.recommend(b, ctx, cost=ctx["budget"] * 0.6, alternatives=alts)
        if res["state"] != "recommend":
            assert "optimum" not in res and "sensitivity" not in res


def test_vat_payer_keeps_less_of_the_price():
    r = E.GRID
    p = np.full(len(r), 0.5)
    plain = E.optimize(r, p, 1_000_000, cost=700_000)
    vat = E.optimize(r, p, 1_000_000, cost=700_000, rev_factor=E.revenue_factor(True, True))
    assert vat["best_expected_profit"] < plain["best_expected_profit"]
    assert E.revenue_factor(True, False) == E.revenue_factor(False, True) == 1.0


def test_unvalidated_procedure_withholds_probabilities(data):
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    b["gates"] = dict(b["gates"], unvalidated_procedures=["priceQuotation"])
    res = E.recommend(b, pq_ctx(df), cost=1.0)
    assert res["state"] == "relative_only" and "p" not in res


def test_ablated_family_leaves_no_trace(data):
    df, params = data
    X = F.build(df, params, ("price", "familiarity"))          # no firm, no market
    scr = df.assign(f_bids=0, f_wins=0, f_rejected=0, mk_win_ratio=0.5, mk_bidders=9.0)
    pd.testing.assert_frame_equal(X, F.build(scr, params, ("price", "familiarity")))
    assert "lr_rel" not in X.columns


def test_competition_scenario_uses_the_market_prior_when_counts_are_missing():
    c = E.scenario({"b_mean_bidders": None, "mk_bidders": None}, 2.0, {"mk_bidders": 3.0})
    assert c["mk_bidders"] == pytest.approx(5.0)


def test_live_context_sql_survives_parameter_substitution():
    """The connector runs history.SQL with pyformat parameters: every literal % must be doubled."""
    import datetime as dt
    from lib.bidintel import history as H
    p = H.params("00012345", "02142359", "09", "priceQuotation", dt.datetime(2026, 12, 10))
    sql = H.SQL % {k: repr(str(v)) for k, v in p.items()}
    assert "LIKE 'active%'" in sql and "%(" not in sql


def test_probabilities_release_does_not_release_prices(data):
    """B1 v3 7: displaying probabilities (A) and recommending a price (B) have separate gates."""
    df, params = data
    b = with_support(logistic_from(df, params)[0], df)
    b["gates"] = {"ranking": True, "calibration": True}            # A passed, B absent
    res = E.recommend(b, pq_ctx(df), cost=pq_ctx(df)["budget"] * 0.6, alternatives=[b])
    assert res["state"] == "explore" and "p" in res and "optimum" not in res


# ------------------------------------------------------------------ B1 v3: dates and no automatic promotion
def test_v3_comparison_uses_the_locked_dates_and_data():
    import compare_v3 as C3
    assert (C3.DEV_CUT, C3.DEV_END, C3.PROD_CUT, C3.RECAL_START) == ("2026-07-01", "2026-11-01", "2026-11-01", "2026-01-01")
    assert C3.DATA.name == "v2_V20261130C" and C3.FROZEN_RUN == "bid_20261130_105559"
    assert C3.ORDER[0] == "a:frozen" and C3.TIE == 0.002
    for cut in (C3.DEV_CUT, C3.PROD_CUT):
        assert (C3.LATE / f"late_labels_{cut}.parquet").exists()


def test_v3_scripts_never_write_current_json():
    import ast
    for name in ("compare_v3.py", "nov_check.py", "prospective_bid.py"):
        src = (STUDY / name).read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("write_text", "write_bytes", "open", "unlink", "replace"):
                target = ast.unparse(node.func.value)
                assert "FORBIDDEN" not in target and "current" not in target, (name, ast.unparse(node))
        if name == "compare_v3.py":
            assert src.count('/ "current.json"') == 1 and 'FORBIDDEN = FV.MODEL_ROOT / "current.json"' in src
        else:
            assert '"current.json"' not in src.split('"""', 2)[2]


def test_v3_late_label_filter_removes_listed_lots():
    import compare_v3 as C3
    df = pd.DataFrame({"tid": ["a", "b"], "lot_id": ["x", "y"], "deadline": pd.to_datetime(["2026-06-30", "2026-06-30"])})
    ok = pd.Series([True, True])
    m = C3.window(df, ok, "2026-01-01", "2026-07-01", {("a", "x")})
    assert m.tolist() == [False, True]


def test_gates_v3_equivalence_rule():
    rng = np.random.default_rng(9)
    n = 40_000
    p = rng.uniform(0.05, 0.8, n)
    y = (rng.random(n) < p).astype(int)
    d = pd.DataFrame({"won": y, "lot": np.arange(n) // 2, "method": np.where(np.arange(n) % 2, "priceQuotation", "aboveThreshold"),
                      "fb_bids": np.arange(n) % 3, "eval_cheapest": (p > 0.5).astype(int)})
    m1 = np.clip(p + rng.normal(0, 0.3, n), 0.01, 0.99)                # a weaker pre-bid baseline
    with pytest.raises(ValueError):
        V.gates_v3(d, p, y.mean(), reps=10)
    good = V.gates_v3(d, p, y.mean(), reps=40, baseline_p=m1)
    assert good["ranking"]
    assert good["calibration"] and good["ranking"] is not None
    bad = V.gates_v3(d, np.clip(p * 1.3, 0, 0.99), y.mean(), reps=40, baseline_p=m1)
    assert not bad["calibration"]
    near = V.gates_v3(d, p * 0.96, y.mean(), reps=40, baseline_p=m1)                 # 4% low in total: inside the +-10% band
    assert near["calibration"]


def test_prospective_snapshot_reads_the_feed_only_after_the_bids_build():
    import prospective_bid as PB
    sql = PB.feed_bids_sql("PROZORRO.DEV.X", "2026-12-01 10:00:00")
    assert "BRONZE_RAW_TENDERS" not in sql and "FETCHED_AT > '2026-12-01 10:00:00'" in sql and sql.startswith("CREATE TABLE IF NOT EXISTS")
    assert PB.BIDS_C.endswith("V20261130C") and PB.BIDS_C in PB.union_source("X") and PB.WINDOW_END == "2027-02-01" and str(PB.DECISION_DATE) == "2027-04-01"
    assert "UNION ALL" in PB.union_source("PROZORRO.DEV.INC")


# ---- scheduled prospective job (retry safety, feed gate, alerts) ----

def test_prospective_job_waits_for_todays_successful_feed_refresh():
    import datetime as dt
    import prospective_job as J
    today = dt.date(2026, 12, 2)
    ok = {"mode": "feed", "started": "2026-12-02T03:00:03", "status": "ok", "finished": "2026-12-02T03:14:00"}
    assert J.feed_ready(today, ok, False)[0]
    assert not J.feed_ready(today, ok, True)[0]                                   # refresh still running
    assert not J.feed_ready(today, dict(ok, started="2026-12-01T03:00:03"), False)[0]   # yesterday's refresh
    assert not J.feed_ready(today, dict(ok, status="failed"), False)[0]
    assert not J.feed_ready(today, None, False)[0]


def test_prospective_job_last_feed_refresh_ignores_other_modes(tmp_path):
    import prospective_job as J
    p = tmp_path / "refresh_log.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in (
        {"mode": "feed", "started": "2026-12-01T03:00:03", "status": "ok", "finished": "a"},
        {"mode": "backfill_cancelled", "started": "2026-12-01T11:00:00", "status": "ok", "finished": "b"})), encoding="utf-8")
    assert J.last_feed_refresh(p)["finished"] == "a"


def test_prospective_job_consumes_each_refresh_once():
    import prospective_job as J
    log = [{"job": "daily", "result": "deferred"}, {"job": "daily", "result": "ok", "refresh_finished": "2026-12-02T03:14:00"}]
    assert J.consumed(log, "2026-12-02T03:14:00")
    assert not J.consumed(log, "2026-12-03T03:12:00")
    assert not J.consumed([{"job": "daily", "result": "failed", "refresh_finished": "2026-12-03T03:12:00"}], "2026-12-03T03:12:00")


def test_prospective_job_zero_eligible_alert_after_grace():
    import prospective_job as J
    def e(stamp, through, pq, au):
        return {"snapshot": stamp, "frozen_kyiv": "2026-12-01 18:44:22", "through_kyiv": through,
                "groups": {"price quotations": {"eligible_scored_and_undecided": pq}, "auctions": {"eligible_scored_and_undecided": au}}}
    led = [{"snapshot": "old"},                                   # first snapshot, before the groups were recorded
           e("s0", "2026-12-01 20:00:00", 0, 0),                  # inside the grace period: not judged
           e("s1", "2026-12-02 20:00:00", 500, 0), e("s2", "2026-12-03 11:00:00", 450, 0)]
    alerts = J.zero_alerts(led)
    assert [a["group"] for a in alerts] == ["auctions"] and alerts[0]["snapshots"] == ["s1", "s2"]
    assert J.zero_alerts(led[:3]) == []                           # one judged snapshot is not yet repeated
    assert J.zero_alerts(led[:-1] + [e("s2", "2026-12-03 11:00:00", 450, 3)]) == []


def test_prospective_job_lock_excludes_a_second_run(tmp_path):
    import prospective_job as J
    with J.Lock(tmp_path / "job.lock"):
        with pytest.raises(RuntimeError):
            with J.Lock(tmp_path / "job.lock"):
                pass
    assert not (tmp_path / "job.lock").exists()


def test_prospective_job_weekly_runs_once_per_week(tmp_path, monkeypatch):
    import datetime as dt
    import prospective_job as J
    monkeypatch.setattr(J, "FEED_STATE", tmp_path)
    called = []
    monkeypatch.setattr(J.P, "outcomes", lambda run: called.append("o"))
    monkeypatch.setattr(J.P, "report", lambda run: called.append("r"))
    (tmp_path / "snap_20261202040000.parquet").write_bytes(b"")
    job = tmp_path / "job_log.jsonl"
    assert J.weekly(tmp_path, job) == 0 and called == ["o", "r"]
    assert J.weekly(tmp_path, job) == J.ALREADY and called == ["o", "r"]   # a repeated start the same week does nothing
    old = {"job": "weekly", "at": (dt.datetime.now() - dt.timedelta(days=8)).isoformat(timespec="seconds"), "result": "ok"}
    job.write_text(json.dumps(old) + "\n", encoding="utf-8")
    assert J.weekly(tmp_path, job) == 0 and called == ["o", "r", "o", "r"]


def test_prospective_snapshot_never_overwrites_a_saved_prediction():
    import ast
    src = (STUDY / "prospective_bid.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("snapshot", "outcomes"):
        body = ast.unparse(fn[name])
        assert '%Y%m%d%H%M%S' in body                                  # second-resolution stamp
        assert "if target.exists():" in body and "raise SystemExit" in body
        assert "os.replace(tmp, target)" in body and ".parquet.part" in body   # written whole, then renamed
        assert "to_parquet(out /" not in body and "to_parquet(target" not in body
    snap = ast.unparse(fn["snapshot"])
    assert "isin(seen)" in snap and 'glob(\'snap_*.parquet\')' in snap    # bids already saved are skipped
    for col in ("predicted_at_utc", "inputs_first_available_utc", "deadline_utc", "frozen_bundle", "bundle_sha256"):
        assert f"df['{col}']" in snap


def test_prospective_job_only_reads_current_json():
    import ast
    src = (STUDY / "prospective_job.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    uses = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "CURRENT"]
    assert len(uses) == 3                                          # the definition and two sha() reads
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and any(isinstance(a, ast.Name) and a.id == "CURRENT" for a in node.args):
            assert ast.unparse(node.func) == "sha"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            assert node.func.value.id != "CURRENT"


# ---- B1 v3.2: timing groups (scored before the deadline / after it but before the decision / after or uncertain) ----

def _timing_rows():
    import prospective_bid as PB
    T = lambda s: pd.Timestamp(s, tz="UTC")   # noqa: E731
    dl = T("2026-12-03 10:00")
    rows = [  # name, predicted, price available, history cutoff, decision, resolved, lost
        ("pre_ok", T("2026-12-03 08:00"), T("2026-12-03 07:00"), T("2026-12-03 07:00"), T("2026-12-04"), 1, 0),
        ("pre_price_late", T("2026-12-03 08:00"), T("2026-12-03 10:30"), T("2026-12-03 07:00"), T("2026-12-04"), 1, 0),
        ("pre_history_after", T("2026-12-03 08:00"), T("2026-12-03 07:00"), dl, T("2026-12-04"), 1, 0),
        ("post_before_dec", T("2026-12-03 20:00"), T("2026-12-03 18:00"), dl, T("2026-12-04"), 1, 0),
        ("post_undecided", T("2026-12-03 20:00"), T("2026-12-03 18:00"), dl, pd.NaT, 0, 0),
        ("post_after_dec", T("2026-12-04 20:00"), T("2026-12-03 18:00"), dl, T("2026-12-04"), 1, 0),
        ("resolved_no_date", T("2026-12-03 20:00"), T("2026-12-03 18:00"), dl, pd.NaT, 1, 0),
        ("lost_date", T("2026-12-03 20:00"), T("2026-12-03 18:00"), dl, T("2026-12-05"), 1, 1),
        ("no_price_time", T("2026-12-03 20:00"), pd.NaT, dl, T("2026-12-04"), 1, 0),
    ]
    d = pd.DataFrame(rows, columns=["name", "predicted_at_utc", "price_first_available_utc", "history_cutoff_utc",
                                    "decision_utc", "resolved", "decision_date_lost"])
    d["deadline_utc"] = dl
    return PB, d


def test_v32_timing_groups():
    PB, d = _timing_rows()
    got = dict(zip(d["name"], PB.timing_final(d)))
    assert got == {"pre_ok": "pre_deadline", "pre_price_late": "after_decision_or_uncertain",
                   "pre_history_after": "after_decision_or_uncertain", "post_before_dec": "post_deadline_pre_decision",
                   "post_undecided": "post_deadline_pre_decision", "post_after_dec": "after_decision_or_uncertain",
                   "resolved_no_date": "after_decision_or_uncertain", "lost_date": "after_decision_or_uncertain",
                   "no_price_time": "after_decision_or_uncertain"}
    # files saved before the timing columns existed can never be counted
    assert set(PB.timing_final(d[["predicted_at_utc", "deadline_utc", "resolved"]])) == {"after_decision_or_uncertain"}


def test_v32_timing_at_scoring_uses_undecided_flag():
    PB, d = _timing_rows()
    d["prospective"] = 1
    d.loc[d["name"] == "post_before_dec", "prospective"] = 0
    got = dict(zip(d["name"], PB.timing_at_scoring(d)))
    assert got["pre_ok"] == "pre_deadline" and got["post_undecided"] == "post_deadline_pre_decision"
    assert got["post_before_dec"] == "after_decision_or_uncertain" and got["pre_price_late"] == "after_decision_or_uncertain"


def test_v32_prediction_time_is_the_actual_scoring_time():
    import ast
    src = (STUDY / "prospective_bid.py").read_text(encoding="utf-8")
    snap = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "snapshot")
    sets = [n for n in ast.walk(snap) if isinstance(n, ast.Assign) and "predicted_at_utc" in ast.unparse(n.targets[0])]
    assert len(sets) == 1 and ast.unparse(sets[0].value) == "pd.Timestamp.now(tz='UTC')"
    assert "history_cutoff_utc" in ast.unparse(snap) and "price_first_available_utc" in ast.unparse(snap)


def test_v32_report_counts_only_the_first_two_groups(tmp_path, monkeypatch):
    PB, d = _timing_rows()
    monkeypatch.setattr(PB, "ROOT", tmp_path)
    out = tmp_path / "r"
    out.mkdir()
    n = len(d)
    snap = d.drop(columns=["decision_utc", "resolved", "decision_date_lost"]).assign(
        tid=[f"t{i}" for i in range(n)], lot_id="__single", bid_id=[f"b{i}" for i in range(n)], method="priceQuotation",
        p_final=0.4, p_base_final=0.4, p_initial=np.nan, p_base_initial=np.nan, eval_cheapest_final=0, eval_cheapest_initial=0,
        prospective=1, fb_bids=0)
    snap.to_parquet(out / "snap_20261203200000.parquet", index=False)
    oc = d[["decision_utc", "resolved", "decision_date_lost"]].assign(
        tid=snap["tid"], lot_id="__single", bid_id=snap["bid_id"], won=[1, 0, 0, 1, 0, 0, 1, 0, 0], decision_source="award")
    oc.to_parquet(out / "outcomes_20261207050000.parquet", index=False)
    PB.report("r")
    rep = json.loads(next(out.glob("report_*.json")).read_text(encoding="utf-8"))
    t = rep["timing_groups"]["price quotations"]
    assert t["pre_deadline"]["bids"] == 1 and t["post_deadline_pre_decision"]["bids"] == 2
    assert t["after_decision_or_uncertain"]["bids"] == 6
    assert rep["counted_toward_release"] == ["pre_deadline", "post_deadline_pre_decision"]
    assert rep["final"]["bids"] == 3 and rep["final"]["resolved_bids"] == 2 and not rep["final"]["enough_evidence"]


def test_v32_alert_and_first_batch_show_pre_deadline_counts():
    import prospective_job as J
    led = [{"snapshot": s, "frozen_kyiv": "2026-12-01 18:44:22", "through_kyiv": th,
            "groups": {"price quotations": {"eligible_scored_and_undecided": 0, "pre_deadline_verified": 0},
                       "auctions": {"eligible_scored_and_undecided": 5, "pre_deadline_verified": 0}}}
           for s, th in (("s1", "2026-12-02 20:00:00"), ("s2", "2026-12-03 11:00:00"))]
    a = J.zero_alerts(led)
    assert len(a) == 1 and a[0]["group"] == "price quotations" and a[0]["pre_deadline_verified"] == [0, 0]
    src = (STUDY / "prospective_job.py").read_text(encoding="utf-8")
    assert '"scored_before_deadline_verified"' in src and "scored before the deadline" in src
