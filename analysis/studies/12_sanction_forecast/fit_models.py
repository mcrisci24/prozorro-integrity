# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Sanction forecast: compare survival models out of time, test once, and score only if the gate passes.

A forecast is P(an AMCU decision names the company within h months of the prediction date | what was
public about it then). It is a probability of ENFORCEMENT ACTION, never of guilt or corruption (rule 1).

DESIGN (fixed before any test result was seen; docs/forecast/F2_target_and_features.md)
  Rolling folds. Training uses prediction dates before the cutoff, with outcomes truncated at the
  cutoff (a later decision is unknown then: censored, never negative). Test dates come after it.
    fold A    cutoff 2023-01-01   test dates 2023-01 .. 2023-10   horizons 3, 6, 12, 24 months
    fold B    cutoff 2024-01-01   test dates 2024-01 .. 2024-07   horizons 3, 6, 12, 24
    final     cutoff 2025-01-01   test dates 2025-01 .. 2025-07   horizons 3, 6, 12 (24 not yet observable)
  Model choice uses folds A and B only. The final fold is run once, for the chosen model and the
  baselines, after the choice is written down.
  Dependence: intervals come from a bootstrap over clusters = companies, merged when AMCU named them in the
  same decision (repeated dates of one company and co-defendants are not independent).

DEPLOYMENT GATE (all must hold on the final fold, 12 months)
  ROC-AUC >= 0.70; ROC-AUC above the size-only baseline with the clustered 95% interval of the difference
  above 0; calibration-in-the-large within [0.67, 1.5] and calibration slope within [0.7, 1.3] (after the
  recalibration that uses training data only); leakage tests pass (analysis/tests).

    py -3.12 analysis/studies/12_sanction_forecast/fit_models.py          compare, test, write the report
    py -3.12 analysis/studies/12_sanction_forecast/fit_models.py --score  also fit the production model and
                                                                          score the latest population
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import argparse  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import panel as P  # noqa: E402
import survival as S  # noqa: E402

OUT = GOLD / "forecast"
ADMIN_END = pd.Timestamp(P.ADMIN_END)
FOLDS = [("A", "2023-01-01", ["2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01"], (3, 6, 12, 24)),
         ("B", "2024-01-01", ["2024-01-01", "2024-04-01", "2024-07-01"], (3, 6, 12, 24)),
         ("final", "2025-01-01", ["2025-01-01", "2025-04-01", "2025-07-01"], (3, 6, 12)),
         ("fresh", "2025-10-01", ["2025-10-01", "2026-01-01"], (3, 6))]
GATE = {"auc_min": 0.70, "citl": (0.67, 1.5), "slope": (0.7, 1.3)}
BOOT = 200
CATS = ["cpv2", "region"]

SIZE = ["log_bids_12m", "log_bids_3m", "log_value_won_12m", "log_buyers_12m", "is_sole_trader"]
HISTORY = ["prior_sanctioned", "log_prior_decisions", "log_days_since_decision"]
IC = SIZE + ["has_contact_link", "log_contact_links", "log_repeat_cobidders", "top_cobidder_share",
             "cheapest_lost_rate", "single_win_share", "strength_12m"]
FULL = IC + HISTORY + ["log_bids_6m", "bid_trend_6m", "win_rate_12m",
                       "won_not_cheapest_rate", "mean_premium_12m", "top_buyer_share", "buyer_hhi",
                       "top_buyer_win_share", "top_officer_win_share", "log_cobidders_12m", "log_cobidders_sanctioned",
                       "cobidder_sanctioned_share", "uses_service_contact", "log_dasu_concluded",
                       "dasu_violation_share", "age_years", "in_registry", "months_since_last_bid"]
NO_HISTORY = [c for c in FULL if c not in HISTORY + ["log_cobidders_sanctioned", "cobidder_sanctioned_share"]]


