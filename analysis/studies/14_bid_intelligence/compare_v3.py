# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""B1 v3 steps 2-3: development comparison (frozen / recalibrated / refit) and freeze of the chosen bundle.

docs/bid/B1_validation_protocol_v3.md sections 3-4 and 7a. Data V20261130C; development training ends 2026-07-01,
development evaluation is deadlines 2026-07-01 to 2026-10-31; the chosen option is rebuilt with data through
2026-10-31 using only outcomes published before 2026-11-01 (late-label lists from availability_audit.py).
The bundle is written to data/gold/bid/models/<run>/ with freeze_manifest.json. This script never writes
data/gold/bid/models/current.json and the console keeps using the B1 v2 run (relative only); promotion is manual.

    py -3.12 analysis/run.py compare_v3
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ["BID_DATASET_VERSION"] = "V20261130C"
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import fit_validate as FV  # noqa: E402
import bid_eval as V  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import model as M  # noqa: E402

PROTOCOL = "B1 v3 (docs/bid/B1_validation_protocol_v3.md)"
PROTOCOL_FILE = HERE.parents[2] / "docs" / "bid" / "B1_validation_protocol_v3.md"
FROZEN_RUN = "bid_20261130_105559"
DATA = FV.GOLD / "bid" / "v2_V20261130C"
LATE = FV.GOLD / "bid" / "v3"
DEV_CUT, DEV_END, PROD_CUT = "2026-07-01", "2026-11-01", "2026-11-01"
TRAIN_START = {"final": "2022-01-01", "initial": "2025-01-01"}
RECAL_START = "2026-01-01"
ORDER = ["a:frozen", "b:frozen+platt", "b:frozen+isotonic", "c:refit+none", "c:refit+platt", "c:refit+isotonic"]
TIE = 0.002
FORBIDDEN = FV.MODEL_ROOT / "current.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def late_keys(cut: str) -> set:
    d = pd.read_parquet(LATE / f"late_labels_{cut}.parquet")
    return set(zip(d["tid"], d["lot_id"]))


def window(df, ok, start, end, late=frozenset()):
    m = ok & (df["deadline"] >= pd.Timestamp(start)) & (df["deadline"] < pd.Timestamp(end))
    if late:
        m &= ~pd.Series([k in late for k in zip(df["tid"].astype(str), df["lot_id"].astype(str))], index=df.index)
    return m


def capped(df, mask, lot_u):
    n = int(mask.sum())
    frac = min(1.0, FV.TRAIN_CAP / max(n, 1))
    return df[mask & (lot_u[df["lot"].to_numpy()] < frac)], {"rows_window": n, "rows_used": int((mask & (lot_u[df["lot"].to_numpy()] < frac)).sum()), "lot_fraction": frac}


def raw(bundle, df):
    return np.concatenate([M.predict(dict(bundle, calibration=None), df.iloc[i:i + 100_000]) for i in range(0, len(df), 100_000)])


