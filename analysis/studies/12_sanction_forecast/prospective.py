# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Prospective forecasting workflow (F6): freshness check, point-in-time features, frozen model, immutable
snapshot, API files, and monitoring of matured windows.

    py -3.12 analysis/studies/12_sanction_forecast/prospective.py score      one snapshot at the latest supported date
    py -3.12 analysis/studies/12_sanction_forecast/prospective.py monitor    metrics for every matured window

Run monthly (first week of the month, after the live refresh). Snapshots are never overwritten:
data/gold/forecast/prospective/<prediction date>/ {scores.parquet, manifest.json}. The frozen configuration is
data/gold/forecast/frozen_config.json (chosen on development folds A and B under F6). The model is refit for each
prediction date using only findings listed before that date, with the frozen specification and rules.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from datetime import date  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import experiments as EX  # noqa: E402
import fit_models as F  # noqa: E402
import intensity as I  # noqa: E402
import panel_pit as PP  # noqa: E402
import score as SC  # noqa: E402
import survival as S  # noqa: E402

warnings.filterwarnings("ignore")
OUT = GOLD / "forecast"
SNAPS = OUT / "prospective"
LIVE = {"lb": "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED", "con": "PROZORRO.DEV.MC_BID_CONTACTS_LIVE",
        "off": "PROZORRO.DEV.MC_TENDER_OFFICERS_LIVE"}
MATURE_DAYS = 60
LOG: list[dict] = []


def connect():
    import snowflake.connector
    return snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "sanction forecast prospective (read-only)",
                                                           "STATEMENT_TIMEOUT_IN_SECONDS": 3600})


def q(cur, name, sql):
    t0 = time.time()
    cur.execute(sql)
    r = cur.fetchall()
    LOG.append({"query": name, "qid": cur.sfqid, "sec": round(time.time() - t0, 1)})
    return r


def freshness(cur) -> dict:
    r = dict(q(cur, "freshness", f"""SELECT 'bids', MAX(event_date)::DATE FROM {LIVE['lb']}
        UNION ALL SELECT 'contacts', MAX(l.event_date)::DATE FROM {LIVE['con']} c JOIN {LIVE['lb']} l ON l.tid = c.tid
        UNION ALL SELECT 'officers', MAX(l.event_date)::DATE FROM {LIVE['off']} o JOIN {LIVE['lb']} l ON l.tid = o.tid
        UNION ALL SELECT 'dasu', MAX(RAW_DATA:conclusion:datePublished::TIMESTAMP_TZ)::DATE FROM {PP.P.MON}"""))
    pit = json.loads((OUT / "amcu_point_in_time.json").read_text(encoding="utf-8"))
    r = {k: str(v) for k, v in r.items()}
    r["register_snapshot"] = pit["cadence"]["last_snapshot"]
    return r


def prediction_date(fr: dict) -> pd.Timestamp:
    m = min(pd.Timestamp(fr[k]) for k in ("bids", "contacts", "officers"))
    return m.to_period("M").to_timestamp()           # data run through m >= the day before the 1st of m's month


def freshness_state(fr: dict, pred: pd.Timestamp, today: pd.Timestamp) -> dict:
    age = (today - pred).days
    reg_age = (today - pd.Timestamp(fr["register_snapshot"])).days
    return {"prediction_date_age_days": age, "register_age_days": reg_age,
            "state": "current" if age <= 45 and reg_age <= 14 else "stale",
            "dasu_lag_days": (pred - pd.Timestamp(fr["dasu"])).days}


