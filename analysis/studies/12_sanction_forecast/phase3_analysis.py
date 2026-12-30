# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Phase III analysis from SAVED outputs only (no refits, no warehouse): F9 sections 3-6.

Inputs: exp_preds_<fold>.parquet (full-population predictions of E0, E1, E2, E3, E5a, E5b, E5o, size, saved by
experiments.py --eval full), the cached full eligible population of every date (eval_population/), the v3 sample panel.

  M  consolidated metrics per fold x ranker x horizon: N, events, distinct decisions, AUC, PR-AUC, Brier, Brier skill,
     calibration intercept (log-odds shift that would match the observed count) and slope, predicted/observed,
     precision / recall / lift / decisions captured at 0.5-20% budgets (ranked within each prediction date);
     decision-clustered bootstrap intervals for AUC, PR-AUC and top-1% / top-5% precision and their differences
  B  operational baselines on the same rows and budgets: size, prior AMCU findings, rivals already named, shared
     contacts, a console tie count, value won, random. Official DASU indicators exist only inside audits: unavailable
  S  why the fixed low-risk sample under-represented events: realized sampling fraction (weighting), event z-scores
     by date, and the company-level test (ordinary variation vs selection)
  C  conditional enforcement scenarios: company risk from E5a, aggregate level from (a) the realized count (oracle),
     (b) historical low / typical / high / same-quarter shares known at the prediction date; three mappings
     (cumulative-hazard scaling, log-odds shift, proportional allocation); calibration given the scenario,
     coverage of the realized count by the low-high range. Research only: scenarios are not forecasts.

    py -3.12 analysis/studies/12_sanction_forecast/phase3_analysis.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import json  # noqa: E402
import warnings  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import brentq  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402

import experiments as EX  # noqa: E402
import fit_models as F  # noqa: E402
import panel_pit as PP  # noqa: E402
import survival as S  # noqa: E402

warnings.filterwarnings("ignore")
OUT = GOLD / "forecast"
BUDGETS = (0.005, 0.01, 0.02, 0.05, 0.10, 0.20)
BOOT = 200
MODELS = ("E5a", "E3", "E0", "size")
ALL_DATES = [str(d.date()) for d in pd.date_range("2021-01-01", "2026-04-01", freq="QS")]


def load_fold(fold: str, evalpop: pd.DataFrame) -> pd.DataFrame:
    p = pd.read_parquet(OUT / f"exp_preds_{fold}.parquet")
    ev = evalpop[["t", "edrpou", "cobidders_sanctioned_pub", "contact_links", "repeat_cobidders_12m", "cheapest_lost_12m",
                  "value_won_12m"]]
    return p.merge(ev, on=["t", "edrpou"], how="left", validate="one_to_one")


def rankers(d: pd.DataFrame, h: str) -> dict:
    """Scores per ranker for horizon h (higher = investigate first). Ties broken by size (bids) for the rules."""
    size = np.log1p(d.bids_12m.fillna(0).to_numpy())
    tb = size / (size.max() + 1)
    ties = ((d.contact_links.fillna(0) > 0).astype(int) + (d.repeat_cobidders_12m.fillna(0) > 0).astype(int)
            + (d.cobidders_sanctioned_pub.fillna(0) > 0).astype(int) + (d.cheapest_lost_12m.fillna(0) > 0).astype(int)).to_numpy()
    r = {m: d[f"{m}_p{h}"].to_numpy() for m in MODELS}
    r.update({"prior AMCU findings": (d.prior_pub.fillna(0) > 0).astype(float).to_numpy() * 10 + tb,
              "rivals already named": np.log1p(d.cobidders_sanctioned_pub.fillna(0).to_numpy()) * 10 + tb,
              "shared contact": (d.contact_links.fillna(0) > 0).astype(float).to_numpy() * 10 + tb,
              "console tie count": ties * 10 + tb,
              "value won": np.log1p(d.value_won_12m.fillna(0).clip(lower=0).to_numpy())})
    return r


def top_mask(score: np.ndarray, t: np.ndarray, frac: float) -> np.ndarray:
    """The top `frac` of companies by score within each prediction date."""
    m = np.zeros(len(score), bool)
    for d in np.unique(t):
        idx = np.flatnonzero(t == d)
        k = max(1, int(round(frac * len(idx))))
        m[idx[np.argsort(-score[idx], kind="mergesort")[:k]]] = True
    return m


