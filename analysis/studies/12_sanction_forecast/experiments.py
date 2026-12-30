# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Controlled revalidation of the sanction forecast: one correction at a time (docs/forecast/F6, F7).

Target: a company named as liable in an AMCU bid-rigging decision within h months of the prediction date.

  E0   original sample (future-informed, w_old)      decision-date availability   LightGBM (run-3 spec)
  E1   point-in-time sample (w_pit)                   decision-date availability   LightGBM
  E2   original sample                                publication-aware            LightGBM
  E3   point-in-time sample                           publication-aware            LightGBM
  E3x  E3 without 2022 training dates (sensitivity, not a selection)
  E4   point-in-time sample                           publication-aware            Cox, stronger ridge (run-2 A/B choice)
  E5a  E3 + baseline hazard from a FORECAST of AMCU intensity (method chosen on development cutoffs only)
  E5b  E3 + rolling same-quarter recalibration (instead of matching the last two quarters)
  E5o  E3 + baseline from REALIZED intensity: a diagnostic upper bound, never a forecast
  size the size-only logistic hazard on E3 data (reference)

Same for every experiment: evaluation population = point-in-time sample rows with weights w_pit (representative
of production eligibility); test outcomes = decision dated in the window AND listed in a register snapshot by
28 Sep 2026; windows end by 31 Jul 2026 (96% of a month's findings are listed within 60 days). The LightGBM
specification, hyperparameters and early-stopping rule are run 3's, unchanged; nothing is selected on the 2025
fold. Folds: A and B (development), final (2025, re-evaluated holdout), fresh (overlaps final; see F4).

    py -3.12 analysis/studies/12_sanction_forecast/experiments.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import json  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

import fit_models as F  # noqa: E402
import intensity as I  # noqa: E402
import panel_pit as PP  # noqa: E402
import survival as S  # noqa: E402

warnings.filterwarnings("ignore")
OUT = GOLD / "forecast"
ADMIN_END = pd.Timestamp("2026-07-31")
INFO_TEST = pd.Timestamp("2026-09-28")
FOLDS = [("A", "2023-01-01", ["2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01"], (3, 6, 12, 24), "development"),
         ("B", "2024-01-01", ["2024-01-01", "2024-04-01", "2024-07-01"], (3, 6, 12, 24), "development"),
         ("final", "2025-01-01", ["2025-01-01", "2025-04-01", "2025-07-01"], (3, 6, 12), "re-evaluated holdout"),
         ("fresh", "2025-10-01", ["2025-10-01", "2026-01-01"], (3, 6), "overlaps final")]
DEV_CUTOFFS = ["2022-07-01", "2022-10-01", "2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01", "2024-01-01"]
ALL_CUTOFFS = DEV_CUTOFFS + ["2024-04-01", "2024-07-01", "2024-10-01", "2025-01-01", "2025-04-01", "2025-07-01",
                             "2025-10-01", "2026-01-01", "2026-04-01"]
BOOT = 100
HIST = ("prior_decisions", "days_since_decision", "cobidders_sanctioned")


def view(df: pd.DataFrame, avail: str) -> pd.DataFrame:
    x = df.copy()
    for c in HIST:
        x[c] = x[f"{c}_{avail}"]
    return x


def labels(df, cutoff, info, avail):
    """Time and event as known at `info`: decision dated before the end AND (publication-aware) listed by `info`."""
    end = min(pd.Timestamp(cutoff), ADMIN_END)
    follow = np.minimum(S.months_between(df.t, pd.Series(end, index=df.index)), 24)
    ev_t = S.months_between(df.t, df.next_dd)
    ok = df.next_dd.notna() & (df.next_dd < end)
    if avail == "pub":
        ok &= df.next_seen.notna() & (df.next_seen <= info)
    event = ok.to_numpy() & (ev_t <= 24)
    return np.where(event, ev_t, np.maximum(follow, 0)), event.astype(int)


def baseline_table(t, time, event, w):
    """Weighted empirical interval hazard per (prediction date, interval) on the training person-periods."""
    idx, k, y = S.expand(time, event)
    d = pd.DataFrame({"t": t.to_numpy()[idx], "k": k, "y": y, "w": w[idx]})
    g = d.groupby(["t", "k"]).apply(lambda x: np.average(x.y, weights=x.w))
    return g


class OffsetLGBM:
    """Run 3's LightGBM discrete-time hazard, with log baseline hazard as a fixed offset (init score)."""

    def __init__(self, rounds, levels):
        self.rounds, self.levels = rounds, levels

    def fit(self, X, t, time, event, w, base):
        import lightgbm as lgb
        Z = F.tree_matrix(X, F.FULL, self.levels)
        idx, k, y = S.expand(time, event)
        h0 = base.reindex(pd.MultiIndex.from_arrays([t.to_numpy()[idx], k])).to_numpy()
        off = np.log(np.clip(h0, 1e-5, 0.5) / (1 - np.clip(h0, 1e-5, 0.5)))
        p = dict(S.DiscreteHazard("lgbm").params, n_estimators=self.rounds)
        self.m = lgb.LGBMClassifier(**p).fit(np.column_stack([Z[idx], k]), y, sample_weight=w[idx], init_score=off)
        return self

    def predict(self, X, h0):
        """h0: (n, 4) baseline interval hazards for these rows."""
        Z = F.tree_matrix(X, F.FULL, self.levels)
        hz = np.empty((len(Z), 4))
        for k in range(4):
            raw = self.m.predict(np.column_stack([Z, np.full(len(Z), k)]), raw_score=True)
            off = np.log(np.clip(h0[:, k], 1e-6, 0.5) / (1 - np.clip(h0[:, k], 1e-6, 0.5)))
            hz[:, k] = 1 / (1 + np.exp(-(raw + off)))
        return S.cumulative(hz)


def interval_lambda(ts, lam: pd.Series) -> np.ndarray:
    """Sum of the monthly rate over each interval's calendar months, for each prediction date (computed once per
    distinct date, then mapped back to rows)."""
    ts = pd.to_datetime(pd.Series(ts)).reset_index(drop=True)
    per = {}
    for t in ts.unique():
        row = []
        for a, b in S.INTERVALS:
            v = lam.reindex(I.window_months(pd.Timestamp(t), a, b))
            row.append(v.sum() if v.notna().all() else np.nan)
        per[pd.Timestamp(t)] = row
    return np.array([per[pd.Timestamp(t)] for t in ts], float)


def evaluate(Fp, test, horizons, rng_seed=7):
    time, ev = labels(test, ADMIN_END, INFO_TEST, "pub")
    w = test.w_pit.to_numpy(float)
    cl = F.clusters_for(test, time, ev)
    res = {}
    for h in horizons:
        y, known = S.horizon_label(time, ev, h)
        if not known.all():
            res[h] = {"note": "outcomes not mature for every row"}
            continue
        j = S.HORIZONS.index(h)
        m = S.horizon_metrics(Fp[:, j], y, w)
        p = Fp[:, j]
        auc_b = S.cluster_bootstrap(lambda ww: roc_auc_score(y, p, sample_weight=ww), cl, w, BOOT, rng_seed)
        citl_b = S.cluster_bootstrap(lambda ww: np.average(p, weights=ww) / max(np.average(y, weights=ww), 1e-12), cl, w, BOOT, rng_seed)
        m["roc_auc_ci"] = [float(np.percentile(auc_b, 2.5)), float(np.percentile(auc_b, 97.5))]
        m["citl_ci"] = [float(np.percentile(citl_b, 2.5)), float(np.percentile(citl_b, 97.5))]
        by_date = {}
        for d in sorted(test.t.unique()):
            mm = (test.t == d).to_numpy()
            by_date[str(pd.Timestamp(d).date())] = float(np.average(p[mm], weights=w[mm]) / max(np.average(y[mm], weights=w[mm]), 1e-12))
        m["citl_by_date"] = by_date
        res[h] = m
    tt = np.minimum(time, max(horizons))
    res["c_index"] = S.cindex(tt, ev * (time <= max(horizons)), Fp[:, S.HORIZONS.index(min(12, max(horizons)))], w)
    res["eval_rows"], res["eval_weighted"], res["clusters"] = int(len(test)), float(w.sum()), int(len(np.unique(cl)))
    return res


def recal_rows(Fm: np.ndarray, fac: np.ndarray) -> np.ndarray:
    """S.recalibrate with one odds factor per row; keeps every curve monotone."""
    Fm = np.clip(Fm, 1e-9, 1 - 1e-9)
    Sv = 1 - Fm
    hz = 1 - Sv / np.column_stack([np.ones(len(Fm)), Sv[:, :-1]])
    odds = hz / (1 - hz) * fac[:, None]
    return S.cumulative(odds / (1 + odds))


def same_quarter_factor(m, X, t, time, event, w, cutoff):
    """Per calendar quarter: odds factor matching the 3-month rate of the latest training date in that quarter."""
    raw = m.predict(X, recal=False)[:, 0]
    y3 = ((event == 1) & (time <= 3)).astype(float)
    ok = (t <= pd.Timestamp(cutoff) - pd.DateOffset(months=3)).to_numpy()
    fac = {}
    for q in range(1, 5):
        cand = sorted({d for d in t[ok] if pd.Timestamp(d).quarter == q})
        if not cand:
            continue
        mm = (t == cand[-1]).to_numpy()
        po, ph = np.average(y3[mm], weights=w[mm]), np.average(raw[mm], weights=w[mm])
        fac[q] = float((po / (1 - po)) / (ph / (1 - ph))) if 0 < po < 1 and 0 < ph < 1 else 1.0
    return fac


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", choices=["sample", "full"], default="sample",
                    help="evaluate on the weighted point-in-time sample, or on the full eligible population of each test date")
    ap.add_argument("--out", default=None,
                    help="result file name (default experiments.json / experiments_fullpop.json); a rerun names a new file "
                         "so historical results are never overwritten")
    a = ap.parse_args()
    out_name = a.out or ("experiments.json" if a.eval == "sample" else "experiments_fullpop.json")
    if a.out is None and (OUT / out_name).exists():
        raise SystemExit(f"{out_name} exists; pass --out <new name> (historical results are not overwritten)")
    t0 = time.time()
    meta = json.loads(sorted(OUT.glob("panel_pit_*.json"))[-1].read_text(encoding="utf-8"))
    df = PP.tidy(pd.read_parquet(OUT / meta["path"]))
    pit = pd.read_parquet(GOLD.parent / "silver" / "amcu_point_in_time.parquet")
    events = I.monthly_counts(pit)
    pop = df[df.w_pit > 0].groupby("t").w_pit.sum()
    exposure = pd.Series(pop.values, index=pd.PeriodIndex(pop.index, freq="M")).reindex(
        pd.period_range("2021-01", "2028-12", freq="M")).interpolate().ffill().bfill()

    # aggregate intensity forecasts, rolling origins; method chosen on development cutoffs only
    ieval = I.evaluate_methods(events, exposure, ALL_CUTOFFS)
    ieval.to_csv(OUT / "intensity_eval.csv", index=False)
    dev = ieval[ieval.cutoff.isin(DEV_CUTOFFS)]
    score = dev.groupby("method").log_ratio.apply(lambda s: float(np.abs(s).mean())).sort_values()
    chosen_method = score.index[0]
    res = {"panel": meta["path"], "admin_end": str(ADMIN_END.date()), "info_test": str(INFO_TEST.date()),
           "intensity": {"dev_mean_abs_log_ratio": score.to_dict(), "chosen": chosen_method,
                         "all_cutoffs_mean_abs_log_ratio": ieval.groupby("method").log_ratio.apply(lambda s: float(np.abs(s).mean())).to_dict()},
           "weighting_check": {}, "folds": {}}
    full_series = I.series_at(events, exposure, INFO_TEST)
    evalpop = PP.build_eval([d for f in FOLDS for d in f[2]]) if a.eval == "full" else None
    res["evaluation_population"] = a.eval
    print("intensity method:", chosen_method, f"({time.time() - t0:.0f}s)", flush=True)

    # does the original weighting reproduce the population rate? 12-month event rate per date, both samples
    tt, ee = labels(df, ADMIN_END, INFO_TEST, "pub")
    y12 = ((ee == 1) & (tt <= 12)).astype(float)
    for d, g in df.assign(y=y12).groupby("t"):
        if pd.Timestamp(d) + pd.DateOffset(months=12) > ADMIN_END:
            continue
        a, b = g[g.w_old > 0], g[g.w_pit > 0]
        res["weighting_check"][str(pd.Timestamp(d).date())] = {"old_weighted_rate": float(np.average(a.y, weights=a.w_old)),
                                                               "pit_weighted_rate": float(np.average(b.y, weights=b.w_pit)),
                                                               "old_weighted_n": float(a.w_old.sum()), "pit_weighted_n": float(b.w_pit.sum())}

    for fold, cutoff, test_dates, horizons, role in FOLDS:
        c = pd.Timestamp(cutoff)
        test = (df[df.t.isin(pd.to_datetime(test_dates)) & (df.w_pit > 0)] if evalpop is None
                else evalpop[evalpop.t.isin(pd.to_datetime(test_dates))]).reset_index(drop=True)
        Xt = {a: F.features(view(test, a)) for a in ("dd", "pub")}
        fr = {"role": role, "experiments": {}}

        def train(popn, avail, excl2022=False):
            m = (df.t < c) & ((df.w_old if popn == "old" else df.w_pit) > 0)
            if excl2022:
                m &= df.t.dt.year != 2022
            tr = df[m].reset_index(drop=True)
            w = (tr.w_old if popn == "old" else tr.w_pit).to_numpy(float)
            tm, ev = labels(tr, c, c, avail)
            return tr, F.features(view(tr, avail)), tm, ev, w

        def fit(spec, popn, avail, excl2022=False):
            tr, X, tm, ev, w = train(popn, avail, excl2022)
            m = F.Model(*spec)
            inner = c - pd.DateOffset(months=12)
            m._nd = tr.next_dd.where(tr.next_seen < inner) if avail == "pub" else tr.next_dd
            m.fit(X, tm, ev, w, cutoff, tr.t)
            return m, tr, X, tm, ev, w

        lgb_spec = next(s for s in F.SPECS if s[0] == "full (LightGBM hazard)")
        cox_spec = next(s for s in F.SPECS if s[0] == "full (Cox, stronger ridge)")
        size_spec = next(s for s in F.SPECS if s[0] == "size only (logit hazard)")
        plan = {"E0": ("old", "dd"), "E1": ("pit", "dd"), "E2": ("old", "pub"), "E3": ("pit", "pub")}
        models, preds = {}, {}
        for name, (popn, avail) in plan.items():
            m, *_ = fit(lgb_spec, popn, avail)
            models[name] = m
            preds[name] = m.predict(Xt[avail])
            fr["experiments"][name] = {"train": f"{popn} sample, {avail} availability", "rounds": m.rounds, "recal": m.factor,
                                       **evaluate(preds[name], test, horizons)}
            print(f"  fold {fold}: {name} ({time.time() - t0:.0f}s)", flush=True)
        try:
            m3x, *_ = fit(lgb_spec, "pit", "pub", excl2022=True)
            fr["experiments"]["E3x"] = {"train": "E3 without 2022 dates", **evaluate(m3x.predict(Xt["pub"]), test, horizons)}
        except Exception as e:  # noqa: BLE001 - fold A: the early-stopping window is 2022 itself
            fr["experiments"]["E3x"] = {"train": "E3 without 2022 dates", "not_estimable": f"{type(e).__name__}: "
                                        "no 2022-free validation window for early stopping (only 2021 dates remain)"}
        m4, *_ = fit(cox_spec, "pit", "pub")
        fr["experiments"]["E4"] = {"train": "pit sample, pub, Cox stronger ridge", **evaluate(m4.predict(Xt["pub"]), test, horizons)}
        ms, *_ = fit(size_spec, "pit", "pub")
        preds["size"] = ms.predict(Xt["pub"])
        fr["experiments"]["size"] = {"train": "pit sample, pub, size only", **evaluate(preds["size"], test, horizons)}
        # E5b: same model as E3, same-quarter recalibration
        tr, X, tm, ev, w = train("pit", "pub")
        fac = same_quarter_factor(models["E3"], X, tr.t, tm, ev, w, cutoff)
        raw = models["E3"].predict(Xt["pub"], recal=False)
        f_by_row = np.array([fac.get(pd.Timestamp(d).quarter, models["E3"].factor) for d in test.t])
        Fb = recal_rows(raw, f_by_row)
        preds["E5b"] = Fb
        fr["experiments"]["E5b"] = {"train": "E3 + same-quarter recalibration", "factors": fac, **evaluate(Fb, test, horizons)}
        # E5a / E5o: offset model; baseline = beta_k x interval intensity (forecast, or realized as a diagnostic)
        base = baseline_table(tr.t, tm, ev, w)
        s_c = I.series_at(events, exposure, c)
        lam_known = pd.Series(s_c.rate.values, index=s_c.index)
        bt = base.rename("h0").reset_index()
        lam_tr = interval_lambda(bt.t.unique(), lam_known)
        lam_tr = pd.DataFrame(lam_tr, index=bt.t.unique())
        bt["lam"] = [lam_tr.loc[r.t, r.k] for r in bt.itertuples()]
        beta = bt.dropna().groupby("k").apply(lambda g: g.h0.sum() / g.lam.sum()).reindex(range(4)).ffill().bfill()
        om = OffsetLGBM(models["E3"].rounds, models["E3"].levels).fit(X, tr.t, tm, ev, w, base)
        future = [p for p in pd.period_range(s_c.index[-1] + 1, "2028-12", freq="M")]
        lam_fc = pd.concat([lam_known, pd.Series(I.forecast(s_c, future, chosen_method), index=pd.PeriodIndex(future))])
        lam_real = pd.Series(full_series.rate.values, index=full_series.index)
        for tag, lam in (("E5a", lam_fc), ("E5o", lam_real.combine_first(lam_fc))):
            h0 = interval_lambda(test.t, lam) * beta.to_numpy()[None, :]
            preds[tag] = om.predict(Xt["pub"], h0)
            fr["experiments"][tag] = {"train": ("E3 + forecast intensity offset (" + chosen_method + ")") if tag == "E5a"
                                      else "E3 + realized intensity offset (diagnostic only)", "beta": beta.to_dict(),
                                      **evaluate(preds[tag], test, horizons)}
        if a.eval == "full":
            keep = pd.DataFrame({"edrpou": test.edrpou, "t": test.t, "prior_pub": test.prior_decisions_pub.fillna(0),
                                 "bids_12m": test.bids_12m, "next_dd": test.next_dd, "next_seen": test.next_seen, "next_dk": test.next_dk})
            for tag, Fp in preds.items():
                for j, h in enumerate(S.HORIZONS):
                    keep[f"{tag}_p{h}"] = Fp[:, j]
            keep.to_parquet(OUT / f"exp_preds_{fold}.parquet", index=False)
        res["folds"][fold] = fr
        (OUT / out_name).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
        print(f"fold {fold} done ({time.time() - t0:.0f}s)", flush=True)
    res["seconds"] = round(time.time() - t0)
    (OUT / out_name).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("saved", OUT / out_name)


if __name__ == "__main__":
    main()
