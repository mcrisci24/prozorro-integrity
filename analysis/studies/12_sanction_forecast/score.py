# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Production step of the sanction forecast: refit the validated model and score the latest population.

Runs only from fit_models.py --score, after the model comparison. If the deployment gate failed it writes
a status file saying so and nothing else: the product then shows the validation result and no company
probabilities.

Writes to data/gold/forecast/ (read by platform/apps/api/app/services/forecast.py):
  forecast_status.json                 model, version, gate, validation summary, data dates, meaning
  forecast_scores_<version>.parquet     one row per eligible company at the last prediction date
  forecast_model_<version>.json         the fitted trees (plain JSON) for scenario analysis in the API
  forecast_model_<version>.lgb.txt      the same model in LightGBM's own format
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date

import numpy as np
import pandas as pd

import fit_models as F
import panel as P
import survival as S

BUDGETS = {"top1pct": "the top 1% of companies", "top5pct": "the top 5%"}


def _size_band(b: float) -> str:
    return "1 bid" if b <= 1 else "2-5 bids" if b <= 5 else "6-20 bids" if b <= 20 else "21+ bids"


def tree_predict(model: dict, x: np.ndarray) -> float:
    """Raw score of a LightGBM dump for one row (numerical splits, LightGBM's missing-value rules)."""
    total = 0.0
    for t in model["trees"]:
        node = t
        while "leaf_value" not in node:
            v = x[node["split_feature"]]
            miss = node.get("missing_type", "None")
            if (miss == "NaN" and math.isnan(v)) or (miss == "Zero" and (math.isnan(v) or v == 0)):
                left = node["default_left"]
            else:
                left = (0.0 if math.isnan(v) else v) <= node["threshold"]
            node = node["left_child"] if left else node["right_child"]
        total += node["leaf_value"]
    return total


def tree_curve(model: dict, x: np.ndarray) -> np.ndarray:
    hz = np.array([1 / (1 + math.exp(-tree_predict(model, np.append(x, k)))) for k in range(len(S.INTERVALS))])
    return S.recalibrate(S.cumulative(hz[None, :]), model["factor"])[0]


def shown(name: str, v: float, Xp: pd.DataFrame, i: int):
    """A factor's value in plain units: counts, hryvnias, years, shares; never the model's log scale."""
    if name in F.CATS:
        return str(Xp[name].iloc[i])
    if not np.isfinite(v):
        return None
    if name == "log_value_won_12m":
        return round(float(np.expm1(v) * 1000))
    if name == "log_days_since_decision":
        return round(float(np.expm1(v)))
    if name.startswith("log_"):
        return round(float(np.expm1(v)))
    return round(float(v), 3)


