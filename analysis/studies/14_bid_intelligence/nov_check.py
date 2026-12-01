# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""B1 v3 step 4: score November 2026 once with the frozen bundle (retrospective, secondary, never release evidence).

Builds point-in-time features for bids with deadlines 2026-11-01 to 2026-11-30 from the V20261130C bids table (history
public before each deadline), checks every bundle file against freeze_manifest.json (refuses if changed), scores the
final-price model on price quotations and the initial-submission model on auction procedures, and reports resolved
lots, unresolved lots, and the all-loss sensitivity with the B1 v3 gates applied. Writes
data/gold/bid/experiments/<run>_november_retrospective/ once. Never writes current.json.

    py -3.12 analysis/run.py nov_check --run <frozen v3 run>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ["BID_DATASET_VERSION"] = "V20261130C"
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
import bid_eval as V  # noqa: E402
import build_bid_dataset_v2 as B  # noqa: E402
import fit_validate as FV  # noqa: E402
from lib.bidintel import features as F  # noqa: E402
from lib.bidintel import model as M  # noqa: E402

START, END = "2026-11-01", "2026-12-01"
NOV_TABLE = "PROZORRO.DEV.MC_BIDV2_PIT_NOV2026_V20261130C"
BIDS_C = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130C"   # explicit history source
SCOPE = {"final": lambda d: d["method"] == "priceQuotation", "initial": lambda d: d["method"].isin(F.AUCTION_METHODS)}


def verify_freeze(run_dir: Path) -> dict:
    man = json.loads((run_dir / "freeze_manifest.json").read_text(encoding="utf-8"))
    for name, h in man["files_sha256"].items():
        if hashlib.sha256((run_dir / name).read_bytes()).hexdigest() != h:
            raise SystemExit(f"{name} changed after the freeze: the bundle is no longer the frozen one")
    return man


def main():
    import snowflake.connector
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    run_dir = FV.MODEL_ROOT / a.run
    man = verify_freeze(run_dir)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    table, sql = B.pit_sql("actual", START, END, NOV_TABLE)
    sql = sql.replace(B.BIDS, BIDS_C)
    assert BIDS_C in sql and "V20261130B" not in sql
    t0 = time.time(); cur.execute(sql); build = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1)}
    t0 = time.time(); cur.execute(f"SELECT {B.PIT_COLUMNS} FROM {NOV_TABLE}")
    df = cur.fetch_pandas_all(); pull = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(df)}
    con.close()
    df.columns = [c.lower() for c in df.columns]
    for c in ("tid", "lot_id", "bid_id", "edrpou", "buyer_id", "method", "cpv2", "region", "buyer_kind"):
        df[c] = df[c].astype(str)
    df["deadline"] = pd.to_datetime(df["deadline"])
    df["lot"] = pd.factorize(df["tid"] + "|" + df["lot_id"])[0]
    res, preds = {"window": [START, END], "freeze": {k: man[k] for k in ("run", "frozen_at_utc", "protocol_sha256", "git_commit")},
                  "build": build, "pull": pull}, []
    for stage in ("final", "initial"):
        primary, _ = M.load_run(run_dir, stage)
        col = F.price_column(stage)
        d = df[SCOPE[stage](df) & df[col].notna() & (df[col] > 0.05) & (df[col] <= 1.2)].copy()
        d["p"] = np.concatenate([M.predict(primary, d.iloc[i:i + 100_000]) for i in range(0, len(d), 100_000)]) if len(d) else []
        d["eval_cheapest"] = d[f"eval_cheapest_{stage}"]
        resolved = d[d["outcome_pending"] == 0]
        lots = d.groupby("lot")["outcome_pending"].max()
        base = primary["params"]["base_win"]
        r = {"scope": "price quotations" if stage == "final" else "auction procedures", "bids": int(len(d)),
             "lots": int(len(lots)), "unresolved_lots": int(lots.sum()), "resolved_lot_share": float(1 - lots.mean()) if len(lots) else None}
        if len(resolved) >= 1000:
            # as run on 2026-12-01 under B1 v3 (before v3.1): post-bid price position as the ranking comparator
            r["resolved"] = V.gates_v3(resolved, resolved["p"].to_numpy(), base, baseline_p=resolved["eval_cheapest"].to_numpy())
            allloss = d.assign(won=np.where(d["outcome_pending"] == 1, 0, d["won"]))
            r["all_loss_sensitivity"] = {k: v for k, v in V.gates_v3(allloss, allloss["p"].to_numpy(), base, reps=100,
                                                                     baseline_p=allloss["eval_cheapest"].to_numpy()).items()
                                         if k in ("ranking", "calibration", "overall")}
            o = r["resolved"]["overall"]
            FV.say(f"{stage} ({r['scope']}): {len(resolved):,} resolved bids, {r['unresolved_lots']:,} unresolved lots; "
                   f"auc {o['roc_auc']:.3f}, pred/obs {o['pred_to_obs']:.3f} {[round(x, 3) for x in r['resolved']['ci95']['pred_to_obs']]}, "
                   f"slope {o['cal_slope']:.3f}; v3 gates {r['resolved']['ranking']}/{r['resolved']['calibration']}; "
                   f"all-loss {r['all_loss_sensitivity']['ranking']}/{r['all_loss_sensitivity']['calibration']}")
        res[stage] = r
        preds.append(d[FV.OUT_IDS + ["won", "outcome_pending"]].assign(stage=stage, p=d["p"].astype(np.float32)))
    w = V.ExperimentWriter(FV.EXP_ROOT, f"{a.run}_november_retrospective")
    w.parquet("predictions.parquet", pd.concat(preds, ignore_index=True))
    w.finish({"model": "frozen B1 v3 bundle", "stage": "both", "protocol": "B1 v3 section 8 (retrospective, not release evidence)",
              "window": [START, END]}, res)
    FV.say(f"wrote {w.d}")


if __name__ == "__main__":
    main()
