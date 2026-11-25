"""Sanction forecast: the probability that AMCU names a company within 3, 6, 12 or 24 months.

A probability of ENFORCEMENT ACTION by the competition authority, estimated from public procurement
records as of the prediction date. It is not a probability of guilt, corruption or collusion, and a low
value is not a clean record (project rule 1).

Everything is read from data/gold/forecast, written by analysis/studies/12_sanction_forecast:
  forecast_status.json             always: model, validation result, data dates, the gate outcome
  forecast_scores_<version>.parquet only when the model passed the deployment gate
  forecast_model_<version>.json     the fitted linear model, for scenario analysis
No probability is served unless the status says validated (the product never shows a model that failed).
"""
from __future__ import annotations

import datetime as dt
import json
import threading

import numpy as np
import pandas as pd

from app.config import settings
from app.core.privacy import Viewer, person
from app.data.sources import is_person_code

_lock = threading.Lock()
_cache: dict[str, tuple[float, object]] = {}
HORIZONS = (3, 6, 12, 24)
# Scenario inputs: activity and history only. Nothing here describes how to look less suspicious; the
# result is an association in past data, not the effect of changing anything.
SCENARIO_INPUTS = {"bids_12m": "lot bids in the past 12 months", "value_won_12m": "value won in the past 12 months (UAH)",
                   "buyers_12m": "distinct buyers in the past 12 months", "prior_decisions": "earlier AMCU decisions",
                   "cobidders_sanctioned": "co-bidders already named by AMCU"}


class NotValidated(Exception):
    """The forecast exists but did not pass validation, or has not been built."""


def _dir():
    return settings().gold / "forecast"


def _load(name: str, reader):
    p = _dir() / name
    if not p.exists():
        return None
    mt = p.stat().st_mtime
    with _lock:
        hit = _cache.get(name)
        if hit and hit[0] == mt:
            return hit[1]
    obj = reader(p)
    with _lock:
        _cache[name] = (mt, obj)
    return obj


def status() -> dict:
    s = _load("forecast_status.json", lambda p: json.loads(p.read_text(encoding="utf-8")))
    if s is None:
        return {"available": False, "validated": False,
                "message": "The sanction forecast has not been built yet (analysis/studies/12_sanction_forecast)."}
    return {**s, "available": True}


def _scores() -> pd.DataFrame:
    s = status()
    if not s.get("validated"):
        raise NotValidated(s.get("message") or "the forecast did not pass validation")
    df = _load(s["scores_file"], pd.read_parquet)
    if df is None:
        raise NotValidated("the validated score file is missing; rebuild it with fit_models.py --score")
    return df


def _name(row, viewer: Viewer) -> str:
    n = str(row.get("name") or "")
    return person(n, viewer) if is_person_code(row["edrpou"]) else n


def search(q: str, viewer: Viewer, limit: int = 20) -> dict:
    df = _scores()
    q = q.strip()
    if q.isdigit():
        hit = df[df.edrpou.str.startswith(q)]
    else:
        hit = df[df.name.fillna("").str.contains(q, case=False, regex=False)]
    hit = hit.sort_values("p12", ascending=False).head(limit)
    hide = withheld(gates(status()))[0]
    return {"rows": [{"edrpou": r.edrpou, "name": _name(r._asdict(), viewer), "p12": None if hide else float(r.p12),
                      "rank_pct": float(getattr(r, "pct_all", float("nan")))} for r in hit.itertuples()],
            "total": int(len(hit)), "probabilities_withheld": hide}


STALE_DAYS = 45
EVIDENCE = {
    "level": "experimental",
    "reason": ("After the point-in-time revalidation (docs/forecast/F7) the ranking held up on past data but has not yet "
               "been tested prospectively, and the probability level failed calibration in every period, so probabilities "
               "are withheld. Research use only; not for decisions about a company."),
}


