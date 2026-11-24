# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Tables for F7 from experiments.json (sampled evaluation) and experiments_fullpop.json (full population), the
F6 selection rule applied mechanically, and the F6 gates applied to the selected configuration.

Selection (F6): candidates carry both corrections: E3, E5b, E5a, E4 (E3x is a sensitivity check, E5o a diagnostic).
Primary criterion: mean |log(predicted / observed)| over every mature horizon of folds A and B. Ties within 0.05 go
to the simpler candidate, in this order (fixed here before folds A and B were both complete): E3 (run 3's
specification), E5b (+ a recalibration rule), E5a (+ an enforcement-rate model), E4 (a different learner).

    py -3.12 analysis/studies/12_sanction_forecast/report_experiments.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import json  # noqa: E402

import numpy as np  # noqa: E402

OUT = GOLD / "forecast"
CANDIDATES = ["E3", "E5b", "E5a", "E4"]
ORDER = ["E0", "E1", "E2", "E3", "E3x", "E4", "E5a", "E5b", "E5o", "size"]
GATE = {"auc_min": 0.70, "po": (0.80, 1.25), "slope": (0.8, 1.2)}


def f(x, d=3):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def horizons(e):
    return [h for h in ("3", "6", "12", "24") if isinstance(e.get(h), dict) and "roc_auc" in e[h]]


def select(res) -> dict:
    score = {}
    for c in CANDIDATES:
        vals = []
        for fold in ("A", "B"):
            e = res["folds"][fold]["experiments"].get(c, {})
            vals += [abs(np.log(e[h]["calibration_in_the_large"])) for h in horizons(e)]
        score[c] = float(np.mean(vals)) if vals else float("inf")
    best = min(score.values())
    chosen = next(c for c in CANDIDATES if score[c] <= best + 0.05)
    return {"criterion": "mean |log p/o| over mature horizons, folds A and B", "scores": score, "chosen": chosen}


def gates(res, cfg) -> dict:
    out = {}
    for fold in ("final", "fresh", "B"):
        fr = res["folds"].get(fold)
        if not fr:
            continue
        e, s = fr["experiments"][cfg], fr["experiments"]["size"]
        g = {}
        for h in horizons(e):
            m = e[h]
            ranking = m["roc_auc"] >= GATE["auc_min"] and m["roc_auc_ci"][0] > s[h]["roc_auc"]
            po, ci = m["calibration_in_the_large"], m["citl_ci"]
            calib = GATE["po"][0] <= po <= GATE["po"][1] and ci[0] <= 1 <= ci[1] and GATE["slope"][0] <= (m.get("calibration_slope") or 0) <= GATE["slope"][1]
            g[h] = {"ranking": bool(ranking), "calibration": bool(calib), "auc": m["roc_auc"], "auc_lo": m["roc_auc_ci"][0],
                    "size_auc": s[h]["roc_auc"], "p_o": po, "p_o_ci": ci, "slope": m.get("calibration_slope")}
        out[fold] = g
    return out


def table(res, fold, hs=("3", "6", "12", "24")) -> str:
    ex = res["folds"][fold]["experiments"]
    lines = ["| Exp | " + " | ".join(f"{h} m: AUC [95%] · p/o [95%] · slope · PR-AUC · top 1%" for h in hs if any(h in horizons(e) for e in ex.values())) + " |"]
    lines.append("|---|" + "---|" * len([h for h in hs if any(h in horizons(e) for e in ex.values())]))
    for name in ORDER:
        e = ex.get(name)
        if e is None:
            continue
        if "not_estimable" in e:
            lines.append(f"| {name} | not estimable: {e['not_estimable'].split(': ', 1)[-1]} |")
            continue
        cells = []
        for h in hs:
            if not any(h in horizons(x) for x in ex.values()):
                continue
            m = e.get(h, {})
            if "roc_auc" not in m:
                cells.append("–")
                continue
            cells.append(f"{f(m['roc_auc'])} [{f(m['roc_auc_ci'][0], 2)}-{f(m['roc_auc_ci'][1], 2)}] · {f(m['calibration_in_the_large'], 2)} "
                         f"[{f(m['citl_ci'][0], 2)}-{f(m['citl_ci'][1], 2)}] · {f(m.get('calibration_slope'), 2)} · {f(m['pr_auc'])} · "
                         f"{f(m.get('top1pct', {}).get('lift'), 1)}x")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def effects(res) -> str:
    rows = ["| Fold | Horizon | E1 − E0 (sample) ΔAUC · Δ|log p/o| | E2 − E0 (publication) | E3 − E0 (both) | E5a − E3 (rate model) | E5b − E3 (same quarter) |",
            "|---|---|---|---|---|---|---|"]
    for fold, fr in res["folds"].items():
        ex = fr["experiments"]
        for h in horizons(ex["E0"]):
            def d(a, b):
                if h not in horizons(ex.get(a, {})) or h not in horizons(ex.get(b, {})):
                    return "–"
                A, B = ex[a][h], ex[b][h]
                return f"{A['roc_auc'] - B['roc_auc']:+.3f} · {abs(np.log(A['calibration_in_the_large'])) - abs(np.log(B['calibration_in_the_large'])):+.2f}"
            rows.append(f"| {fold} | {h} | {d('E1', 'E0')} | {d('E2', 'E0')} | {d('E3', 'E0')} | {d('E5a', 'E3')} | {d('E5b', 'E3')} |")
    return "\n".join(rows)


def main():
    out = {}
    md = []
    for tag, fn in (("full population", "experiments_fullpop.json"), ("weighted sample", "experiments.json")):
        p = OUT / fn
        if not p.exists():
            continue
        res = json.loads(p.read_text(encoding="utf-8"))
        sel = select(res)
        out[tag] = {"selection": sel, "gates": gates(res, sel["chosen"])}
        md.append(f"## Evaluation on the {tag}\n\nSelection (F6, folds A and B): " +
                  ", ".join(f"{k} {v:.3f}" for k, v in sel["scores"].items()) + f" → **{sel['chosen']}**\n")
        for fold in res["folds"]:
            md.append(f"### Fold {fold} ({res['folds'][fold]['role']}): rows {res['folds'][fold]['experiments']['E3'].get('eval_rows')}, "
                      f"clusters {res['folds'][fold]['experiments']['E3'].get('clusters')}\n\n" + table(res, fold) + "\n")
        md.append("### Effect of each correction (positive ΔAUC = better ranking; negative Δ|log p/o| = better calibration)\n\n" + effects(res) + "\n")
        md.append("### Intensity forecasts (mean |log forecast / actual|)\n\n" + " · ".join(
            f"{k} {v:.2f}" for k, v in sorted(res["intensity"]["all_cutoffs_mean_abs_log_ratio"].items(), key=lambda kv: kv[1])) +
            f"\n\nChosen on development cutoffs: {res['intensity']['chosen']}\n")
    (OUT / "experiments_tables.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "revalidation_selection.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
    print(json.dumps(out, indent=1, default=float)[:6000])


if __name__ == "__main__":
    main()
