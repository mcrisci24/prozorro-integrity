# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Is the LR odds-ratio table interpretable? Three tests say no.

`T9_lr_odds_ratios_F1.csv` and `_F2.csv` report 113 features each with a coefficient, a
confidence interval, an odds ratio and a significance flag. A table like that invites reading as
"which behaviours indicate collusion". Before anyone does, three things need checking.

1. **Rank deficiency.** Several groups of features carry *byte-identical* coefficients. That
   happens when columns are perfectly collinear - typically `missing:` indicators for features
   that are always absent together - and it means the fit split one direction arbitrarily across
   duplicated columns. The individual coefficients are then not identified.

2. **Sign flips between collinear partners.** `n_shared_file` and `n_identity_links` perform
   almost identically as single screens (PR-AUC 0.052431 vs 0.052419 in `T6`), so they carry the
   same information - yet one gets a positive coefficient and the other a negative one. Under
   collinearity that is expected and it makes neither sign meaningful.

3. **Sign stability across folds.** The strongest test, and free: a feature whose coefficient is
   significantly positive in one fold and significantly negative in the other cannot be
   interpreted at all.

Also extracted here: the one coefficient that bears on referee issue R9, the price channel.

Read-only, local, no warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, DOCS, EDR, MATT, REF, ROOT  # noqa: E402


from pathlib import Path

import pandas as pd

REPO = MATT / "prozorro-research-master-main (1)" / "prozorro-research-master-main"
TAB = REPO / "papers" / "cartel-screening" / "results" / "tables"


def main() -> None:
    f1 = pd.read_csv(TAB / "T9_lr_odds_ratios_F1.csv")
    f2 = pd.read_csv(TAB / "T9_lr_odds_ratios_F2.csv")
    print(f"T9 F1: {len(f1)} features · T9 F2: {len(f2)} features")

    # ---- 1. rank deficiency -------------------------------------------------
    print("\n=== 1. groups of features with byte-identical coefficients ===")
    for name, d in (("F1", f1), ("F2", f2)):
        g = d.groupby("coef")["feature"].apply(list)
        tied = {k: v for k, v in g.items() if len(v) > 1}
        n_tied_feats = sum(len(v) for v in tied.values())
        print(f"  {name}: {len(d)} features, {d['coef'].nunique()} distinct coefficients, "
              f"{len(tied)} tied groups covering {n_tied_feats} features "
              f"({n_tied_feats / len(d):.1%})")
        for k, v in sorted(tied.items(), key=lambda x: -len(x[1]))[:4]:
            print(f"    coef {k:+.6f}  ({len(v)} features)")
            for feat in v[:9]:
                print(f"        {feat}")
            if len(v) > 9:
                print(f"        ... and {len(v) - 9} more")

    # ---- 2. collinear partners with opposite signs -------------------------
    print("\n=== 2. near-duplicate features with opposite signs (F1) ===")
    pairs = [("n_shared_file", "n_identity_links"),
             ("cobid_degree", "cobid_wdegree"),
             ("n_bids", "n_wins"),
             ("n_bids", "n_tenders"),
             ("mean_bidders", "max_bidders"),
             ("share_single_bid", "mean_bidders")]
    idx = f1.set_index("feature")
    print(f"  {'a':<26}{'coef a':>10}{'b':<26}{'coef b':>10}{'opposite':>10}")
    for a, b in pairs:
        if a in idx.index and b in idx.index:
            ca, cb = float(idx.loc[a, "coef"]), float(idx.loc[b, "coef"])
            print(f"  {a:<26}{ca:>+10.3f}{b:<26}{cb:>+10.3f}"
                  f"{'YES' if ca * cb < 0 else '-':>10}")

    # ---- 3. sign stability across folds ------------------------------------
    m = f1.merge(f2, on="feature", suffixes=("_f1", "_f2"))
    print(f"\n=== 3. sign stability across folds ===  {len(m)} features in both")
    flip = m[(m["coef_f1"] * m["coef_f2"]) < 0]
    sigflip = flip[flip["significant_f1"].astype(str).str.lower().eq("true")
                   & flip["significant_f2"].astype(str).str.lower().eq("true")]
    print(f"  coefficient changes sign between F1 and F2 : {len(flip)} "
          f"({len(flip) / len(m):.1%})")
    print(f"  ... and is flagged SIGNIFICANT in both     : {len(sigflip)}")
    if len(sigflip):
        print(f"\n  {'feature':<34}{'F1 coef':>10}{'F1 OR':>8}{'F2 coef':>10}{'F2 OR':>8}")
        for _, r in sigflip.reindex(
                sigflip["coef_f1"].abs().sort_values(ascending=False).index).iterrows():
            print(f"  {r['feature']:<34}{r['coef_f1']:>+10.3f}{r['odds_ratio_f1']:>8.3f}"
                  f"{r['coef_f2']:>+10.3f}{r['odds_ratio_f2']:>8.3f}")

    corr = m["coef_f1"].corr(m["coef_f2"])
    print(f"\n  Pearson correlation of coefficients across folds: {corr:+.3f}")

    # ---- the R9 coefficient ------------------------------------------------
    print("\n=== the price channel (R9), as the LR already reports it ===")
    print(f"  {'feature':<34}{'fold':>5}{'OR':>8}{'CI':>22}{'sig':>6}")
    for feat in ("med_rel_to_estimate", "mean_rel_when_losing", "share_cheapest",
                 "share_close_loser", "share_wins_not_cheapest",
                 "share_lots_winner_not_cheapest", "log_won_value",
                 "log_mean_lot_value"):
        for name, d in (("F1", f1), ("F2", f2)):
            r = d[d["feature"] == feat]
            if len(r):
                r = r.iloc[0]
                ci = f"[{r['or_lo']:.3f}, {r['or_hi']:.3f}]"
                print(f"  {feat:<34}{name:>5}{r['odds_ratio']:>8.3f}{ci:>22}"
                      f"{str(r['significant'])[:5]:>6}")

    out = Path(__file__).resolve().parent / "lr_coefficient_audit.csv"
    m[["feature", "coef_f1", "odds_ratio_f1", "significant_f1",
       "coef_f2", "odds_ratio_f2", "significant_f2"]].to_csv(out, index=False)
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