def features(df: pd.DataFrame) -> pd.DataFrame:
    """Model features from panel columns. Every input is dated before t (panel.py)."""
    lg = np.log1p
    div = lambda a, b: np.where(b > 0, a / b.where(b > 0, 1), np.nan)
    X = pd.DataFrame(index=df.index)
    for c in ("bids_3m", "bids_6m", "bids_12m", "buyers_12m"):
        X[f"log_{c}"] = lg(df[c])
    X["bid_trend_6m"] = lg(df.bids_6m) - lg(df.bids_12m - df.bids_6m)   # last 6 months against the 6 before
    X["win_rate_12m"] = df.wins_12m / df.bids_12m
    X["strength_12m"] = div(df.cwins_12m, df.par_12m)
    X["single_win_share"] = div(df.single_wins_12m, df.wins_12m)
    X["log_value_won_12m"] = lg(df.value_won_12m.clip(lower=0) / 1000)
    X["cheapest_lost_rate"] = div(df.cheapest_lost_12m, df.priced_12m)
    X["won_not_cheapest_rate"] = div(df.won_not_cheapest_12m, df.wins_12m)
    X["mean_premium_12m"] = df.mean_premium_12m
    for c in ("top_buyer_share", "buyer_hhi", "top_buyer_win_share", "top_officer_win_share", "top_cobidder_share"):
        X[c] = df[c]
    X["log_cobidders_12m"] = lg(df.cobidders_12m.fillna(0))
    X["log_repeat_cobidders"] = lg(df.repeat_cobidders_12m.fillna(0))
    X["log_cobidders_sanctioned"] = lg(df.cobidders_sanctioned.fillna(0))
    X["cobidder_sanctioned_share"] = div(df.cobidders_sanctioned.fillna(0), df.cobidders_12m.fillna(0))
    X["has_contact_link"] = (df.contact_links.fillna(0) > 0).astype(float)
    X["log_contact_links"] = lg(df.contact_links.fillna(0))
    X["uses_service_contact"] = df.uses_service_contact.fillna(0)
    X["log_prior_decisions"] = lg(df.prior_decisions.fillna(0))
    X["prior_sanctioned"] = (df.prior_decisions.fillna(0) > 0).astype(float)
    X["log_days_since_decision"] = lg(df.days_since_decision)
    X["log_dasu_concluded"] = lg(df.dasu_concluded.fillna(0))
    X["dasu_violation_share"] = div(df.dasu_violations.fillna(0), df.dasu_concluded.fillna(0))
    age = (df.t - df.reg).dt.days / 365.25
    X["age_years"] = age.where(age >= 0)
    X["in_registry"] = df.reg.notna().astype(float)
    X["is_sole_trader"] = (df.edrpou.str.len() == 10).astype(float)
    X["months_since_last_bid"] = (df.t - df.last_bid).dt.days / S.MONTH
    X["cpv2"] = df.cpv2.fillna("??").astype(str)
    X["region"] = df.region.fillna("??").astype(str)
    return X


def tree_matrix(X: pd.DataFrame, cols: list[str], levels: dict) -> np.ndarray:
    parts = [X[cols].to_numpy(float)]
    for c in CATS:
        parts.append(X[c].map({v: i for i, v in enumerate(levels[c])}).fillna(len(levels[c])).to_numpy(float)[:, None])
    return np.column_stack(parts)


class Model:
    """One named specification: features, learner, and the training-only recalibration factor."""

    def __init__(self, name, kind, cols, cats=True, strata=None):
        self.name, self.kind, self.cols, self.cats, self.strata = name, kind, cols, cats, strata

    def fit(self, X, time, event, w, cutoff, origins):
        self.levels = {c: list(X[c].value_counts().index[:25]) for c in CATS}
        if self.kind == "km":
            st = X[self.strata].to_numpy() if self.strata else None
            self.m = S.KMBaseline().fit(time, event, w, st)
        elif self.kind in ("logit", "cox", "cox10"):
            self.d = S.Design(self.cols, CATS if self.cats else []).fit(X)
            Z = self.d.transform(X)
            learner = {"logit": S.DiscreteHazard("logit", C=0.1), "cox": S.CoxL2(l2=0.01), "cox10": S.CoxL2(l2=0.1)}[self.kind]
            self.m = learner.fit(Z, time, event, w)
        else:
            Z = tree_matrix(X, self.cols, self.levels) if self.cats else X[self.cols].to_numpy(float)
            inner = pd.Timestamp(cutoff) - pd.DateOffset(months=12)
            tr, va = (origins < inner).to_numpy(), (origins >= inner).to_numpy()
            t_in, e_in = S.outcome(origins[tr], self._nd[tr], inner, ADMIN_END)
            probe = S.DiscreteHazard("lgbm").fit(Z[tr], t_in, e_in, w[tr], eval_set=(Z[va], time[va], event[va], w[va]))
            self.rounds = max(probe.rounds, 50)
            self.m = S.DiscreteHazard("lgbm", lgbm_params={"n_estimators": self.rounds}).fit(Z, time, event, w)
        # recalibration factor from training data only: the last two prediction dates with 3 months observed
        last = np.sort(origins[origins <= pd.Timestamp(cutoff) - pd.DateOffset(months=3)].unique())[-2:]
        m = origins.isin(last).to_numpy()
        F3 = self.predict(X[m], recal=False)[:, 0]
        y3 = ((event[m] == 1) & (time[m] <= 3)).astype(float)
        p_obs, p_hat = np.average(y3, weights=w[m]), np.average(F3, weights=w[m])
        self.factor = float((p_obs / (1 - p_obs)) / (p_hat / (1 - p_hat))) if 0 < p_obs < 1 and 0 < p_hat < 1 else 1.0
        return self

    def predict(self, X, recal=True):
        if self.kind == "km":
            F = self.m.predict(len(X), X[self.strata].to_numpy() if self.strata else None)
        elif self.kind in ("logit", "cox", "cox10"):
            F = self.m.predict(self.d.transform(X))
        else:
            Z = tree_matrix(X, self.cols, self.levels) if self.cats else X[self.cols].to_numpy(float)
            F = self.m.predict(Z)
        return S.recalibrate(F, self.factor) if recal and self.kind != "km" else F


