# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does counting LOTS instead of TENDERS change the result? Exploratory analysis.

The worry: cobid_rings counts a pair once it has met on 3+ lots. A big tender can be
split into many lots, so two firms with overlapping catalogues can "meet" three times
inside one tender on one day. That is one decision, not a relationship. If a lot of the
188 strict pairs are like that, the 24x and 8.4x might be inflated by big tenders.

What this checks, in order:
  1. How often are "3+ meetings" really just one or two tenders?
  2. How long do pair relationships last: one afternoon, or years?
  3. Does the shared-owner rate change when you require 3+ DISTINCT tenders?
  4. Does the 8.4x survive the same requirement?

Needs data/gold/pair_tender_spread.csv from pipeline/gold/pair_tender_spread.py.

    py -3.12 analysis/studies/2_shared_owners/lot_vs_tender_eda.py
    -> deliverables/figures/lot_vs_tender_eda.png
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DELIV, GOLD, SILVER, require  # noqa: E402

import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

TEAL, GREY, CLAY, INK, MINT = "#028090", "#9AA5AD", "#B85042", "#1C2126", "#00A896"
CAP = 10
RE_ROLE = re.compile(r"\s+(КЕРІВНИК|ЗАСНОВНИК|ПІДПИСАНТ|БЕНЕФІЦІАР\w*)$")
RE_CORP = re.compile(r"\b(ТОВАРИСТВО|ПІДПРИЄМСТВО|КОМПАНІЯ|ФІРМА|КОРПОРАЦІЯ|ХОЛДИНГ|"
                     r"ГРУПА|КОНЦЕРН|АСОЦІАЦІЯ|LIMITED|LTD|LLC|GMBH|HOLDING)\b")


def shared_owner_flags(pairs: pd.DataFrame) -> pd.Series:
    """Same capped shared-owner definition as the 188-pair review."""
    own = pd.read_csv(require(SILVER / "edr_owners.csv"), dtype=str)
    own["party_norm"] = own["party_norm"].fillna("").str.strip()
    own = own[own["party_norm"].str.len() > 2]
    own["person"] = own["party_norm"].map(lambda s: RE_ROLE.sub("", s).strip())
    own = own[~own["person"].map(lambda s: bool(RE_CORP.search(s)))]
    own = own.drop_duplicates(["person", "edrpou"])
    nat = own.groupby("person")["edrpou"].nunique()
    own = own[own["person"].map(nat) <= CAP]
    firm = own.groupby("edrpou")["person"].apply(set).to_dict()
    return pairs.apply(lambda r: bool(firm.get(r.firm_a, set())
                                      & firm.get(r.firm_b, set())), axis=1)


def sanctioned_set() -> set[str]:
    a = pd.read_csv(SILVER / "amcu_decisions.csv", dtype=str, encoding="utf-8-sig")
    return set(a.loc[a["code"].fillna("").str.fullmatch(r"\d{8}"), "code"])