def fit_and_score(df: pd.DataFrame, X_all: pd.DataFrame, chosen: str, res: dict) -> None:
    out = F.OUT
    version = f"sf-{P.CONFIG_HASH}-{date.today():%Y%m%d}"
    fin = res["folds"]["final"]
    fresh = res["folds"].get("fresh", {})
    spec = next(s for s in F.SPECS if s[0] == chosen)
    m12 = fin["models"][chosen]["by_h"]["12"]
    citl_seen = [res["folds"][f]["models"][chosen]["by_h"][h]["calibration_in_the_large"]
                 for f in res["folds"] for h in res["folds"][f]["models"][chosen]["by_h"]]
    status = {
        "version": version, "built": str(date.today()), "model": chosen, "panel": res["panel"],
        "validated": bool(res["gate_result"]["passed"]), "gate": res["gate_result"],
        "validation": {
            "final_test_12m": {k: m12[k] for k in ("roc_auc", "pr_auc", "base_rate", "calibration_in_the_large",
                                                    "calibration_slope", "top1pct", "top5pct")},
            "final_test_12m_ci": fin["bootstrap_12m"][chosen],
            "fresh_test": {h: {k: v[k] for k in ("roc_auc", "pr_auc", "base_rate", "calibration_in_the_large")}
                           for h, v in fresh.get("models", {}).get(chosen, {}).get("by_h", {}).items()},
            "fresh_test_ci": fresh.get("bootstrap_12m", {}).get(chosen),
            "rolling_12m_auc": {f: res["folds"][f]["models"][chosen]["by_h"]["12"]["roc_auc"] for f in ("A", "B", "final")},
            "calibration_range_seen": [float(min(citl_seen)), float(max(citl_seen))],
        },
        "uncertainty": ("Across the test periods, predicted / observed ranged from "
                        f"{min(citl_seen):.2f} to {max(citl_seen):.2f}: absolute levels follow how actively AMCU "
                        "enforces, which changes from year to year. The ranking was stable; read the level as "
                        "approximate and the rank among peers as the firmer result."),
        "meaning": ("The estimated probability that the Antimonopoly Committee names this company in a decision on "
                    "anticompetitive concerted actions within the horizon, from public procurement records as of "
                    "the prediction date. It is not a probability of guilt, corruption or collusion; a low value "
                    "is not a clean record; companies supplying only redacted defense tenders are not visible."),
        "data": {"bids_to": "2026-04-17", "amcu_decisions_to": "2026-09-24", "outcomes_complete_to": P.ADMIN_END,
                 "registry_snapshot": "2026-09-29", "known_gap": "AMCU decisions dated January-February 2026 are "
                 "almost absent from the source data (2 and 4, against 62-234 in neighboring months)"},
    }
    if not status["validated"]:
        status["message"] = ("The forecast was built and tested but did not pass the deployment gate, so no company "
                             "probabilities are shown. See docs/forecast/F3_model_report.md.")
        (out / "forecast_status.json").write_text(json.dumps(status, indent=1, default=float), encoding="utf-8")
        print("gate failed: status written, no scores")
        return

    # 1. production model: every panel date, outcomes to ADMIN_END, the validated specification unchanged
    time, ev = S.outcome(df.t, df.next_dd, F.ADMIN_END, F.ADMIN_END)
    m = F.Model(*spec)
    m._nd = df.next_dd.reset_index(drop=True)
    Xr = X_all.reset_index(drop=True)
    m.fit(Xr, time, ev, df.w.to_numpy(float), P.ADMIN_END, df.t.reset_index(drop=True))
    print("production model fitted:", chosen, "rounds", getattr(m, "rounds", None), "recalibration", round(m.factor, 3))

    # 2. the population at the last prediction date (never sampled)
    pop, meta = P.fetch(score=True)
    pop = P.tidy(pop)
    Xp = F.features(pop)
    Fp = m.predict(Xp)
    status["prediction_date"] = str(pop.t.max().date())
    status["population"] = {"companies": int(len(pop)), "query": meta}

    # 3. explanations: per-feature contributions to the 6-12 month hazard (log-odds, TreeSHAP)
    Z = F.tree_matrix(Xp, m.cols, m.levels)
    names = list(m.cols) + F.CATS
    zk = m.m._pp(Z, np.arange(len(Z)), np.full(len(Z), 2))
    contrib = m.m.m.booster_.predict(zk, pred_contrib=True)[:, : len(names)]
    labels = FEATURE_LABELS
    factors = []
    for i in range(len(pop)):
        order = np.argsort(-np.abs(contrib[i]))[:6]
        factors.append(json.dumps([{"feature": names[j], "label": labels.get(names[j], names[j]),
                                    "value": shown(names[j], Z[i, j], Xp, i),
                                    "effect": "raises" if contrib[i, j] > 0 else "lowers",
                                    "log_odds": round(float(contrib[i, j]), 4)} for j in order], ensure_ascii=False))

    # 4. peers and completeness
    sc = pd.DataFrame({"edrpou": pop.edrpou, "name": pop.get("name"), "t": pop.t.dt.date.astype(str),
                       "p3": Fp[:, 0], "p6": Fp[:, 1], "p12": Fp[:, 2], "p24": Fp[:, 3],
                       "cpv2": pop.cpv2, "region": pop.region, "size_band": pop.bids_12m.map(_size_band)})
    sc["pct_industry"] = sc.groupby("cpv2").p12.rank(pct=True)
    sc["pct_size"] = sc.groupby("size_band").p12.rank(pct=True)
    sc["pct_all"] = sc.p12.rank(pct=True)
    for c in ("bids_12m", "wins_12m", "value_won_12m", "buyers_12m", "prior_decisions", "cobidders_sanctioned",
              "dasu_concluded", "dasu_violations"):
        sc[c] = pop[c].values
    sc["factors"] = factors
    comp_fields = {"registry match (age)": pop.reg.notna(), "contact details on bids": pop.contact_links.notna(),
                   "tender officer named": pop.top_officer_win_share.notna(), "buyer region": pop.region.notna(),
                   "priced competitive lots": pop.priced_12m.fillna(0) > 0}
    sc["completeness"] = [json.dumps({k: bool(v.iloc[i]) for k, v in comp_fields.items()}) for i in range(len(pop))]
    for j, n in enumerate(names):
        sc[f"x_{j}"] = Z[:, j]

    # 5. the model as plain JSON for scenarios, checked against LightGBM itself
    dump = m.m.m.booster_.dump_model()
    model_json = {"kind": "lgbm_hazard", "version": version, "features": names + ["interval"], "factor": m.factor,
                  "trees": [t["tree_structure"] for t in dump["tree_info"]], "cats": {c: m.levels[c] for c in F.CATS},
                  "scenario_inputs": {"prior_decisions": names.index("log_prior_decisions"),
                                      "cobidders_sanctioned": names.index("log_cobidders_sanctioned"),
                                      "value_won_12m": names.index("log_value_won_12m"),
                                      "buyers_12m": names.index("log_buyers_12m")}}
    for i in np.random.default_rng(0).choice(len(Z), 200, replace=False):
        assert np.allclose(tree_curve(model_json, Z[i]), Fp[i], atol=1e-6), "JSON trees disagree with LightGBM"
    mpath, tpath = out / f"forecast_model_{version}.json", out / f"forecast_model_{version}.lgb.txt"
    mpath.write_text(json.dumps(model_json), encoding="utf-8")
    m.m.m.booster_.save_model(str(tpath))
    spath = out / f"forecast_scores_{version}.parquet"
    sc.to_parquet(spath, index=False)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    status.update({"scores_file": spath.name, "model_file": mpath.name, "feature_names": names,
                   "checksums": {spath.name: sha(spath), mpath.name: sha(mpath), tpath.name: sha(tpath)},
                   "baseline_rates": {str(h): float(np.average(Fp[:, j])) for j, h in enumerate(S.HORIZONS)},
                   "training": {"rows": int(len(df)), "events": int(ev.sum()), "rounds": getattr(m, "rounds", None),
                                "recalibration_factor": m.factor, "provenance": res["provenance"]}})
    (out / "forecast_status.json").write_text(json.dumps(status, indent=1, default=float), encoding="utf-8")
    print("scored", len(sc), "companies at", status["prediction_date"], "->", spath.name)