SPECS = [("historical rate", "km", [], False, None),
         ("historical rate by prior sanction", "km", [], False, "prior_sanctioned"),
         ("size only (logit hazard)", "logit", SIZE, False, None),
         ("console indicators + size (logit hazard)", "logit", IC, False, None),
         ("full (logit hazard)", "logit", FULL, True, None),
         ("full (Cox, ridge)", "cox", FULL, True, None),
         ("full (Cox, stronger ridge)", "cox10", FULL, True, None),
         ("full (LightGBM hazard)", "lgbm", FULL, True, None),
         ("no sanction history (LightGBM hazard)", "lgbm", NO_HISTORY, True, None)]


def clusters_for(test: pd.DataFrame, time, event) -> np.ndarray:
    """Company clusters, merged through shared decisions (union-find over companies named together)."""
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e, dk in zip(test.edrpou, test.next_dk.where(event == 1)):
        find(e)
        if isinstance(dk, str):
            parent[find(e)] = find("dk:" + dk)
    return np.array([find(e) for e in test.edrpou])


def evaluate(models: dict, test: pd.DataFrame, X: pd.DataFrame, horizons, boot=True) -> dict:
    hb = 12 if 12 in horizons else max(horizons)          # horizon for bootstrap, per-date and subgroup checks
    time, event = S.outcome(test.t, test.next_dd, ADMIN_END, ADMIN_END)
    w = test.w.to_numpy(float)
    cl = clusters_for(test, time, event)
    preds = {n: m.predict(X) for n, m in models.items()}
    raw = {n: m.predict(X, recal=False) for n, m in models.items() if m.kind != "km"}
    out = {"rows": int(len(test)), "weighted": float(w.sum()), "clusters": int(len(np.unique(cl))), "models": {}}
    hmax = max(horizons)
    tt = np.minimum(time, hmax)
    for n, F in preds.items():
        r = {"c_index": S.cindex(tt, event * (time <= hmax), F[:, S.HORIZONS.index(12)], w), "by_h": {}}
        briers = [0.0]
        for h in horizons:
            y, known = S.horizon_label(time, event, h)
            assert known.all(), f"horizon {h} not fully observed for every test row"
            j = S.HORIZONS.index(h)
            r["by_h"][h] = S.horizon_metrics(F[:, j], y, w)
            if n in raw:
                r["by_h"][h]["raw_calibration_in_the_large"] = float(np.average(raw[n][:, j], weights=w) / max(np.average(y, weights=w), 1e-12))
            briers.append(r["by_h"][h]["brier"])
        grid = [0] + list(horizons)
        r["integrated_brier"] = float(getattr(np, "trapezoid", getattr(np, "trapz", None))(briers, grid) / grid[-1])
        out["models"][n] = r
    if boot:
        y12, _ = S.horizon_label(time, event, hb)
        from sklearn.metrics import average_precision_score, roc_auc_score
        base = "size only (logit hazard)"
        out["bootstrap_12m"] = {}
        out["bootstrap_horizon"] = hb
        for n in preds:
            if n.startswith("historical"):
                continue
            p, pb = preds[n][:, S.HORIZONS.index(hb)], preds[base][:, S.HORIZONS.index(hb)]
            auc = S.cluster_bootstrap(lambda ww: roc_auc_score(y12, p, sample_weight=ww), cl, w, BOOT)
            ap = S.cluster_bootstrap(lambda ww: average_precision_score(y12, p, sample_weight=ww), cl, w, BOOT)
            d_auc = S.cluster_bootstrap(lambda ww: roc_auc_score(y12, p, sample_weight=ww) - roc_auc_score(y12, pb, sample_weight=ww), cl, w, BOOT)
            d_ap = S.cluster_bootstrap(lambda ww: average_precision_score(y12, p, sample_weight=ww) - average_precision_score(y12, pb, sample_weight=ww), cl, w, BOOT)
            q = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
            out["bootstrap_12m"][n] = {"roc_auc": q(auc), "pr_auc": q(ap), "roc_auc_minus_size": q(d_auc), "pr_auc_minus_size": q(d_ap)}
    out["_preds"] = preds
    out["_time_event"] = (time, event)
    return out


