# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Evaluate the restored period (deadlines 2026-04-01 to 2026-10-31) with the shipped models and rules frozen.

After the cancelled-tender backfill (refresh_live --backfill-cancelled, coverage in docs/bid/B4_*), the dataset was
rebuilt as V20261130C. This scores that period with the exact bundles and calibrators named in
data/gold/bid/models/current.json: no refitting, no recalibration, the B1 v2 gate thresholds unchanged. It also scores
the same period from the pre-backfill sample (V20261130B) to show what the missing cancellations did.

    py -3.12 analysis/run.py eval_restored
Writes data/gold/bid/experiments/<run>_restored_2026Q2Q4/ (immutable) and prints a summary.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from lib.bidintel import model as M  # noqa: E402
import bid_eval as V  # noqa: E402
import fit_validate as FV  # noqa: E402

START, END = pd.Timestamp("2026-04-01"), pd.Timestamp("2026-11-01")
FV.BOOT = 100                    # lot-bootstrap replicates for this check (the validation run used 200)
SAMPLES = {"after backfill (V20261130C)": FV.GOLD / "bid" / "v2_V20261130C",
           "before backfill (V20261130B)": FV.GOLD / "bid" / "v2"}


def score(bundle, df, chunk=100_000):
    return np.concatenate([M.predict(bundle, df.iloc[i:i + chunk]) for i in range(0, len(df), chunk)])


def main():
    cur = json.loads((FV.MODEL_ROOT / "current.json").read_text(encoding="utf-8"))
    results, preds = {}, {}
    for stage, info in cur.items():
        primary, _ = M.load_run(FV.MODEL_ROOT / info["run"], stage)
        res = {}
        for label, root in SAMPLES.items():
            FV.DATA = root
            df, man = FV.load("actual")
            ok = FV.stage_ok(df, stage) & (df["deadline"] >= START) & (df["deadline"] < END)
            ev = df[ok]
            del df
            p = score(primary, ev)
            base = primary["params"]["base_win"]
            rep = FV.full_report(ev, ev, primary["params"], p, base, stage=stage)
            g = FV.gates(rep, 0.0, primary["name"])        # ranking vs M1 not re-run here: M1 is not shipped
            by_month = {mo: V.metrics(ev.loc[m, "won"], p[m.to_numpy()], base)
                        for mo, m in ((mo, ev["deadline"].dt.strftime("%Y-%m") == mo) for mo in sorted(ev["deadline"].dt.strftime("%Y-%m").unique()))
                        if m.sum() >= 200}
            res[label] = {"dataset": man.get("pit_table"), "sample_sha256": man.get("sample_sha256"), "rows": int(len(ev)),
                          "lots": int(ev["lot"].nunique()), "won_rate": float(ev["won"].mean()),
                          "lots_without_award": float(ev.groupby("lot")["won"].max().eq(0).mean()),
                          "overall": rep["overall"], "ci95": rep["ci95_lot_bootstrap"], "groups": rep.get("groups"),
                          "slices": {k: v for k, v in rep["slices"].items() if k.startswith("procedure ")},
                          "by_month": by_month, "gates_as_applied": {k: g[k] for k in ("ranking", "calibration", "unvalidated_procedures")},
                          "gate_detail": g}
            if label.startswith("after"):
                preds[stage] = ev[FV.OUT_IDS + ["won"]].assign(p=p.astype(np.float32), stage=stage)
            o = rep["overall"]
            FV.say(f"{stage} | {label}: {len(ev):,} bids, won {ev['won'].mean():.3f}, auc {o['roc_auc']:.3f}, "
                   f"pred/obs {o['pred_to_obs']:.3f}, slope {o['cal_slope']:.3f}; gates {g['ranking']}/{g['calibration']}")
        results[stage] = {"run": info["run"], "model": primary["name"], "calibration": primary["calibration"]["kind"],
                          "frozen": True, **res}
    run = next(iter(cur.values()))["run"]
    w = V.ExperimentWriter(FV.EXP_ROOT, f"{run}_restored_2026Q2Q4")
    for stage, d in preds.items():
        w.parquet(f"predictions_{stage}.parquet", d)
    w.finish({"model": "frozen shipped bundles", "stage": "both", "protocol": FV.PROTOCOL, "window": [str(START.date()), str(END.date())],
              "note": "restored period after the cancelled-tender backfill; models, calibrators and gate thresholds frozen"}, results)
    FV.say(f"wrote {w.d}")


if __name__ == "__main__":
    main()
