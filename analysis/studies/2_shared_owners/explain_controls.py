# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Draw what Control A and Control B actually are, with the real numbers.

The 24x claim is "co-bidding pairs share an owner more often than they should". Every
word of that depends on what "should" means, and the two controls are two different
answers to that question. This draws both, side by side, so the logic is visible rather
than described.

    py -3.12 analysis/studies/2_shared_owners/explain_controls.py
    -> deliverables/figures/controls_explained.png
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import DELIV, GOLD  # noqa: E402

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TEAL, GREY, CLAY, INK, MINT = "#028090", "#9AA5AD", "#B85042", "#1C2126", "#00A896"
OUT = DELIV / "figures"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    r = pd.read_csv(GOLD / "cobid_ownership_results.csv")
    row = r[(r["cap"] == "no cap") & r["bucket"].isna()].iloc[0]
    real, a, b = row["ring_rate"], row["ctrlA_rate"], row["ctrlB_rate"]

    fig = plt.figure(figsize=(14, 9.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.15, 1], hspace=0.85, wspace=0.18)

    # ---------- top row: three little network pictures ----------
    rng = np.random.default_rng(4)
    n = 10
    pos = np.c_[rng.uniform(0, 1, n), rng.uniform(0, 1, n)]
    # real pairs: firms that actually bid against each other. Two of them share an owner.
    real_edges = [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9)]
    owner_edges = {(0, 1), (4, 5)}

    def draw(ax, edges, owned, title, sub, col, pool=None):
        ax.set_xlim(-0.12, 1.12); ax.set_ylim(-0.12, 1.12); ax.axis("off")
        if pool is not None:
            ax.scatter(pool[:, 0], pool[:, 1], s=22, color="#D5DADE", zorder=1)
        for i, j in edges:
            share = (i, j) in owned or (j, i) in owned
            ax.plot(*zip(pos[i], pos[j]), color=col if share else "#C7CDD2",
                    lw=3.2 if share else 1.6, zorder=2)
        ax.scatter(pos[:, 0], pos[:, 1], s=150, color=INK, zorder=3)
        ax.set_title(title, loc="left", fontsize=13.5, fontweight="bold", color=INK)
        ax.text(0, -0.08, sub, transform=ax.transAxes, fontsize=10.5, color="#36454F",
                va="top", wrap=True)

    ax = fig.add_subplot(gs[0, 0])
    draw(ax, real_edges, owner_edges, "Real pairs",
         "Firms that actually bid against\neach other 3+ times. Coloured line\n= they share an owner.", TEAL)

    ax = fig.add_subplot(gs[0, 1])
    pool = np.c_[rng.uniform(0, 1, 60), rng.uniform(0, 1, 60)]
    rnd = [(0, 6), (3, 8), (1, 9), (2, 5), (4, 7)]
    draw(ax, rnd, set(), "Control A: random strangers",
         "Any two firms from the whole\nbidding population. Most never\nmet. Different firms entirely.",
         GREY, pool=pool)

    ax = fig.add_subplot(gs[0, 2])
    shuffled = [(0, 3), (1, 4), (2, 7), (5, 8), (6, 9)]
    draw(ax, shuffled, set(), "Control B: same firms, swapped",
         "Exactly the same 10 firms as the\nreal pairs, but each paired with\nsomeone it never bid against.",
         GREY)

    # ---------- bottom: the real numbers ----------
    ax = fig.add_subplot(gs[1, :])
    labels = ["Real co-bidding pairs", "Control A\nrandom strangers",
              "Control B\nsame firms, swapped"]
    vals = [real * 100, a * 100, b * 100]
    cols = [TEAL, GREY, GREY]
    bars = ax.barh(labels[::-1], vals[::-1], color=cols[::-1], height=0.55)
    for bar, v, raw in zip(bars, vals[::-1], [b, a, real]):
        ax.text(v + 0.006, bar.get_y() + bar.get_height() / 2,
                f"{v:.3f}%   (1 in {1 / raw:,.0f})", va="center", fontsize=12,
                color=INK)
    ax.set_xlim(0, max(vals) * 1.55)
    ax.set_xlabel("share of pairs where the two firms share a registered owner",
                  fontsize=11, color="#36454F")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=11.5)
    ax.set_title(f"Real pairs share an owner {real / a:.0f}x more than strangers, "
                 f"and {real / b:.0f}x more than the same firms re-partnered",
                 loc="left", fontsize=14, fontweight="bold", color=INK, pad=12)

    fig.text(0.012, 0.012,
             "Control A rules out: 'sharing an owner is just common.'   "
             "Control B rules out: 'these particular firms are the kind that share "
             "owners with anybody.'   Source: data/gold/cobid_ownership_results.csv, no name cap",
             fontsize=9.5, color="#6B7A85")
    out = OUT / "controls_explained.png"
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor="white")
    print(f"wrote {out}")
    print(f"real {real:.5f} (1 in {1/real:.0f})  A {a:.5f} (1 in {1/a:.0f})  "
          f"B {b:.5f} (1 in {1/b:.0f})")


if __name__ == "__main__":
    main()
