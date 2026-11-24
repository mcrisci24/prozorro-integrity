"""Sanction forecast service: unit tests on synthetic files, and an integration check on the built files."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.services import forecast as svc

LEAF = lambda v: {"leaf_value": v}


def _model(factor=1.0):
    # one tree: interval feature (index 1) <= 1.5 -> -6, else -4; feature 0 missing -> left
    return {"factor": factor, "trees": [{"split_feature": 1, "threshold": 1.5, "default_left": True, "missing_type": "None",
                                         "left_child": LEAF(-6.0), "right_child": LEAF(-4.0)}]}


def test_curve_is_monotone_and_matches_hand_computation():
    c = svc.curve(_model(), np.array([0.0]))
    h = [1 / (1 + np.exp(6)), 1 / (1 + np.exp(6)), 1 / (1 + np.exp(4)), 1 / (1 + np.exp(4))]
    want = 1 - np.cumprod(1 - np.array(h))
    assert [c[k] for k in ("3", "6", "12", "24")] == pytest.approx(want.tolist())
    assert c["3"] <= c["6"] <= c["12"] <= c["24"]


def test_recalibration_factor_scales_up():
    assert svc.curve(_model(2.0), np.array([0.0]))["12"] > svc.curve(_model(1.0), np.array([0.0]))["12"]


def test_missing_values_follow_lightgbm_rules():
    node = {"split_feature": 0, "threshold": 0.5, "default_left": False, "missing_type": "NaN",
            "left_child": LEAF(1.0), "right_child": LEAF(2.0)}
    assert svc._tree(node, np.array([np.nan])) == 2.0      # NaN goes the default way (right)
    node["missing_type"] = "None"
    assert svc._tree(node, np.array([np.nan])) == 1.0      # NaN read as 0 -> left


def test_no_probabilities_without_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(svc, "_dir", lambda: tmp_path)
    svc._cache.clear()
    assert svc.status()["validated"] is False
    (tmp_path / "forecast_status.json").write_text(json.dumps({"validated": False, "message": "failed the gate"}))
    svc._cache.clear()
    out = svc.company("12345678", viewer=None)
    assert out["validated"] is False and "probabilities" not in out
    with pytest.raises(svc.NotValidated):
        svc.search("abc", viewer=None)


def test_scenario_rejects_inputs_outside_the_allowlist(tmp_path, monkeypatch):
    monkeypatch.setattr(svc, "_dir", lambda: tmp_path)
    (tmp_path / "forecast_status.json").write_text(json.dumps({"validated": True, "scores_file": "s.parquet",
                                                               "model_file": "m.json", "feature_names": ["a"]}))
    svc._cache.clear()
    with pytest.raises(ValueError):
        svc.scenario("12345678", {"has_contact_link": 0}, viewer=None)


BUILT = Path(__file__).resolve().parents[5] / "data" / "gold" / "forecast" / "forecast_status.json"


@pytest.mark.skipif(not BUILT.exists(), reason="forecast not built")
def test_served_trees_reproduce_the_scored_file():
    st = json.loads(BUILT.read_text(encoding="utf-8"))
    if not st.get("validated"):
        pytest.skip("forecast not validated")
    model = json.loads((BUILT.parent / st["model_file"]).read_text(encoding="utf-8"))
    sc = pd.read_parquet(BUILT.parent / st["scores_file"])
    names = st["feature_names"]
    for _, r in sc.sample(25, random_state=1).iterrows():
        c = svc.curve(model, r[[f"x_{j}" for j in range(len(names))]].to_numpy(float))
        assert [c[k] for k in ("3", "6", "12", "24")] == pytest.approx([r.p3, r.p6, r.p12, r.p24], abs=1e-6)