def subgroups(test: pd.DataFrame, X: pd.DataFrame, F12: np.ndarray, time, event, h: int = 12) -> dict:
    y, _ = S.horizon_label(time, event, h)
    w = test.w.to_numpy(float)
    groups = {
        "size: 1 bid": X.log_bids_12m <= np.log1p(1), "size: 2-5 bids": (X.log_bids_12m > np.log1p(1)) & (X.log_bids_12m <= np.log1p(5)),
        "size: 6-20 bids": (X.log_bids_12m > np.log1p(5)) & (X.log_bids_12m <= np.log1p(20)), "size: 21+ bids": X.log_bids_12m > np.log1p(20),
        "sole traders": X.is_sole_trader == 1, "legal entities": X.is_sole_trader == 0,
        "first sanction (no prior decision)": X.prior_sanctioned == 0, "previously sanctioned": X.prior_sanctioned == 1}
    for c in ("cpv2", "region"):
        for v in X[c].value_counts().index[:6]:
            groups[f"{c} {v}"] = X[c] == v
    out = {}
    for g, m in groups.items():
        m = m.to_numpy()
        if m.sum() < 200 or y[m].sum() < 10:
            out[g] = {"rows": int(m.sum()), "events": int(y[m].sum()), "note": "too few for a stable estimate"}
            continue
        r = S.horizon_metrics(F12[m], y[m], w[m])
        out[g] = {k: r[k] for k in ("n", "events", "base_rate", "roc_auc", "pr_auc", "calibration_in_the_large")}
    return out