def main() -> None:
    d = pd.read_csv(require(GOLD / "pair_tender_spread.csv"),
                    dtype={"firm_a": str, "firm_b": str},
                    parse_dates=["first_met", "last_met"])
    d["span_days"] = (d["last_met"] - d["first_met"]).dt.days
    d["bucket"] = pd.cut(d["n_tenders"], [0, 1, 2, np.inf],
                         labels=["1 tender", "2 tenders", "3+ tenders"])
    N = len(d)

    print("=" * 74)
    print("1. HOW OFTEN IS '3+ MEETINGS' REALLY ONE OR TWO TENDERS?")
    print("=" * 74)
    print(f"pairs that met on 3+ lots: {N:,}")
    for b, n in d["bucket"].value_counts().sort_index().items():
        print(f"   {b:<12}{n:>9,}  {100 * n / N:5.1f}%")
    print(f"\nall meetings on a single day: {(d['span_days'] == 0).sum():,} "
          f"({100 * (d['span_days'] == 0).mean():.1f}%)")

    print("\n" + "=" * 74)
    print("2-3. SHARED OWNERSHIP BY HOW MANY DISTINCT TENDERS")
    print("=" * 74)
    d["shared"] = shared_owner_flags(d)
    print(f"   {'':<12}{'pairs':>9}{'share owner':>13}{'rate':>9}")
    for b, g in d.groupby("bucket", observed=True):
        print(f"   {b:<12}{len(g):>9,}{int(g['shared'].sum()):>13,}"
              f"{100 * g['shared'].mean():>8.3f}%")
    print(f"   {'all':<12}{N:>9,}{int(d['shared'].sum()):>13,}"
          f"{100 * d['shared'].mean():>8.3f}%")

    print("\n" + "=" * 74)
    print("4. DOES THE 8.4x SURVIVE REQUIRING 3+ DISTINCT TENDERS?")
    print("=" * 74)
    S = sanctioned_set()
    d["both"] = d["firm_a"].isin(S) & d["firm_b"].isin(S)
    rows = []
    for lab, pool in [("counted by lots (current)", d),
                      ("3+ distinct tenders only", d[d["n_tenders"] >= 3])]:
        base = pool["both"].mean()
        hit = pool[pool["shared"]]
        k = int(hit["both"].sum()); n = len(hit)
        rate = k / n if n else float("nan")
        _, p = fisher_exact([[k, n - k],
                             [int(pool["both"].sum()) - k,
                              len(pool) - n - (int(pool["both"].sum()) - k)]])
        print(f"   {lab:<28} shared-owner pairs {n:>4}   both sanctioned {k:>3} "
              f"({100 * rate:5.2f}%)   base {100 * base:5.2f}%   "
              f"lift {rate / base:4.1f}x   p={p:.1e}")
        rows.append((lab, n, k, rate, base, p))

    # ------------------------------------------------------------ figure
    fig, ax = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.subplots_adjust(hspace=0.48, wspace=0.28)

    a = ax[0, 0]
    vc = d["n_tenders"].clip(upper=15).value_counts().sort_index()
    a.bar(vc.index, vc.values, color=[CLAY if i < 3 else TEAL for i in vc.index])
    a.set_title("How many distinct tenders a pair met on", loc="left",
                fontweight="bold", color=INK)
    a.set_xlabel("distinct tenders (15 = 15 or more)")
    a.set_ylabel("pairs")
    a.text(0.98, 0.95, f"red: met on 3+ lots but\nfewer than 3 tenders\n"
                       f"{100 * (d['n_tenders'] < 3).mean():.1f}% of pairs",
           transform=a.transAxes, ha="right", va="top", color=CLAY, fontsize=10.5)

    a = ax[0, 1]
    sample = d.sample(min(20000, N), random_state=1)
    a.scatter(sample["n_shared_lots"].clip(upper=60), sample["n_tenders"].clip(upper=60),
              s=4, alpha=0.25, color=GREY)
    a.plot([0, 60], [0, 60], color=INK, lw=0.8, ls=":")
    a.set_title("Lots shared vs tenders they came from", loc="left",
                fontweight="bold", color=INK)
    a.set_xlabel("shared lots (capped at 60)"); a.set_ylabel("distinct tenders")
    a.text(0.03, 0.95, "on the dotted line: every lot\nwas a different tender",
           transform=a.transAxes, va="top", fontsize=10, color=INK)

    a = ax[1, 0]
    grp = d.groupby("bucket", observed=True)["shared"]
    g = grp.mean() * 100
    k = grp.sum(); n = grp.size()
    a.bar(g.index.astype(str), g.values, color=[CLAY, GREY, TEAL])
    for i, v in enumerate(g.values):
        a.text(i, v, f"{v:.2f}%\n{int(k.iloc[i])} of {int(n.iloc[i]):,}",
               ha="center", va="bottom", fontsize=10.5)
    a.set_ylim(0, g.max() * 1.35)
    a.set_title("Share of pairs with a common rare owner", loc="left",
                fontweight="bold", color=INK)
    a.set_ylabel("% sharing an owner")

    a = ax[1, 1]
    labs = ["counted by lots", "3+ distinct tenders"]
    a.bar(labs, [r[3] * 100 for r in rows], color=[GREY, TEAL], width=0.5,
          label="shared-owner pairs")
    a.bar(labs, [r[4] * 100 for r in rows], color=INK, width=0.2,
          label="base rate, all pairs")
    for i, r in enumerate(rows):
        a.text(i, r[3] * 100, f"{r[3] * 100:.1f}%  ({r[3] / r[4]:.1f}x)\nn={r[1]}",
               ha="center", va="bottom", fontsize=10.5)
    a.set_title("Both firms AMCU-sanctioned: does it survive?", loc="left",
                fontweight="bold", color=INK)
    a.set_ylabel("% of pairs, both firms sanctioned")
    a.set_ylim(0, max(r[3] for r in rows) * 100 * 1.4)
    a.legend(frameon=False, fontsize=9.5, loc="upper left")

    for x in ax.flat:
        x.spines[["top", "right"]].set_visible(False)
    out = DELIV / "figures" / "lot_vs_tender_eda.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor="white")
    d.drop(columns=["bucket"]).to_csv(GOLD / "pair_tender_spread_flags.csv", index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
