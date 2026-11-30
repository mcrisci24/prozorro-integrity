# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Render a validation run's results as Markdown tables, straight from its experiment files (no hand-copied numbers).

    py -3.12 analysis/run.py report_b2                  the run named in data/gold/bid/models/current.json
    py -3.12 analysis/run.py report_b2 --run <run_id>

Writes docs/bid/B2_tables_<run_id>.md once (never overwritten). The interpretation lives in docs/bid/B2_*.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from lib.paths import GOLD  # noqa: E402

EXP = GOLD / "bid" / "experiments"
MODELS = GOLD / "bid" / "models"
DATA = GOLD / "bid" / "v2"
DOCS = HERE.parents[2] / "docs" / "bid"
COLS = ("n", "base_rate", "mean_p", "pred_to_obs", "roc_auc", "pr_auc", "brier_skill", "log_loss", "cal_intercept",
        "cal_slope", "ece")


def f(x, d=3):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "pass" if x else "FAIL"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:,.{d}f}" if abs(x) < 1e6 else f"{x:,.0f}"
    return str(x)


def table(rows: list[list], head: list[str]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(f(c) if not isinstance(c, str) else c for c in r) + " |" for r in rows]
    return out + [""]


def metric_rows(d: dict, names=None) -> list[list]:
    return [[k] + [v.get(c) for c in COLS] for k, v in d.items() if names is None or k in names]


def ci(x):
    return f"[{x[0]:.3f}, {x[1]:.3f}]" if x else "n/a"