def strip(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


def provenance() -> dict:
    def git(*a):
        try:
            return subprocess.run(["git", *a], capture_output=True, text=True, cwd=_Path(__file__).parents[3]).stdout.strip()
        except OSError:
            return None
    import lightgbm
    import sklearn
    return {"commit": git("rev-parse", "--short", "HEAD"), "dirty": bool(git("status", "--porcelain")),
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "sklearn": sklearn.__version__, "lightgbm": lightgbm.__version__}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--score-only", action="store_true", help="reuse model_report.json; refit and score only")
    a = ap.parse_args()
    t0 = time.time()
    if a.score_only:
        res = json.loads((OUT / "model_report.json").read_text(encoding="utf-8"))
        df = P.tidy(pd.read_parquet(OUT / res["panel"]))
        import score as SC
        SC.fit_and_score(df, features(df), res["gate_result"]["model"], res)
        return
    path = OUT / f"panel_{P.CONFIG_HASH}.parquet"
    df = pd.read_parquet(path)
    df = P.tidy(df)
    X_all = features(df)
    res = {"panel": path.name, "config": P.CONFIG, "provenance": provenance(), "gate": GATE, "folds": {}}
    chosen = None
    for fold, cutoff, test_dates, horizons in FOLDS:
        c = pd.Timestamp(cutoff)
        tr = (df.t < c).to_numpy()
        te = df.t.isin(pd.to_datetime(test_dates)).to_numpy()
        time_tr, ev_tr = S.outcome(df.t[tr], df.next_dd[tr], c, ADMIN_END)
        specs = SPECS if fold in ("A", "B") else [s for s in SPECS if s[0] in (chosen, "historical rate", "historical rate by prior sanction",
                                                                             "size only (logit hazard)", "console indicators + size (logit hazard)")]
        models = {}
        for name, kind, cols, cats, strata in specs:
            m = Model(name, kind, cols, cats, strata)
            m._nd = df.next_dd[tr].reset_index(drop=True)
            Xtr = X_all[tr].reset_index(drop=True)
            models[name] = m.fit(Xtr, time_tr, ev_tr, df.w[tr].to_numpy(float), cutoff, df.t[tr].reset_index(drop=True))
            print(f"  fold {fold}: fitted {name} ({time.time() - t0:.0f}s)", flush=True)
        test = df[te].reset_index(drop=True)
        Xte = X_all[te].reset_index(drop=True)
        ev = evaluate(models, test, Xte, horizons)
        tm, evn = ev.pop("_time_event")
        preds = ev.pop("_preds")
        ev["train_rows"], ev["train_events"] = int(tr.sum()), int(ev_tr.sum())
        ev["recalibration_factor"] = {n: m.factor for n, m in models.items() if m.kind != "km"}
        ev["lgbm_rounds"] = {n: m.rounds for n, m in models.items() if m.kind == "lgbm"}
        ev["cox_converged"] = {n: [m.m.converged, m.m.n_iter] for n, m in models.items() if m.kind.startswith("cox")}
        hb = 12 if 12 in horizons else max(horizons)
        hj = S.HORIZONS.index(hb)
        ev["per_date_12m_auc"] = {}
        for d in test_dates:
            mm = (test.t == pd.Timestamp(d)).to_numpy()
            y12, _ = S.horizon_label(tm[mm], evn[mm], hb)
            ev["per_date_12m_auc"][d] = {n: S.horizon_metrics(p[mm][:, hj], y12, test.w[mm].to_numpy(float))["roc_auc"]
                                         for n, p in preds.items() if not n.startswith("historical")}
        pick = chosen or "full (LightGBM hazard)"
        ev["subgroups_12m"] = subgroups(test, Xte, preds[pick][:, hj], tm, evn, hb)
        if fold in ("A", "B"):
            # first-sanction vs recurrent: pooled model vs a model fitted on each stratum
            ev["separate_strata"] = {}
            for s_name, s_val in (("first sanction", 0.0), ("previously sanctioned", 1.0)):
                ms = (Xtr.prior_sanctioned == s_val).to_numpy()
                sep = Model(f"LightGBM, {s_name} only", "lgbm", NO_HISTORY if s_val == 0 else FULL, True)
                sep._nd = m._nd[ms].reset_index(drop=True)
                sep.fit(Xtr[ms].reset_index(drop=True), time_tr[ms], ev_tr[ms], df.w[tr].to_numpy(float)[ms], cutoff,
                        df.t[tr].reset_index(drop=True)[ms].reset_index(drop=True))
                mt = (Xte.prior_sanctioned == s_val).to_numpy()
                y12, _ = S.horizon_label(tm[mt], evn[mt], 12)
                wt = test.w[mt].to_numpy(float)
                ev["separate_strata"][s_name] = {
                    "pooled": S.horizon_metrics(preds["full (LightGBM hazard)"][mt][:, 2], y12, wt)["roc_auc"],
                    "separate": S.horizon_metrics(sep.predict(Xte[mt].reset_index(drop=True))[:, 2], y12, wt)["roc_auc"],
                    "test_rows": int(mt.sum()), "test_events_12m": int(y12.sum())}
        res["folds"][fold] = strip(ev)
        print(f"fold {fold} done ({time.time() - t0:.0f}s)", flush=True)
        if fold == "B":
            cand = [n for n, _, _, _, _ in SPECS if not n.startswith("historical")]
            score = {n: np.mean([res["folds"][f]["models"][n]["by_h"][12]["pr_auc"] for f in ("A", "B")])
                     + np.mean([res["folds"][f]["models"][n]["by_h"][12]["roc_auc"] for f in ("A", "B")])
                     - np.mean([res["folds"][f]["models"][n]["integrated_brier"] for f in ("A", "B")]) * 10
                     for n in cand}
            chosen = max(score, key=score.get)
            res["selection"] = {"rule": "max over folds A and B of mean 12-month PR-AUC + mean 12-month ROC-AUC - 10 x mean integrated Brier",
                                "scores": score, "chosen": chosen}
            (OUT / "selection.json").write_text(json.dumps(res["selection"], indent=1), encoding="utf-8")
            print("chosen:", chosen, flush=True)
    fin = res["folds"]["final"]
    m12 = fin["models"][chosen]["by_h"][12]
    diff = fin["bootstrap_12m"][chosen]["roc_auc_minus_size"]
    checks = {"auc": bool(m12["roc_auc"] >= GATE["auc_min"]), "beats_size": bool(diff[0] > 0),
              "citl": bool(GATE["citl"][0] <= m12["calibration_in_the_large"] <= GATE["citl"][1]),
              "slope": bool(GATE["slope"][0] <= m12.get("calibration_slope", 0) <= GATE["slope"][1])}
    res["gate_result"] = {"model": chosen, "checks": checks, "passed": all(checks.values())}
    print("gate:", res["gate_result"], flush=True)
    res["seconds"] = round(time.time() - t0)
    (OUT / "model_report.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("saved", OUT / "model_report.json")
    if a.score:
        import score as SC
        SC.fit_and_score(df, X_all, chosen, res)


if __name__ == "__main__":
    main()