FEATURE_LABELS = {
    "log_bids_12m": "lot bids in the past 12 months", "log_bids_3m": "lot bids in the past 3 months",
    "log_bids_6m": "lot bids in the past 6 months", "log_value_won_12m": "value won in the past 12 months",
    "log_buyers_12m": "distinct buyers bid to", "is_sole_trader": "sole trader (individual)",
    "has_contact_link": "shares a phone or e-mail with another bidder", "log_contact_links": "contact links to other bidders",
    "log_repeat_cobidders": "rivals met 5+ times", "top_cobidder_share": "share of encounters with its most frequent rival",
    "cheapest_lost_rate": "how often it bid lowest and lost", "single_win_share": "share of wins with no competitor",
    "strength_12m": "wins against what its participation predicts", "prior_sanctioned": "named in an earlier AMCU decision",
    "log_prior_decisions": "earlier AMCU decisions", "log_days_since_decision": "time since its last AMCU decision",
    "bid_trend_6m": "bidding trend, last 6 months against the 6 before", "win_rate_12m": "win rate",
    "won_not_cheapest_rate": "share of wins at a price above the cheapest bid", "mean_premium_12m": "average price above the cheapest bid",
    "top_buyer_share": "share of bids to its main buyer", "buyer_hhi": "concentration of its buyers",
    "top_buyer_win_share": "share of wins from its main buyer", "top_officer_win_share": "share of wins under one tender officer",
    "log_cobidders_12m": "distinct rivals met", "log_cobidders_sanctioned": "rivals already named by AMCU",
    "cobidder_sanctioned_share": "share of rivals already named by AMCU", "uses_service_contact": "uses a shared service contact",
    "log_dasu_concluded": "state-audit conclusions on tenders it won (12 months)", "dasu_violation_share": "share of those audits with a violation",
    "age_years": "company age", "in_registry": "found in the company registry", "months_since_last_bid": "months since its last bid",
    "cpv2": "main industry (CPV division)", "region": "main buyer region"}