def calib_intercept(p: np.ndarray, y: np.ndarray) -> float:
    """Log-odds shift a that makes the mean of sigmoid(logit p + a) equal the observed rate (CITL on the logit scale)."""
    lp = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))
    target = y.mean()
    return float(brentq(lambda a: (1 / (1 + np.exp(-(lp + a)))).mean() - target, -15, 15))


def metrics(d: pd.DataFrame, h: str, cl: np.ndarray, y: np.ndarray, rk: dict) -> dict:
    t = d.t.to_numpy()
    dk = d.next_dk.where(y == 1).to_numpy()
    n_dec = len(set(x for x in dk if isinstance(x, str)))
    out = {}
    tops = {b: {} for b in BUDGETS}
    for name, s in rk.items():
        m = {"auc": float(roc_auc_score(y, s)), "pr_auc": float(average_precision_score(y, s))}
        if name in MODELS:
            base = y.mean()
            brier = float(np.mean((s - y) ** 2))
            m.update(brier=brier, brier_skill=float(1 - brier / (base * (1 - base))), p_o=float(s.mean() / base),
                     intercept=calib_intercept(s, y))
            lp = np.log(np.clip(s, 1e-9, 1 - 1e-9) / (1 - np.clip(s, 1e-9, 1 - 1e-9)))
            m["slope"] = float(LogisticRegression(C=1e6, max_iter=2000).fit(lp[:, None], y).coef_[0, 0])
        for b in BUDGETS:
            tm = top_mask(s, t, b)
            tops[b][name] = tm
            hits = y[tm].sum()
            m[f"top{b * 100:g}%"] = {"flagged": int(tm.sum()), "hits": int(hits), "precision": float(hits / tm.sum()),
                                     "recall": float(hits / y.sum()), "lift": float((hits / tm.sum()) / y.mean()),
                                     "decisions_captured": float(len(set(x for x in dk[tm] if isinstance(x, str))) / max(n_dec, 1))}
        out[name] = m
    # decision-clustered bootstrap: AUC / PR-AUC of E5a and size, top-1% / top-5% precision differences
    u, inv = np.unique(cl, return_inverse=True)
    rng = np.random.default_rng(11)
    bs = {k: [] for k in ("auc_E5a", "auc_size", "auc_diff", "prauc_diff", "p1_diff_size", "p5_diff_size",
                          "p1_diff_prior", "p5_diff_prior", "p5_diff_rivals")}
    for _ in range(BOOT):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))[inv].astype(float)
        if (w * y).sum() == 0:
            continue
        a1 = roc_auc_score(y, rk["E5a"], sample_weight=w)
        a0 = roc_auc_score(y, rk["size"], sample_weight=w)
        bs["auc_E5a"].append(a1); bs["auc_size"].append(a0); bs["auc_diff"].append(a1 - a0)
        bs["prauc_diff"].append(average_precision_score(y, rk["E5a"], sample_weight=w) - average_precision_score(y, rk["size"], sample_weight=w))
        prec = lambda b, nm: (w * y * tops[b][nm]).sum() / max((w * tops[b][nm]).sum(), 1e-9)
        bs["p1_diff_size"].append(prec(0.01, "E5a") - prec(0.01, "size"))
        bs["p5_diff_size"].append(prec(0.05, "E5a") - prec(0.05, "size"))
        bs["p1_diff_prior"].append(prec(0.01, "E5a") - prec(0.01, "prior AMCU findings"))
        bs["p5_diff_prior"].append(prec(0.05, "E5a") - prec(0.05, "prior AMCU findings"))
        bs["p5_diff_rivals"].append(prec(0.05, "E5a") - prec(0.05, "rivals already named"))
    ci = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in bs.items() if v}
    return {"n": int(len(y)), "events": int(y.sum()), "distinct_decisions": n_dec, "base_rate": float(y.mean()),
            "rankers": out, "bootstrap_95": ci, "random": {"precision": float(y.mean()), "lift": 1.0}}


