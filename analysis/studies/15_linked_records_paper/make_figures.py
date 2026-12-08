# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Figures for the linked-records paper (v1). Reads only data/gold/paper/*; writes PNG (300 dpi) and PDF.

    py -3.12 analysis/studies/15_linked_records_paper/make_figures.py <output folder>

Plain style to match the manuscript: Times New Roman, black and greys, no colour.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

P = GOLD / "paper"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman"], "font.size": 10,
                     "axes.edgecolor": "black", "axes.labelcolor": "black", "xtick.color": "black",
                     "ytick.color": "black", "axes.spines.top": False, "axes.spines.right": False})


def save(fig, out: Path, name: str):
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fig1(out):
    b = pd.read_csv(P / "outsider_bins.csv")
    b = b[b.n >= 30]
    r = json.load(open(P / "outsider_contests.json", encoding="utf-8"))["res1178"]["rank1_disq"]["h0.031"]
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    left, right = b[b.mid < 0], b[b.mid > 0]
    ax.scatter(100 * left.mid, 100 * left.disq, s=12 + left.n / 400, facecolors="white", edgecolors="black", linewidths=0.8,
               label="Incumbent's bid is cheapest")
    ax.scatter(100 * right.mid, 100 * right.disq, s=12 + right.n / 400, color="black", label="Outsider's bid is cheapest")
    for side in (left, right):
        s = side[side.mid.abs() <= 0.05]
        coef = np.polyfit(s.mid, s.disq, 1, w=np.sqrt(s.n))
        xs = np.linspace(s.mid.min(), s.mid.max(), 50) if side is right else np.linspace(s.mid.min(), s.mid.max(), 50)
        ax.plot(100 * xs, 100 * np.polyval(coef, xs), color="black", linewidth=1)
    ax.axvline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Price gap, log points × 100 (log of incumbent's price over outsider's price)")
    ax.set_ylabel("Cheapest bid disqualified (%)")
    ax.set_ylim(0, 60)
    ax.text(0.6, 4, f"Jump at zero: {100*r['estimate']:+.1f} points\n95% CI {100*r['ci_lo']:.1f} to {100*r['ci_hi']:.1f}",
            fontsize=9)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    save(fig, out, "figure1_close_contests")


def fig2(out):
    g = json.load(open(P / "linked_rivals.json", encoding="utf-8"))["groups"]
    rows = [("No link (150,493 pairs)", "no_link"), ("Any link (501)", "any_registry_or_contact"),
            ("Shared owner (123)", "owner"), ("Owner of one, signatory of the other (131)", "owner_signatory_mixed"),
            ("Shared signatory (83)", "signatory"), ("Shared bid contact (318)", "contact")]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
    for ax, (key, title) in zip(axes, (("k_both", "Both firms named in any decision"),
                                       ("k_same", "Both firms named in the same decision"))):
        for i, (lab, gk) in enumerate(rows[::-1]):
            d = g[gk]
            k, n = d[key], d["n"]
            if key == "k_same" and SAME is not None:      # v2: same decision on the normalized key
                k = SAME[{"any_registry_or_contact": "any_link"}.get(gk, gk)]["same_decision_normalized"]
            lo, hi = wilson(k, n)
            ax.plot([100 * lo, 100 * hi], [i, i], color="black", linewidth=1)
            ax.plot(100 * k / n, i, "o", color="black" if gk != "no_link" else "white", markeredgecolor="black", markersize=5)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Share of pairs (%)")
        ax.set_xlim(0, 25)
    axes[0].set_yticks(range(len(rows)))
    axes[0].set_yticklabels([r[0] for r in rows[::-1]])
    save(fig, out, "figure2_linked_rivals")


def fig4(out):
    """Excess spending concentration above regional peers, by buyer group (the buyer-side study's reported values)."""
    groups = [("Central ministries", 365), ("Municipal enterprises, hospitals", 1181),
              ("City councils, municipal departments", 1228)]   # labels as on the presentation
    fig, ax = plt.subplots(figsize=(6.2, 2.4))
    for i, (lab, v) in enumerate(groups):
        ax.barh(i, v, color="0.55", edgecolor="black", height=0.55)
        ax.text(v + 25, i, f"+{v:,}", va="center", fontsize=9)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([g[0] for g in groups])
    ax.set_xlim(0, 1450)
    ax.set_xlabel("Excess HHI above regional peers in the same sector (points)")
    save(fig, out, "figure4_buyer_concentration")


SAME = None


def fig3(out):
    o = json.load(open(P / "outsider_contests.json", encoding="utf-8"))
    fe = json.load(open(P / "outsider_firm_fe.json", encoding="utf-8"))
    m = o["res1178"]["rank1_disq"]
    rows = [
        ("Main estimate, 3.1% bandwidth", m["h0.031"]),
        ("1% bandwidth", m["h0.01"]), ("10% bandwidth", m["h0.1"]),
        ("Within 1%, same firm (firm fixed effects)", fe["firm_fe"]),
        ("Within 1%, same buyer (buyer fixed effects)", fe["buyer_fe"]),
        ("Sealed pre-auction bids as the running variable", o["sealed_running_variable"]["res1178"]),
        ("Outsider with no earlier award anywhere", o["by_outsider_experience"]["0-0"]),
        ("Outsider with 100+ earlier awards elsewhere", o["by_outsider_experience"]["100-plus"]),
        ("Before the invasion, 2020-22 (sorting likely)", o["periods"]["prewar"]["rank1_disq"]),
        ("2026, after the original data were sealed", o["periods"]["y2026"]["rank1_disq"]),
        ("Placebo: experienced vs inexperienced outsiders", o["experience_placebo"]["res1178"]),
        ("Placebo cutoff at -4%", o["placebo_cutoffs"]["-0.04"]),
        ("Placebo cutoff at +4%", o["placebo_cutoffs"]["+0.04"]),
    ]
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for i, (lab, r) in enumerate(rows[::-1]):
        ax.plot([100 * r["ci_lo"], 100 * r["ci_hi"]], [i, i], color="black", linewidth=1)
        ax.plot(100 * r["estimate"], i, "s", color="black", markersize=4)
    ax.axvline(0, color="grey", linewidth=0.8, linestyle="--")
    ax.axvline(20.4, color="grey", linewidth=0.8, linestyle=":")
    ax.text(20.6, len(rows) - 0.4, "original estimate, 20.4", fontsize=8, color="black")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows[::-1]], fontsize=9)
    ax.set_xlabel("Difference in the disqualification rate of the cheapest bid, outsider minus incumbent (points)")
    save(fig, out, "figure3_robustness")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    if "--normalized-key" in sys.argv:                 # v2 onward: same-decision counts on the corrected key
        SAME = json.load(open(P / "same_decision_key.json", encoding="utf-8"))["groups"]
    fig1(out)
    fig2(out)
    fig3(out)
    fig4(out)
    print("figures ->", out)