def run_stage(stage, df, run_id, exp):
    FV.say(f"\n=== {stage}")
    ok = FV.stage_ok(df, stage)
    lot_u = np.random.default_rng(FV.SEED).random(int(df["lot"].max()) + 1)
    late_dev, late_prod = late_keys(DEV_CUT), late_keys(PROD_CUT)
    frozen, frozen_alts = M.load_run(FV.MODEL_ROOT / FROZEN_RUN, stage)
    ev = df[window(df, ok, DEV_CUT, DEV_END)]
    y = ev["won"].to_numpy().astype(int)
    out = {"windows": {"dev_train": [TRAIN_START[stage], DEV_CUT], "dev_eval": [DEV_CUT, DEV_END],
                       "recal_fit": [RECAL_START, DEV_CUT], "production": [TRAIN_START[stage], PROD_CUT]},
           "dev_eval_rows": int(len(ev)), "dev_eval_lots": int(ev["lot"].nunique())}
    # candidates on development evaluation
    p_frozen = raw(frozen, ev)
    recal_rows = df[window(df, ok, RECAL_START, DEV_CUT, late_dev)]
    r_frozen = raw(frozen, recal_rows)
    yr = recal_rows["won"].to_numpy().astype(int)
    cands = {"a:frozen": M.calibrate(frozen.get("calibration"), p_frozen)}
    maps_b = {k: FV.fit_cal(k, r_frozen, yr) for k in ("platt", "isotonic")}
    for k, c in maps_b.items():
        cands[f"b:frozen+{k}"] = M.calibrate(c, p_frozen)
    tr, info = capped(df, window(df, ok, TRAIN_START[stage], DEV_CUT, late_dev), lot_u)
    params = F.fit_params(tr, stage)
    b3, i3 = FV.fit_model("M3", tr, params, stage)
    cal3, calinfo = FV.inner_calibrators(tr, stage, models=("M3",))
    p_refit = FV.score(b3, i3, ev).astype(float)
    for k in ("none", "platt", "isotonic"):
        cands[f"c:refit+{k}"] = M.calibrate(cal3["M3"][k], p_refit)
    base = float(tr["won"].mean())
    table = {}
    for name in ORDER:
        p = np.clip(cands[name], 1e-6, 1 - 1e-6)
        m = V.metrics(y, p, base)
        table[name] = {k: m[k] for k in ("log_loss", "roc_auc", "pred_to_obs", "cal_slope", "cal_intercept", "brier_skill")}
    lo = min(v["log_loss"] for v in table.values())
    choice = next(n for n in ORDER if table[n]["log_loss"] <= lo + TIE)
    out.update(dev_train=info, recal_fit_rows=int(len(recal_rows)), refit_rounds=i3.get("rounds"), inner_calibration=calinfo,
               table=table, choice=choice, rule="lowest development log loss; within 0.002 the earlier in " + " < ".join(ORDER),
               late_labels_removed={"dev": len(late_dev), "production": len(late_prod)})
    FV.say(f"  dev eval {len(ev):,} bids; " + "; ".join(f"{n} {v['log_loss']:.4f}" for n, v in table.items()) + f" -> {choice}")
    exp.parquet(f"dev_predictions_{stage}.parquet",
                ev[FV.OUT_IDS + ["won"]].assign(**{n.replace(":", "_").replace("+", "_"): np.asarray(cands[n], np.float32) for n in ORDER}))

    # rebuild the chosen option with data through 2026-10-31, outcomes published before 2026-11-01
    kind = choice.split(":")[0]
    calk = choice.split("+")[1] if "+" in choice else None
    prod_mask = window(df, ok, TRAIN_START[stage], PROD_CUT, late_prod)
    trp, infop = capped(df, prod_mask, lot_u)
    paramsp = F.fit_params(trp, stage)
    if kind == "a":
        primary, alts = dict(frozen), {"models": {a["name"]: {k: v for k, v in a.items() if k != "calibration"} for a in frozen_alts},
                                       "calibrations": {}}
        for a in frozen_alts:
            alts["calibrations"].setdefault(a["name"], {})[a["calibration"]["kind"]] = a["calibration"]
    elif kind == "b":
        rows_b = df[window(df, ok, RECAL_START, PROD_CUT, late_prod)]
        yb = rows_b["won"].to_numpy().astype(int)
        primary = dict(frozen, calibration=FV.fit_cal(calk, raw(frozen, rows_b), yb))
        alts = {"models": {}, "calibrations": {}}
        for a in frozen_alts:
            if a["name"] not in alts["models"]:
                base_a = {k: v for k, v in a.items() if k != "calibration"}
                ra = raw(base_a, rows_b)
                alts["models"][a["name"]] = base_a
                alts["calibrations"][a["name"]] = {k: FV.fit_cal(k, ra, yb) for k in FV.CALS}
    else:
        fitted = {m: FV.fit_model(m, trp, paramsp, stage) for m in ("M3", "M2")}
        calp, _ = FV.inner_calibrators(trp, stage, models=("M3", "M2"))
        primary = dict(fitted["M3"][0], name="M3", calibration=calp["M3"][calk])
        alts = {"models": {m: fitted[m][0] for m in ("M2", "M3")}, "calibrations": {m: calp[m] for m in ("M2", "M3")}}
    support, sqid = FV.support_table(stage, TRAIN_START[stage], PROD_CUT)
    primary.update(support=support, price_bins=FV.fit_price_bins(trp, paramsp if kind == "c" else primary["params"], float(trp["won"].mean())),
                   gates={"ranking": False, "calibration": False, "recommendation": False},
                   status="frozen B1 v3 candidate; not released; console stays relative only",
                   run=run_id, stage=stage, protocol=PROTOCOL, option=choice, trained_window=[TRAIN_START[stage], PROD_CUT],
                   label_cutoff=PROD_CUT, support_qid=sqid, created=time.strftime("%Y-%m-%dT%H:%M:%S"))
    out.update(production_train=infop)
    return primary, alts, out