def sampling_check(full: pd.DataFrame, panel: pd.DataFrame) -> dict:
    rows, comp = [], []
    tm, ev = EX.labels(full, EX.ADMIN_END, EX.INFO_TEST, "pub")
    full = full.assign(y=((ev == 1) & (tm <= 12)).astype(int))
    samp = panel[(panel.w_pit > 0) & (panel.stratum == "L")][["t", "edrpou"]].assign(insample=1)
    f = full[full.stratum == "L"].merge(samp, on=["t", "edrpou"], how="left").fillna({"insample": 0})
    for d, g in f.groupby("t"):
        if pd.Timestamp(d) + pd.DateOffset(months=12) > EX.ADMIN_END:
            continue
        frac = g.insample.mean()
        e_all, e_s = int(g.y.sum()), int(g.y[g.insample == 1].sum())
        z = (e_s - frac * e_all) / np.sqrt(max(e_all * frac * (1 - frac), 1e-9))
        rows.append({"t": str(pd.Timestamp(d).date()), "L_rows": int(len(g)), "sampled_fraction": float(frac),
                     "L_events": e_all, "sampled_events": e_s, "expected_sampled": float(frac * e_all), "z": float(z)})
    c = f.groupby("edrpou").agg(insample=("insample", "max"), any_event=("y", "max"))
    ev_c, ne_c = c[c.any_event == 1], c[c.any_event == 0]
    p_all = c.insample.mean()
    k, n = int(ev_c.insample.sum()), int(len(ev_c))
    z_c = (k - n * p_all) / np.sqrt(n * p_all * (1 - p_all))
    fop = c.index.str.len() == 10
    comp = {"companies_L": int(len(c)), "sampled_fraction_all": float(p_all),
            "event_companies": n, "event_companies_sampled": k, "fraction_among_event_companies": float(k / max(n, 1)),
            "fraction_among_non_event": float(ne_c.insample.mean()), "z_company_level": float(z_c),
            "fraction_sole_traders": float(c.insample[fop].mean()), "fraction_legal_entities": float(c.insample[~fop].mean())}
    zs = np.array([r["z"] for r in rows])
    return {"by_date": rows, "company_level": comp, "mean_z_by_date": float(zs.mean()),
            "share_dates_below_expected": float((zs < 0).mean())}


def hist_shares(full: pd.DataFrame) -> pd.DataFrame:
    """Share of eligible companies named within h months, per origin, with the date that share became known."""
    tm, ev = EX.labels(full, EX.ADMIN_END, EX.INFO_TEST, "pub")
    rows = []
    for d, idx in full.groupby("t").indices.items():
        for h in S.HORIZONS:
            end = pd.Timestamp(d) + pd.DateOffset(months=h)
            if end > EX.ADMIN_END:
                continue
            y = (ev[idx] == 1) & (tm[idx] <= h)
            rows.append({"t": pd.Timestamp(d), "h": h, "share": float(y.mean()), "known_from": end + pd.Timedelta(days=60)})
    return pd.DataFrame(rows)


def scale_hazard(Fm: np.ndarray, targets: np.ndarray, mapping: str) -> np.ndarray:
    """Rescale one date's cumulative curves (n, 4) so the mean at each interval end hits `targets` (monotone)."""
    Fm = np.clip(Fm, 1e-9, 1 - 1e-9)
    tg = np.maximum.accumulate(np.clip(targets, 1e-6, 0.95))
    if mapping == "proportional allocation":
        out = np.column_stack([np.clip(Fm[:, j] * tg[j] / Fm[:, j].mean(), 0, 0.999) for j in range(4)])
        return np.maximum.accumulate(out, axis=1)
    if mapping == "log-odds shift":
        out = []
        for j in range(4):
            lp = np.log(Fm[:, j] / (1 - Fm[:, j]))
            a = brentq(lambda a: (1 / (1 + np.exp(-(lp + a)))).mean() - tg[j], -20, 20)
            out.append(1 / (1 + np.exp(-(lp + a))))
        return np.maximum.accumulate(np.column_stack(out), axis=1)
    # cumulative-hazard scaling, interval by interval (proportional hazards; monotone by construction)
    H = -np.log(1 - Fm)
    Hint = np.diff(np.column_stack([np.zeros(len(H)), H]), axis=1)
    Hc = np.zeros(len(H))
    out = np.zeros_like(Fm)
    for j in range(4):
        def mean_f(c, j=j):
            return (1 - np.exp(-(Hc + c * Hint[:, j]))).mean() - tg[j]
        c = brentq(mean_f, 0, 1e4) if mean_f(0) < 0 else 0.0
        Hc = Hc + c * Hint[:, j]
        out[:, j] = 1 - np.exp(-Hc)
    return out


