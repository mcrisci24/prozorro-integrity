# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Diagnostic (F7 section 2): E3 and E5a trained on the FULL eligible population instead of the point-in-time sample.

Tests whether the sample's event deficit (its fixed 25% low-risk subsample holds too few events) explains part of
the calibration error. Same specification, labels, publication rule, evaluation rows and metrics as experiments.py.
This is not a selection under F6: the frozen configuration stays E5a on the sample; a new frozen version may adopt
full-population training only through the protocol. Folds A, B and final (fresh is skipped: it overlaps final and
needs the largest training set).

    py -3.12 analysis/studies/12_sanction_forecast/experiment_fulltrain.py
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

import experiments as EX  # noqa: E402
import fit_models as F  # noqa: E402
import intensity as I  # noqa: E402
import panel_pit as PP  # noqa: E402

warnings.filterwarnings("ignore")
OUT = GOLD / "forecast" / "experiments_fulltrain.json"
ORIGINS = [str(d.date()) for d in pd.date_range("2021-01-01", "2026-04-01", freq="QS")]


def main():
    t0 = time.time()
    full = PP.build_eval(ORIGINS)                 # every eligible company on every date (cached per date)
    pit = pd.read_parquet(GOLD.parent / "silver" / "amcu_point_in_time.parquet")
    events = I.monthly_counts(pit)
    n_by_t = full.groupby("t").size()
    exposure = pd.Series(n_by_t.values.astype(float), index=pd.PeriodIndex(n_by_t.index, freq="M")).reindex(
        pd.period_range("2021-01", "2028-12", freq="M")).interpolate().ffill().bfill()
    spec = next(s for s in F.SPECS if s[0] == "full (LightGBM hazard)")
    method = json.loads((GOLD / "forecast" / "frozen_config.json").read_text(encoding="utf-8"))["intensity_method"]
    res = {"rows": int(len(full)), "dates": len(ORIGINS), "intensity_method": method, "folds": {}}
    print(f"full population: {len(full)} rows ({time.time() - t0:.0f}s)", flush=True)
    for fold, cutoff, test_dates, horizons, role in EX.FOLDS[:3]:
        c = pd.Timestamp(cutoff)
        tr = full[full.t < c].reset_index(drop=True)
        w = np.ones(len(tr))
        tm, ev = EX.labels(tr, c, c, "pub")
        X = F.features(EX.view(tr, "pub"))
        m = F.Model(*spec)
        m._nd = tr.next_dd.where(tr.next_seen < c - pd.DateOffset(months=12))
        m.fit(X, tm, ev, w, cutoff, tr.t)
        test = full[full.t.isin(pd.to_datetime(test_dates))].reset_index(drop=True)
        Xt = F.features(EX.view(test, "pub"))
        fr = {"role": role, "train_rows": int(len(tr)), "train_events": int(ev.sum()), "rounds": m.rounds, "recal": m.factor,
              "E3F": EX.evaluate(m.predict(Xt), test, horizons)}
        # E5aF: the same offset construction as experiments.py, with full-population exposure
        base = EX.baseline_table(tr.t, tm, ev, w)
        s_c = I.series_at(events, exposure, c)
        lam_known = pd.Series(s_c.rate.values, index=s_c.index)
        bt = base.rename("h0").reset_index()
        lt = pd.DataFrame(EX.interval_lambda(bt.t.unique(), lam_known), index=bt.t.unique())
        bt["lam"] = [lt.loc[r.t, r.k] for r in bt.itertuples()]
        beta = bt.dropna().groupby("k").apply(lambda g: g.h0.sum() / g.lam.sum()).reindex(range(4)).ffill().bfill()
        om = EX.OffsetLGBM(m.rounds, m.levels).fit(X, tr.t, tm, ev, w, base)
        fut = list(pd.period_range(s_c.index[-1] + 1, "2028-12", freq="M"))
        lam = pd.concat([lam_known, pd.Series(I.forecast(s_c, fut, method), index=pd.PeriodIndex(fut))])
        h0 = EX.interval_lambda(test.t, lam) * beta.to_numpy()[None, :]
        fr["E5aF"] = EX.evaluate(om.predict(Xt, h0), test, horizons)
        res["folds"][fold] = fr
        OUT.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
        print(f"fold {fold} done ({time.time() - t0:.0f}s)", flush=True)
    print("saved", OUT)


if __name__ == "__main__":
    main()