def refreeze_with_baseline(parent: str):
    """B1 v3.1 section 10: same model files (byte-identical), plus pre-bid M1 baselines fitted on the identical
    production training rows; new freeze manifest. Never touches current.json."""
    import shutil
    cur_hash = sha(FORBIDDEN) if FORBIDDEN.exists() else None
    src = FV.MODEL_ROOT / parent
    pman = json.loads((src / "freeze_manifest.json").read_text(encoding="utf-8"))
    for name, h in pman["files_sha256"].items():
        assert sha(src / name) == h, f"{name} changed after the freeze"
    run_id = f"{parent}_v31"
    out_dir = FV.MODEL_ROOT / run_id
    out_dir.mkdir(parents=True)
    files = {}
    for name in pman["files_sha256"]:
        shutil.copyfile(src / name, out_dir / name)
        files[name] = sha(out_dir / name)
        assert files[name] == pman["files_sha256"][name]
    FV.DATA = DATA
    df, manifest = FV.load("actual")
    df["tid"], df["lot_id"] = df["tid"].astype(str), df["lot_id"].astype(str)
    late_prod = late_keys(PROD_CUT)
    for stage in ("final", "initial"):
        ok = FV.stage_ok(df, stage)
        lot_u = np.random.default_rng(FV.SEED).random(int(df["lot"].max()) + 1)
        trp, info = capped(df, window(df, ok, TRAIN_START[stage], PROD_CUT, late_prod), lot_u)
        params = F.fit_params(trp, stage)
        primary = json.loads((out_dir / f"{stage}_primary.json").read_text(encoding="utf-8"))
        assert primary["params"] == json.loads(json.dumps(params, default=V._jsonable)), "production rows differ from the freeze"
        m1, _ = FV.fit_model("M1", trp, params, stage)
        m1.update(role="pre-bid price-only ranking baseline (B1 v3.1)", trained_rows=info)
        name = f"{stage}_baseline_M1.json"
        (out_dir / name).write_text(json.dumps(m1, default=V._jsonable), encoding="utf-8")
        files[name] = sha(out_dir / name)
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    freeze = {"run": run_id, "parent": parent, "frozen_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
              "protocol": "B1 v3.1 (docs/bid/B1_validation_protocol_v3.md section 10)", "protocol_sha256": sha(PROTOCOL_FILE),
              "git_commit": git, "data": pman["data"], "sample_sha256": pman["sample_sha256"], "label_cutoff": PROD_CUT,
              "files_sha256": files, "choices": pman["choices"],
              "reason": "ranking baseline replaced by pre-bid M1 after the November retrospective check; model files unchanged",
              "promotion": "none: current.json untouched; console stays relative only"}
    (out_dir / "freeze_manifest.json").write_text(json.dumps(freeze, indent=1), encoding="utf-8")
    assert (sha(FORBIDDEN) if FORBIDDEN.exists() else None) == cur_hash, "current.json changed: refusing"
    FV.say(json.dumps({k: freeze[k] for k in ("run", "frozen_at_utc", "protocol_sha256", "git_commit")}, indent=1))


def main():
    if "--refreeze-baseline" in sys.argv:
        return refreeze_with_baseline(sys.argv[sys.argv.index("--refreeze-baseline") + 1])
    cur_hash = sha(FORBIDDEN) if FORBIDDEN.exists() else None
    run_id = time.strftime("bid_v3_%Y%m%d_%H%M%S")
    FV.DATA = DATA
    df, manifest = FV.load("actual")
    df["tid"], df["lot_id"] = df["tid"].astype(str), df["lot_id"].astype(str)
    FV.say(f"run {run_id}: {len(df):,} rows, sample {manifest.get('sample_sha256')}, protocol sha {sha(PROTOCOL_FILE)[:16]}")
    exp = V.ExperimentWriter(FV.EXP_ROOT, f"{run_id}_development")
    out_dir = FV.MODEL_ROOT / run_id
    out_dir.mkdir(parents=True)
    results, files = {}, {}
    for stage in ("final", "initial"):
        primary, alts, res = run_stage(stage, df, run_id, exp)
        results[stage] = res
        for name, obj in ((f"{stage}_primary.json", primary), (f"{stage}_alternatives.json", alts)):
            (out_dir / name).write_text(json.dumps(obj, default=V._jsonable), encoding="utf-8")
            files[name] = sha(out_dir / name)
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    freeze = {"run": run_id, "frozen_at_utc": pd.Timestamp.now(tz="UTC").isoformat(), "protocol": PROTOCOL,
              "protocol_sha256": sha(PROTOCOL_FILE), "git_commit": git, "data": manifest.get("pit_table"),
              "sample_sha256": manifest.get("sample_sha256"), "label_cutoff": PROD_CUT, "files_sha256": files,
              "choices": {s: r["choice"] for s, r in results.items()},
              "promotion": "none: current.json untouched; console stays relative only"}
    (out_dir / "freeze_manifest.json").write_text(json.dumps(freeze, indent=1), encoding="utf-8")
    exp.json("freeze_manifest.json", freeze)
    exp.finish({"model": "B1 v3 development comparison", "stage": "both", "protocol": PROTOCOL, "frozen_run": run_id}, results)
    assert (sha(FORBIDDEN) if FORBIDDEN.exists() else None) == cur_hash, "current.json changed: refusing"
    FV.say(json.dumps({"run": run_id, "frozen_at_utc": freeze["frozen_at_utc"], "choices": freeze["choices"],
                       "current_json_unchanged": True}, indent=1))


if __name__ == "__main__":
    main()