def fit_frozen(cfg: dict, pred: pd.Timestamp):
    """The frozen configuration, refit with everything observable before `pred` (and nothing after)."""
    meta = json.loads(sorted(OUT.glob("panel_pit_*.json"))[-1].read_text(encoding="utf-8"))
    df = PP.tidy(pd.read_parquet(OUT / meta["path"]))
    tr = df[(df.t < pred) & (df.w_pit > 0)].reset_index(drop=True)
    w = tr.w_pit.to_numpy(float)
    tm, ev = EX.labels(tr, pred, pred, "pub")
    X = F.features(EX.view(tr, "pub"))
    spec = next(s for s in F.SPECS if s[0] == cfg["spec"])
    m = F.Model(*spec)
    m._nd = tr.next_dd.where(tr.next_seen < pred - pd.DateOffset(months=12))
    m.fit(X, tm, ev, w, str(pred.date()), tr.t)
    info = {"panel": meta["path"], "train_rows": int(len(tr)), "train_events": int(ev.sum()), "rounds": m.rounds,
            "training_cutoff": str(pred.date())}
    if cfg["experiment"] == "E5b":
        fac = EX.same_quarter_factor(m, X, tr.t, tm, ev, w, str(pred.date()))
        f = fac.get(pred.quarter, m.factor)
        info["recalibration"] = {"method": "same quarter", "factor": f}
        return (lambda Xp, tp: S.recalibrate(m.predict(Xp, recal=False), f)), m, info, None
    if cfg["experiment"] == "E5a":
        pit = pd.read_parquet(GOLD.parent / "silver" / "amcu_point_in_time.parquet")
        events = I.monthly_counts(pit)
        pop = df[df.w_pit > 0].groupby("t").w_pit.sum()
        expo = pd.Series(pop.values, index=pd.PeriodIndex(pop.index, freq="M")).reindex(
            pd.period_range("2021-01", "2028-12", freq="M")).interpolate().ffill().bfill()
        base = EX.baseline_table(tr.t, tm, ev, w)
        s_c = I.series_at(events, expo, pred)
        lam_known = pd.Series(s_c.rate.values, index=s_c.index)
        bt = base.rename("h0").reset_index()
        lt = pd.DataFrame(EX.interval_lambda(bt.t.unique(), lam_known), index=bt.t.unique())
        bt["lam"] = [lt.loc[r.t, r.k] for r in bt.itertuples()]
        beta = bt.dropna().groupby("k").apply(lambda g: g.h0.sum() / g.lam.sum()).reindex(range(4)).ffill().bfill()
        om = EX.OffsetLGBM(m.rounds, m.levels).fit(X, tr.t, tm, ev, w, base)
        fut = list(pd.period_range(s_c.index[-1] + 1, "2028-12", freq="M"))
        lam = pd.concat([lam_known, pd.Series(I.forecast(s_c, fut, cfg["intensity_method"]), index=pd.PeriodIndex(fut))])
        h0 = EX.interval_lambda([pred], lam)[0] * beta.to_numpy()
        info["intensity"] = {"method": cfg["intensity_method"], "interval_baseline_hazard": h0.tolist(), "beta": beta.tolist()}
        return (lambda Xp, tp: om.predict(Xp, np.tile(h0, (len(Xp), 1)))), om, info, h0
    info["recalibration"] = {"method": "last two quarters", "factor": m.factor}
    return (lambda Xp, tp: m.predict(Xp)), m, info, None


def population(cur, pred: pd.Timestamp) -> pd.DataFrame:
    t0 = time.time()
    cur.execute(PP.panel_sql(origin=str(pred.date()), **LIVE))
    df = cur.fetch_pandas_all()
    LOG.append({"query": "population", "qid": cur.sfqid, "sec": round(time.time() - t0, 1), "rows": len(df)})
    df.columns = [c.lower() for c in df.columns]
    df["w_pit"], df["w_old"] = 1.0, 1.0
    df = PP.tidy(df)
    return df.drop(columns=["next_dd", "next_dk", "next_seen", "next_seen_src"])   # outcomes are not inputs


def commit_hash() -> dict:
    run = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, cwd=_Path(__file__).parents[3]).stdout.strip()
    return {"commit": run("rev-parse", "--short", "HEAD"), "dirty": bool(run("status", "--porcelain", "analysis/studies/12_sanction_forecast"))}


