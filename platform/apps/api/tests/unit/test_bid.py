"""Bid pricing service: offline tests on SYNTHETIC model files (a fixture, never a research result)."""
import json

import numpy as np
import pandas as pd
import pytest

from app.main import app
from app.services import bid as svc

PARAMS = {"stage": "final", "knots": [-0.2, -0.1], "base_win": 0.3, "base_reject": 0.05, "base_award": 0.9,
          "base_buyer_reject": 0.1, "mk_win_ratio": 0.9, "mk_bidders": 2.5,
          "cats": {"method": list(svc.H.METHODS), "cpv2": ["45"], "region": ["R"], "buyer_kind": ["general"]}}
ROW = {"f_bids": 12, "f_wins": 3, "f_rejected": 0, "fb_bids": 0, "fb_wins": 0, "fb_rejected": 0, "fb_days_since": None,
       "fc_bids": 5, "fc_wins": 1, "fr_bids": 4, "b_lots": 80, "b_mean_bidders": 3.1, "b_award_rate": 0.9,
       "b_rejection_rate": 0.1, "mk_win_ratio": 0.88, "mk_bidders": 2.9, "mk_lots": 400, "buyer_region": "R",
       "buyer_kind": "general", "region_used": "R", "history_through": "2026-11-29"}


def _bundle(name, coef, gates):
    b = {"kind": "logistic", "features": ["lr"], "mean": [0.0], "scale": [1.0], "coef": [coef], "intercept": -1.0,
         "params": PARAMS, "families": ["price"], "name": name, "calibration": {"kind": "none"}}
    return dict(b, support={"45|priceQuotation|6": {"n": 5000, "q": [0.55, 0.6, 0.75, 0.85, 0.92, 0.97, 0.99]}},
                price_bins={"edges": [-1, 0, 1], "win_rate": [0.4, 0.2], "n": [10, 10]}, gates=gates,
                holdout_summary={"roc_auc": 0.8}, trained_window=["2022-01-01", "2026-01-01"], stage="final")


@pytest.fixture()
def models(tmp_path, monkeypatch):
    def write(gates, alt_coef=-8.0):
        run = tmp_path / "synthetic_run"
        run.mkdir(exist_ok=True)
        (run / "final_primary.json").write_text(json.dumps(_bundle("M2", -8.0, gates)), encoding="utf-8")
        alt = {k: v for k, v in _bundle("M3", alt_coef, gates).items() if k not in ("support", "price_bins", "gates")}
        (run / "final_alternatives.json").write_text(json.dumps({"models": {"M3": alt}, "calibrations": {"M3": {"none": {"kind": "none"}}}}),
                                                     encoding="utf-8")
        (tmp_path / "current.json").write_text(json.dumps({"final": {"run": "synthetic_run"}}), encoding="utf-8")
        svc._bundles.clear()
    monkeypatch.setattr(svc, "_root", lambda: tmp_path)
    return write


def fake_query(sql, prm):
    assert sql.lstrip().upper().startswith("WITH") and "%(firm)s" in sql
    return pd.DataFrame([ROW])


def call(**kw):
    args = dict(firm="00012345", buyer="02142359", cpv2="45", method="priceQuotation", budget=1_000_000.0, query=fake_query)
    args.update(kw)
    return svc.price(**args)


def test_recommendation_when_models_agree(models):
    models({"ranking": True, "calibration": True})
    out = call(cost=700_000.0)
    assert out["state"] == "recommend"
    assert 0.5 <= out["optimum"]["best_ratio"] <= 1.0 and out["optimum"]["best_bid"] > 700_000
    assert len(out["p_win"]) == len(out["price_to_budget"]) == 101
    json.dumps(out)                                   # serializable as returned


def test_explore_without_cost_and_no_bid_above_budget(models):
    models({"ranking": True, "calibration": True})
    assert call()["state"] == "explore"
    nb = call(cost=1_200_000.0)
    assert nb["state"] == "no_bid" and nb["optimum"]["best_ratio"] is None


def test_failed_calibration_withholds_numbers(models):
    models({"ranking": True, "calibration": False})
    out = call(cost=700_000.0)
    assert out["state"] == "relative_only"
    assert "p_win" not in out and "optimum" not in out and "expected_profit_simulated" not in out
    assert out["percentile_among_comparable"] is not None


def test_disagreeing_alternative_gives_a_range(models):
    models({"ranking": True, "calibration": True}, alt_coef=-1.0)
    assert call(cost=700_000.0)["state"] in ("range", "unstable")


def test_extrapolation_outside_comparable_cells(models):
    models({"ranking": True, "calibration": True})
    assert call(cost=700_000.0, cpv2="33")["state"] == "extrapolation"


def test_inputs_are_validated(models):
    models({"ranking": True, "calibration": True})
    with pytest.raises(ValueError):
        call(firm="12345")
    with pytest.raises(ValueError):
        call(budget=0.0)


def test_no_model_run(tmp_path, monkeypatch):
    monkeypatch.setattr(svc, "_root", lambda: tmp_path)
    svc._bundles.clear()
    with pytest.raises(svc.NotAvailable):
        call()
    assert svc.status()["stages"] == {}


def test_routes_registered():
    paths = {r.path for r in app.routes}
    assert {"/api/v1/bid/status", "/api/v1/bid/price"} <= paths