def stage_section(run: str, stage: str) -> list[str]:
    d = EXP / f"{run}_{stage}"
    if not (d / "manifest.json").exists():
        return [f"## Stage {stage}: no complete experiment ({d.name})", ""]
    m = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
    cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    sel = m["selection"]
    L = [f"## Stage {stage} ({'final prices' if stage == 'final' else 'initial submissions'})", "",
         f"Experiment `{d.name}`; dataset sample sha `{cfg['dataset'].get('sample_sha256')}`; "
         f"git `{cfg['git']['commit']}` (dirty in scope: {cfg['git']['dirty_in_scope']}).", ""]
    L += ["### Rows", ""] + table([[k, v] for k, v in m["ledger"].items()], ["step", "bids"])
    L += table([[w, i["train"][0] + ".." + i["train"][1], i["train_rows_used"], i["train_rows_window"], i["train_lot_fraction"],
                 i["eval"][0] + ".." + i["eval"][1], i["eval_rows"], i["eval_lots"]] for w, i in m["windows"].items()],
               ["window", "train", "train rows used", "train rows in window", "lot fraction", "evaluate", "eval rows", "eval lots"])
    L += ["### Mechanical choice (development folds; written before the holdout)", ""]
    L += table([[k, v["A"], v["B"], v["mean"]] for k, v in sel["table"].items()], ["model | calibration", "fold A log loss", "fold B", "mean"])
    L += table([[k, v] for k, v in sel["benchmark_mean_dev_log_loss"].items()], ["benchmark", "mean dev log loss"])
    L += [f"**Selected: {sel['model']} with {sel['calibration']} calibration** (best calibration by model: "
          + ", ".join(f"{k} {v}" for k, v in sel["best_calibration_by_model"].items()) + ").", ""]
    for fold in ("A", "B"):
        L += [f"Fold {fold}, raw scores:", ""] + table(metric_rows(m["dev"][fold]["raw_metrics"]), ["candidate"] + list(COLS))
    h = m["holdout"]
    L += ["### Holdout (reported once, never used for a choice)", ""]
    L += table(metric_rows(h["all_candidates"]), ["candidate"] + list(COLS))
    s = h["selected"]
    c = s["ci95_lot_bootstrap"]
    L += [f"Selected model, 95% lot-bootstrap intervals: ROC AUC {s['overall']['roc_auc']:.3f} {ci(c.get('roc_auc'))}; "
          f"predicted/observed {s['overall']['pred_to_obs']:.3f} {ci(c.get('pred_to_obs'))}; log loss {s['overall']['log_loss']:.4f} "
          f"{ci(c.get('log_loss'))}; Brier {ci(c.get('brier'))}; AUC minus M1 {ci(c.get('auc_minus_m1'))}.", ""]
    g = h["gates"]
    L += ["### Gates (B1 section 7)", ""] + table(
        [["ranking", g["ranking"], json.dumps(g["ranking_detail"], default=str)],
         ["calibration", g["calibration"], json.dumps(g["calibration_detail"], default=str)]], ["gate", "result", "detail"])
    if s.get("groups"):
        L += ["### Final price by group (the final price is pre-bid only for price quotations)", ""] + table(
            [[k, v["metrics"]["n"], v["metrics"]["roc_auc"], v["metrics"]["pred_to_obs"], v["metrics"]["cal_slope"],
              v["lot_checks"]["top_scored_bidder_won"]] for k, v in s["groups"].items()],
            ["group", "n", "ROC AUC", "pred/obs", "slope", "top-scored bidder won"])
    L += [f"Procedures not validated (under 200 evaluation bids): {', '.join(s.get('unvalidated_procedures', [])) or 'none'}.", ""]
    L += ["### Slices (selected model, holdout)", ""] + table(metric_rows(s["slices"]), ["slice"] + list(COLS))
    L += ["### Lot checks", ""] + table([[k, v] for k, v in s["lot_checks"].items()], ["check", "value"])
    L += ["### Reliability (deciles of the predicted probability)", ""] + table(
        [[r["bin"], r["n"], r["mean_p"], r["observed"]] for r in s["reliability"]], ["bin", "n", "mean predicted", "observed"])
    if "ablations" in h:
        rows = []
        for model, res in h["ablations"].items():
            for name, v in res.items():
                if name == "full":
                    rows.append([model, "full", v["roc_auc"], v["log_loss"], "", ""])
                else:
                    rows.append([model, name, v["roc_auc"], v["log_loss"], ci(v["ci95"].get("auc_drop")), ci(v["ci95"].get("log_loss_rise"))])
        L += ["### Ablations (raw scores, holdout; paired lot bootstrap)", ""] + table(
            rows, ["model", "variant", "ROC AUC", "log loss", "AUC drop vs full, 95% CI", "log-loss rise, 95% CI"])
    if "policies" in h:
        p = h["policies"]
        L += [f"### Pricing policies (SIMULATED; {p['bids']:,} holdout bids in {p['lots']:,} lots)", "", p["note"], ""]
        for cost, res in p["results"].items():
            L += [f"{cost}:", ""] + table([[k, v["bids_placed_share"], v["mean_price_to_budget"], v["mean_simulated_p_win"],
                                            v["simulated_expected_profit_pct_of_budget"], v["observed_holdout_win_rate_of_chosen_price_bins"]]
                                           for k, v in res.items()],
                                          ["policy", "bids placed", "mean price / budget", "mean simulated P(win)",
                                           "simulated expected profit, % of budget", "observed win rate of chosen price bins"])
    if "fresh" in m:
        fr = m["fresh"]["selected"]
        L += ["### Fresh window (2026 Jan-Oct; the production model, trained through 2025)", ""]
        L += table(metric_rows(m["fresh"]["all"]), ["model"] + list(COLS))
        L += [f"95% intervals: ROC AUC {ci(fr['ci95_lot_bootstrap'].get('roc_auc'))}, predicted/observed "
              f"{ci(fr['ci95_lot_bootstrap'].get('pred_to_obs'))}. Gates on this window (they also bind the shipped model): ranking "
              f"{f(m['fresh']['gates']['ranking'])}, calibration {f(m['fresh']['gates']['calibration'])}.", ""]
        L += table(metric_rows(fr["slices"]), ["slice (fresh)"] + list(COLS))
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    a = ap.parse_args()
    cur = json.loads((MODELS / "current.json").read_text(encoding="utf-8")) if (MODELS / "current.json").exists() else {}
    run = a.run or next((v["run"] for v in cur.values()), None)
    if not run:
        raise SystemExit("no run given and no current.json")
    out = DOCS / f"B2_tables_{run}.md"
    if out.exists():
        raise SystemExit(f"{out} exists; tables are written once per run")
    man = json.loads((DATA / "actual" / "manifest.json").read_text(encoding="utf-8"))
    L = [f"# B2 tables: validation run {run}", "", "Generated by analysis/studies/14_bid_intelligence/report_b2.py from the "
         "experiment files; every number below is read, not typed. Interpretation: docs/bid/B2_model_validation.md.", "",
         "## Dataset", "", f"PIT table `{man['pit_table']}`; bids table `{man['bids_table']}`; sample sha `{man['sample_sha256']}`; "
         f"{man['rows']:,} sample rows in {man['lots']:,} lots; deadlines {man['date_range'][0]} to {man['date_range'][1]}; "
         f"duplicate bid rows {man['duplicate_bid_rows']}.", "", "Exclusion ledger (target window 2022-01-01 to 2026-10-31, in order):", ""]
    L += table([[r["step"], r["bids"]] for r in man["ledger_target_window"]], ["filter", "bids remaining"])
    L += ["Integrity checks on the full PIT table:", ""] + table([[k, v] for k, v in man["integrity"].items()], ["check", "count"])
    L += table([r for r in man["counts_by_year_method"]], ["year", "procedure", "bids", "lots", "win rate", "rejection rate",
                                                           "with initial price", "outcome pending"])
    L += ["Queries:", ""] + [f"- {q['step']}: `{q.get('qid')}` ({q.get('seconds')} s)" for q in man["queries"]] + [""]
    for stage in ("final", "initial"):
        L += stage_section(run, stage)
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