def score(today: pd.Timestamp | None = None, snaps_dir: _Path | None = None, write_api: bool = True) -> dict:
    """One immutable snapshot at the latest supported prediction date. `snaps_dir` / `write_api=False` are for
    manual tests: the snapshot goes to a scratch folder and the files the API reads are left alone."""
    import datetime as _dt
    generated_at = _dt.datetime.now().isoformat(timespec="seconds")
    today = today or pd.Timestamp(date.today())
    snaps_dir = snaps_dir or SNAPS
    cfg_text = (OUT / "frozen_config.json").read_text(encoding="utf-8")
    cfg = json.loads(cfg_text)
    conn = connect()
    cur = conn.cursor()
    fr = freshness(cur)
    pred = prediction_date(fr)
    snap = snaps_dir / str(pred.date())
    if (snap / "manifest.json").exists():
        conn.close()
        return {"status": "exists", "snapshot": str(snap), "note": "snapshots are immutable; nothing rewritten"}
    if snap.exists():                                    # a crashed run left a partial folder: keep it, start clean
        snap.rename(snap.with_name(f"{snap.name}_incomplete_{generated_at.replace(':', '')}"))
    predict, model, info, h0 = fit_frozen(cfg, pred)
    pop = population(cur, pred)
    conn.close()
    view = EX.view(pop, "pub")
    Xp = F.features(view)
    Fp = predict(Xp, pop.t)
    ends = {h: str((pred + pd.DateOffset(months=h)).date()) for h in S.HORIZONS}
    sc = pd.DataFrame({"edrpou": pop.edrpou, "name": pop.get("name"), "t": str(pred.date()),
                       **{f"p{h}": Fp[:, j] for j, h in enumerate(S.HORIZONS)},
                       "cpv2": pop.cpv2, "region": pop.region, "size_band": pop.bids_12m.map(SC._size_band)})
    sc["pct_all"] = sc.p12.rank(pct=True)
    sc["pct_industry"] = sc.groupby("cpv2").p12.rank(pct=True)
    sc["pct_size"] = sc.groupby("size_band").p12.rank(pct=True)
    sc["insufficient_data"] = (pop.bids_12m <= 1) & pop.reg.isna()
    for c in ("bids_12m", "wins_12m", "value_won_12m", "buyers_12m", "dasu_concluded", "dasu_violations"):
        sc[c] = pop[c].values
    sc["prior_decisions"] = pop.prior_decisions_pub.values
    sc["cobidders_sanctioned"] = pop.cobidders_sanctioned_pub.values
    # explanations (TreeSHAP on the 6-12 month hazard, log-odds) and completeness, as in score.py
    names = list(F.FULL) + F.CATS
    Z = F.tree_matrix(Xp, F.FULL, model.levels)
    booster = (model.m.m if hasattr(model.m, "m") else model.m).booster_
    contrib = booster.predict(np.column_stack([Z, np.full(len(Z), 2)]), pred_contrib=True)[:, : len(names)]
    sc["factors"] = [json.dumps([{"feature": names[j], "label": SC.FEATURE_LABELS.get(names[j], names[j]),
                                  "value": SC.shown(names[j], Z[i, j], Xp, i), "effect": "raises" if contrib[i, j] > 0 else "lowers",
                                  "log_odds": round(float(contrib[i, j]), 4)} for j in np.argsort(-np.abs(contrib[i]))[:6]],
                                ensure_ascii=False) for i in range(len(Z))]
    comp = {"registry match (age)": pop.reg.notna(), "contact details on bids": pop.contact_links.notna(),
            "tender officer named": pop.top_officer_win_share.notna(), "buyer region": pop.region.notna(),
            "priced competitive lots": pop.priced_12m.fillna(0) > 0}
    sc["completeness"] = [json.dumps({k: bool(v.iloc[i]) for k, v in comp.items()}) for i in range(len(pop))]
    for j in range(len(names)):
        sc[f"x_{j}"] = Z[:, j]
    snap.mkdir(parents=True, exist_ok=False)
    sc.to_parquet(snap / "scores.parquet", index=False)
    # drift: production inputs against the last training date (weighted)
    drift = weighted_drift(Xp, info["panel"])
    manifest = {"prediction_date": str(pred.date()), "generated_at": generated_at, "horizon_ends": ends, "built": str(today.date()),
                "config": cfg, "config_sha256": hashlib.sha256(cfg_text.encode()).hexdigest()[:16],
                "model_version": f"pf-{pred.date()}-{cfg['experiment']}", "source_cutoffs": fr,
                "model": info, "freshness": fr, "freshness_state": freshness_state(fr, pred, today),
                "population": int(len(sc)), "insufficient_data": int(sc.insufficient_data.sum()),
                "mean_probability": {str(h): float(sc[f"p{h}"].mean()) for h in S.HORIZONS},
                "drift_std_diff_vs_last_training_date": drift, "code": commit_hash(), "queries": LOG,
                "sha256": hashlib.sha256((snap / "scores.parquet").read_bytes()).hexdigest()[:16]}
    (snap / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    if write_api:
        api_files(sc, manifest, model, h0, cfg)
    return {"status": "written", "snapshot": str(snap), "population": len(sc), "prediction_date": str(pred.date())}


def weighted_drift(Xp: pd.DataFrame, panel_file: str) -> dict:
    """Standardized difference against the last training date, using the sample weights (the point-in-time sample
    over-represents busy companies by design, so unweighted statistics would show drift that is not there)."""
    ref_rows = PP.tidy(pd.read_parquet(OUT / panel_file)).query("t == t.max() and w_pit > 0")
    ref, w = F.features(EX.view(ref_rows, "pub")), ref_rows.w_pit.to_numpy(float)
    out = {}
    for c in ("log_bids_12m", "log_value_won_12m", "win_rate_12m", "log_cobidders_sanctioned", "age_years"):
        x = ref[c].to_numpy(float)
        ok = np.isfinite(x)
        mu = np.average(x[ok], weights=w[ok])
        sd = np.sqrt(np.average((x[ok] - mu) ** 2, weights=w[ok])) or 1.0
        out[c] = float((np.nanmean(Xp[c]) - mu) / sd)
    return out


def api_files(sc, manifest, model, h0, cfg):
    """forecast_status.json + scores + model JSON in the format the API reads (a new version; old files kept)."""
    v = f"pf-{manifest['prediction_date']}-{cfg['experiment']}"
    booster = (model.m.m if hasattr(model.m, "m") else model.m).booster_
    rv = json.loads((OUT / "revalidation.json").read_text(encoding="utf-8")) if (OUT / "revalidation.json").exists() else {}
    off = ([float(np.log(x / (1 - x))) for x in h0] if h0 is not None else None)
    mj = {"kind": "lgbm_hazard", "version": v, "features": list(F.FULL) + F.CATS + ["interval"],
          "factor": manifest["model"].get("recalibration", {}).get("factor", 1.0) if h0 is None else 1.0,
          "interval_offsets": off, "trees": [t["tree_structure"] for t in booster.dump_model()["tree_info"]]}
    (OUT / f"forecast_model_{v}.json").write_text(json.dumps(mj), encoding="utf-8")
    sc.to_parquet(OUT / f"forecast_scores_{v}.parquet", index=False)
    status = {"version": v, "built": manifest["built"], "model": f"{cfg['experiment']}: {cfg['description']}",
              "validated": True, "prediction_date": manifest["prediction_date"], "scores_file": f"forecast_scores_{v}.parquet",
              "model_file": f"forecast_model_{v}.json", "feature_names": list(F.FULL) + F.CATS,
              "baseline_rates": manifest["mean_probability"], "revalidation": rv,
              "freshness": manifest["freshness_state"], "data": manifest["freshness"],
              "uncertainty": rv.get("calibration_detail"),
              "meaning": ("The estimated probability that the Antimonopoly Committee names this company as liable in a "
                          "decision on anticompetitive concerted actions in tenders within the horizon, from public "
                          "records as of the prediction date. A finding can be appealed; it is not a fine, a court "
                          "judgment or a probability of corruption. A low value is not a clean record.")}
    prev = OUT / "forecast_status.json"
    if prev.exists():
        old = json.loads(prev.read_text(encoding="utf-8"))
        (OUT / f"forecast_status_{old.get('version', 'previous')}.json").write_text(json.dumps(old, indent=1, default=str), encoding="utf-8")
    prev.write_text(json.dumps(status, indent=1, default=str), encoding="utf-8")


def monitor(snaps_dir: _Path | None = None) -> dict:
    """Every snapshot window that has matured: discrimination and calibration against the register as it is now."""
    snaps_dir = snaps_dir or SNAPS
    pit = pd.read_parquet(GOLD.parent / "silver" / "amcu_point_in_time.parquet")
    last = pd.Timestamp(json.loads((OUT / "amcu_point_in_time.json").read_text(encoding="utf-8"))["cadence"]["last_snapshot"])
    first = pit[pit.first_seen <= last].groupby("code").apply(lambda g: g[["dd", "first_seen"]].to_dict("records"))
    out = {}
    for d in sorted(snaps_dir.glob("*/manifest.json")):
        man = json.loads(d.read_text(encoding="utf-8"))
        pred = pd.Timestamp(man["prediction_date"])
        sc = pd.read_parquet(d.parent / "scores.parquet")
        res = {}
        for h in S.HORIZONS:
            end = pred + pd.DateOffset(months=h)
            if end + pd.Timedelta(days=MATURE_DAYS) > last:
                res[h] = {"state": "not mature", "matures": str((end + pd.Timedelta(days=MATURE_DAYS)).date())}
                continue
            y = np.array([any(pred <= pd.Timestamp(r["dd"]) < end for r in first.get(c, [])) for c in sc.edrpou], float)
            res[h] = {"state": "evaluated", **{k: v for k, v in S.horizon_metrics(sc[f"p{h}"].to_numpy(), y, np.ones(len(y))).items()
                                               if k != "deciles"}}
        out[man["prediction_date"]] = res
    (snaps_dir / "monitoring.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["score", "monitor"])
    a = ap.parse_args()
    SNAPS.mkdir(parents=True, exist_ok=True)
    print(json.dumps(score() if a.action == "score" else monitor(), indent=1, default=str))


if __name__ == "__main__":
    main()
