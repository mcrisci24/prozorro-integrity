"""9 Model performance: every model and rule tested on data it did not see (console tab 9)."""
from __future__ import annotations

from app.data import gold

TABLE = ["key", "name", "family", "fitting", "label", "test_design", "n_test", "base_rate", "roc_auc", "pr_auc",
         "operating_point", "precision", "recall_tpr", "f1", "fpr", "specificity", "mcc", "brier", "on_dashboard", "notes",
         "threshold", "lift", "tp", "fp", "fn", "tn"]


def cards() -> dict:
    mc = gold.read("model_cards.csv")
    main = mc[~mc["key"].str.startswith("amcu_cmp_")]
    cmp_ = mc[mc["key"].str.startswith("amcu_cmp_")]
    out = {"models": main[[c for c in TABLE if c in main.columns]].to_dict("records"),
           "comparison": [{"name": n.replace("AMCU forecast comparison: ", ""), "family": f, "roc_auc": a}
                          for n, f, a in zip(cmp_["name"], cmp_["family"], cmp_["roc_auc"])],
           "dasu_codes": {}}
    if gold.exists("dasu_code_metrics.csv"):
        dcm = gold.read("dasu_code_metrics.csv")
        cols = ["code", "n_test", "prevalence", "roc_auc", "pr_auc", "precision", "recall_tpr", "f1", "fpr"]
        for var in ("dasu_dashboard", "dasu_full"):
            out["dasu_codes"][var] = dcm[dcm["model"] == var][cols].sort_values("n_test", ascending=False).to_dict("records")
    return out


def detail(key: str) -> dict | None:
    mc = gold.read("model_cards.csv")
    main = mc[~mc["key"].str.startswith("amcu_cmp_")].set_index("key")
    if key not in main.index:
        return None
    row = main.loc[key]
    mth = gold.read("model_thresholds.csv")
    mcv = gold.read("model_curves.csv")
    th = mth[mth["model"] == key].sort_values("threshold")
    curves = {c: mcv[(mcv["model"] == key) & (mcv["curve"] == c)][["x", "y"]].to_dict("records") for c in ("roc", "pr", "calibration")}
    return {"card": {"key": key, **row.to_dict()}, "thresholds": th.to_dict("records"), "curves": curves}