def conditional(d: pd.DataFrame, shares: pd.DataFrame, horizons, y_by_h: dict) -> dict:
    """Probabilities conditional on an enforcement level, per prediction date; calibration given that level."""
    Fm_all = np.column_stack([d[f"E5a_p{h}"] for h in S.HORIZONS])
    t = d.t.to_numpy()
    res = {}
    for scen in ("oracle (realized)", "low (p10)", "typical (median)", "high (p90)", "same quarter (median)"):
        for mapping in ("cumulative-hazard scaling", "log-odds shift", "proportional allocation"):
            if scen != "oracle (realized)" and mapping != "cumulative-hazard scaling":
                continue
            P = np.zeros_like(Fm_all)
            cover = []
            for dd in np.unique(t):
                m = t == dd
                tg = np.zeros(4)
                for j, h in enumerate(S.HORIZONS):
                    if scen == "oracle (realized)":
                        tg[j] = y_by_h[h][m].mean() if h in y_by_h else np.nan
                        continue
                    known = shares[(shares.h == h) & (shares.known_from <= pd.Timestamp(dd))]
                    if scen.startswith("same quarter"):
                        known = known[known.t.dt.quarter == pd.Timestamp(dd).quarter]
                    if len(known) == 0:
                        tg[j] = np.nan
                        continue
                    q = {"low (p10)": 10, "typical (median)": 50, "high (p90)": 90, "same quarter (median)": 50}[scen]
                    tg[j] = np.percentile(known.share, q)
                    if scen == "typical (median)" and h in y_by_h:
                        lo, hi = np.percentile(known.share, 10), np.percentile(known.share, 90)
                        cover.append(bool(lo <= y_by_h[h][m].mean() <= hi))
                # horizons without a target keep the model's own shape relative to the last available target
                for j in range(4):
                    if not np.isfinite(tg[j]):
                        tg[j] = tg[j - 1] * Fm_all[m, j].mean() / Fm_all[m, j - 1].mean() if j else Fm_all[m, 0].mean()
                P[m] = scale_hazard(Fm_all[m], tg, mapping)
            r = {}
            for h in horizons:
                j = S.HORIZONS.index(h)
                y = y_by_h[h]
                p = P[:, j]
                lp = np.log(np.clip(p, 1e-9, 1 - 1e-9) / (1 - np.clip(p, 1e-9, 1 - 1e-9)))
                base = y.mean()
                b = S.wquantile_bins(p, np.ones(len(p)))
                r[str(h)] = {"p_o": float(p.mean() / base),
                             "slope": float(LogisticRegression(C=1e6, max_iter=2000).fit(lp[:, None], y).coef_[0, 0]),
                             "brier_skill": float(1 - np.mean((p - y) ** 2) / (base * (1 - base))),
                             "top_decile_p_o": float(p[b == 9].mean() / max(y[b == 9].mean(), 1e-12)),
                             "bottom_half_p_o": float(p[b <= 4].mean() / max(y[b <= 4].mean(), 1e-12))}
            if cover:
                r["realized_within_p10_p90"] = float(np.mean(cover))
            res[f"{scen} | {mapping}"] = r
    return res


def main():
    full = PP.build_eval(ALL_DATES)
    panel = PP.tidy(pd.read_parquet(OUT / "panel_pit_c3be4beec2.parquet"))
    shares = hist_shares(full)
    res = {"inputs": "exp_preds_*.parquet, eval_population cache, panel_pit_c3be4beec2", "folds": {}}
    res["sampling"] = sampling_check(full, panel)
    print("sampling check done", flush=True)
    for fold, cutoff, test_dates, horizons, role in EX.FOLDS:
        d = load_fold(fold, full)
        tm, ev = EX.labels(d, EX.ADMIN_END, EX.INFO_TEST, "pub")
        cl = F.clusters_for(d, tm, ev)
        fr = {"role": role, "horizons": {}}
        y_by_h = {}
        for h in horizons:
            y = ((ev == 1) & (tm <= h)).astype(int)
            y_by_h[h] = y
            fr["horizons"][str(h)] = metrics(d, str(h), cl, y, rankers(d, str(h)))
        fr["conditional"] = conditional(d, shares, horizons, y_by_h)
        res["folds"][fold] = fr
        (OUT / "phase3_metrics.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
        print(f"fold {fold} done", flush=True)
    print("saved", OUT / "phase3_metrics.json")


if __name__ == "__main__":
    main()