def gates(s: dict, today: dt.date | None = None) -> dict:
    """Separate gates for ranking, probability calibration, each horizon, eligibility and data freshness.

    The status file may carry a 'revalidation' block (written by the point-in-time revalidation); without one the
    ranking and calibration gates stay experimental / failed whatever the old gate said."""
    today = today or dt.date.today()
    pdate = dt.date.fromisoformat(s["prediction_date"])
    rv = s.get("revalidation") or {}
    hz = {}
    for h in HORIZONS:
        end = (pd.Timestamp(pdate) + pd.DateOffset(months=h)).date()
        state = "expired" if end <= today else ("not validated" if h == 24 and not rv.get("h24_validated") else "open")
        hz[str(h)] = {"window": [pdate.isoformat(), end.isoformat()], "state": state}
    age = (today - pdate).days
    fresh = s.get("freshness") or {}
    return {
        "ranking": {"state": ("pass" if rv.get("prospective_pass") else "retrospective pass") if rv.get("ranking_pass") else "experimental",
                    "detail": rv.get("ranking_detail") or "out-of-time AUC 0.72 before the leakage correction; revalidation pending"},
        "calibration": {"state": "pass" if rv.get("calibration_pass") else "fail",
                        "detail": rv.get("calibration_detail") or "predicted / observed 0.27-2.33 across test periods"},
        "horizons": hz,
        "eligibility": {"rule": "at least one lot bid in the 12 months before the prediction date"},
        "freshness": {"prediction_date": pdate.isoformat(), "age_days": age,
                      "state": "stale" if age > STALE_DAYS or fresh.get("state") == "stale" else "current",
                      "sources": s.get("data")},
    }


def withheld(g: dict) -> tuple[bool, str]:
    """F6: probabilities are shown only when calibration passed and the data are current; otherwise withheld."""
    why = []
    if g["calibration"]["state"] != "pass":
        why.append("probability calibration did not pass revalidation (F7)")
    if g["freshness"]["state"] != "current":
        why.append(f"the prediction date is {g['freshness']['age_days']} days old")
    return bool(why), "; ".join(why)


def company(code: str, viewer: Viewer) -> dict | None:
    s = status()
    if not s.get("validated"):
        return {"validated": False, "status": s}
    df = _scores()
    row = df[df.edrpou == code]
    if row.empty:
        return None
    r = row.iloc[0].to_dict()
    g = gates(s)
    # decision grade needs the prospective test as well as retrospective ranking and calibration (F6)
    decision_grade = (g["calibration"]["state"] == "pass" and g["ranking"]["state"] == "pass"
                      and g["freshness"]["state"] == "current" and bool((s.get("revalidation") or {}).get("prospective_pass")))
    # probabilities only for windows that are still open; an ended window is history, never a current forecast
    hide, why = withheld(g)
    probs = {str(h): (None if hide or g["horizons"][str(h)]["state"] == "expired" else float(r[f"p{h}"])) for h in HORIZONS}
    return {
        "validated": True, "decision_grade": decision_grade, "evidence": EVIDENCE if not decision_grade else {"level": "validated"},
        "gates": g, "edrpou": code, "name": _name(r, viewer),
        "outcome": "named as liable in an AMCU decision on anticompetitive concerted actions in tenders (a finding that "
                   "can be appealed; not a fine, not a court judgment, not a probability of corruption)",
        "prediction_date": s["prediction_date"], "model_version": s["version"], "model": s["model"],
        "probabilities": probs,
        "probabilities_withheld": {"withheld": hide, "reason": why},
        "curve": None if hide else [{"months": 0, "p": 0.0}] + [{"months": h, "p": float(r[f"p{h}"]),
                                                                  "expired": g["horizons"][str(h)]["state"] == "expired"} for h in HORIZONS],
        "baseline": None if hide else s.get("baseline_rates"),
        "factors": json.loads(r["factors"]),
        "peers": {"industry": r.get("cpv2"), "industry_percentile": float(r["pct_industry"]),
                  "size_band": r.get("size_band"), "size_percentile": float(r["pct_size"]),
                  "overall_percentile": float(r["pct_all"]) if "pct_all" in r else None},
        "history": {k: (None if pd.isna(r.get(k)) else float(r.get(k))) for k in
                    ("bids_12m", "wins_12m", "value_won_12m", "buyers_12m", "prior_decisions", "cobidders_sanctioned",
                     "dasu_concluded", "dasu_violations")},
        "completeness": json.loads(r["completeness"]),
        "uncertainty": s.get("uncertainty"),
        "validation": s.get("validation"),
        "data": s.get("data"),
        "meaning": s.get("meaning"),
    }


def scenario(code: str, changes: dict, viewer: Viewer) -> dict | None:
    """Recompute one company's curve with selected inputs changed. Association in past data, not cause."""
    s = status()
    if not s.get("validated"):
        raise NotValidated(s.get("message") or "the forecast did not pass validation")
    bad = sorted(set(changes) - set(SCENARIO_INPUTS))
    if bad:
        raise ValueError(f"only these inputs can be changed: {sorted(SCENARIO_INPUTS)}; not {bad}")
    hide, why = withheld(gates(s))
    if hide:
        raise NotValidated(f"scenario probabilities are withheld: {why}")
    model = _load(s["model_file"], lambda p: json.loads(p.read_text(encoding="utf-8")))
    df = _scores()
    row = df[df.edrpou == code]
    if row.empty or model is None:
        return None
    names = s["feature_names"]
    x = row[[f"x_{j}" for j in range(len(names))]].to_numpy(float)[0]
    before = curve(model, x)
    x2 = x.copy()
    ix = {n: i for i, n in enumerate(names)}
    for k, v in changes.items():
        v = max(float(v), 0.0)
        if k == "bids_12m":
            wins = float(row.iloc[0]["wins_12m"])
            x2[ix["log_bids_12m"]] = np.log1p(v)
            x2[ix["win_rate_12m"]] = wins / v if v else np.nan
        elif k == "value_won_12m":
            x2[ix["log_value_won_12m"]] = np.log1p(v / 1000)
        elif k == "buyers_12m":
            x2[ix["log_buyers_12m"]] = np.log1p(v)
        elif k == "prior_decisions":
            x2[ix["log_prior_decisions"]] = np.log1p(v)
            x2[ix["prior_sanctioned"]] = float(v > 0)
        elif k == "cobidders_sanctioned":
            cob = np.expm1(x[ix["log_cobidders_12m"]])
            x2[ix["log_cobidders_sanctioned"]] = np.log1p(v)
            x2[ix["cobidder_sanctioned_share"]] = v / cob if cob > 0 else np.nan
    return {"edrpou": code, "changed": changes, "before": before, "after": curve(model, x2),
            "note": "An association in past data, not the effect of changing anything, and not advice on avoiding "
                    "enforcement. Only the inputs listed can be changed; everything else stays at the company's values."}


def _tree(node: dict, x: np.ndarray) -> float:
    while "leaf_value" not in node:
        v = x[node["split_feature"]]
        miss = node.get("missing_type", "None")
        if (miss == "NaN" and np.isnan(v)) or (miss == "Zero" and (np.isnan(v) or v == 0)):
            left = node["default_left"]
        else:
            left = (0.0 if np.isnan(v) else v) <= node["threshold"]
        node = node["left_child"] if left else node["right_child"]
    return node["leaf_value"]


def curve(model: dict, x: np.ndarray) -> dict:
    """The served model (a LightGBM discrete-time hazard, as plain JSON trees) for one company."""
    hz = []
    off = model.get("interval_offsets") or [0.0, 0.0, 0.0, 0.0]   # log-odds baseline (enforcement-rate model), if any
    for k in range(4):
        xk = np.append(x, k)
        raw = sum(_tree(t, xk) for t in model["trees"]) + off[k]
        hz.append(1 / (1 + np.exp(-raw)))
    hz = np.clip(np.array(hz), 1e-12, 1 - 1e-12)
    odds = hz / (1 - hz) * model["factor"]
    F = 1 - np.cumprod(1 - odds / (1 + odds))
    return {str(h): float(p) for h, p in zip(HORIZONS, F)}
