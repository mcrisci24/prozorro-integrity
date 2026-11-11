# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""How much of Ukrainian public procurement is actually adjudicated as anything?

Two questions from the meeting, which are the same question asked from both ends.

"Out of total bids, what percentage are actually corruption convictions?"

"Is Ukrainian business just operating differently, or are 99% of companies corrupt?"

The second is the one that decides how every result in this project should be written. If
adjudicated misconduct touches a large share of the market, then a screen that flags firms
is describing the norm and the interesting question is structural. If it touches a small
share, a screen is picking out a minority and the language of detection is appropriate.

Three denominators are reported, because the answer differs by an order of magnitude
depending on which one is used, and quoting the wrong one is how a modest number becomes
a headline. Firms, lot-bids, and money.

A caution that belongs on every line. These are rates of BEING CAUGHT, not rates of
misconduct. AMCU opens cases where it has a complaint or a referral, DASU monitors a
selected slice, and the unaudited remainder is unlabelled rather than clean. Each figure
below is a floor on misconduct and a direct measurement only of enforcement.

Read-only, local.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


from pathlib import Path

import pandas as pd

HERE = AMCU
def main() -> None:
    econ = pd.read_csv(HERE / "firm_econ_single_lot.csv", dtype={"edrpou": str})
    econ["edrpou"] = econ["edrpou"].str.strip()
    econ = econ[econ["edrpou"].notna() & (econ["edrpou"] != "")].drop_duplicates("edrpou")

    a = pd.read_csv(HERE / "amcu_decisions_court.csv", dtype=str)
    a["code"] = a["code"].str.strip()
    sanctioned = set(a["code"].dropna())
    econ["sanctioned"] = econ["edrpou"].isin(sanctioned)

    n_firms = len(econ)
    n_san = int(econ["sanctioned"].sum())
    bids = econ["n_bids"].sum()
    bids_san = econ.loc[econ["sanctioned"], "n_bids"].sum()
    wins = econ["n_wins"].sum()
    wins_san = econ.loc[econ["sanctioned"], "n_wins"].sum()
    val = econ["won_value"].sum()
    val_san = econ.loc[econ["sanctioned"], "won_value"].sum()

    print("=" * 72)
    print("HOW MUCH OF THE BIDDING POPULATION HAS AN ADJUDICATED AMCU FINDING")
    print("=" * 72)
    print(f"\n  denominator: the {n_firms:,} firms in the screened population")
    print(f"  {'measure':<34}{'sanctioned':>14}{'total':>16}{'share':>9}")
    print(f"  {'firms':<34}{n_san:>14,}{n_firms:>16,}{n_san / n_firms:>8.1%}")
    print(f"  {'lot-bids placed':<34}{bids_san:>14,}{bids:>16,}{bids_san / bids:>8.1%}")
    print(f"  {'lots won':<34}{wins_san:>14,}{wins:>16,}{wins_san / wins:>8.1%}")
    print(f"  {'UAH won':<34}{val_san / 1e9:>13.1f}b{val / 1e9:>15.1f}b"
          f"{val_san / val:>8.1%}")

    print(f"\n  Note the spread. Sanctioned firms are {n_san / n_firms:.1%} of firms but")
    print(f"  {bids_san / bids:.1%} of bids and {val_san / val:.1%} of money won. They are")
    print(f"  bigger and far more active than the median bidder, which is why a count of")
    print(f"  firms and a share of spending are not interchangeable.")

    # Scale factor: how much busier is a sanctioned firm?
    mb_s = econ.loc[econ["sanctioned"], "n_bids"].median()
    mb_n = econ.loc[~econ["sanctioned"], "n_bids"].median()
    mv_s = econ.loc[econ["sanctioned"], "won_value"].median()
    mv_n = econ.loc[~econ["sanctioned"], "won_value"].median()
    print(f"\n  median lot-bids   : sanctioned {mb_s:,.0f} vs others {mb_n:,.0f} "
          f"({mb_s / mb_n:.1f}x)")
    print(f"  median UAH won    : sanctioned {mv_s:,.0f} vs others {mv_n:,.0f} "
          f"({mv_s / max(mv_n, 1):.1f}x)")

    print("\n" + "=" * 72)
    print("ARE 99% OF COMPANIES CORRUPT?")
    print("=" * 72)
    print(f"\n  On the only adjudicated evidence available, no, not remotely.")
    print(f"  {1 - n_san / n_firms:.1%} of the firms in this population have never had an")
    print(f"  AMCU bid-rigging finding against them, and {1 - val_san / val:.1%} of the")
    print(f"  money went to firms that have never had one.")
    print(f"\n  But that is a rate of being caught, not a rate of conduct. AMCU opens")
    print(f"  cases on complaint or referral, so the register is a sample of detected")
    print(f"  and proven collusion, selected on detection. The honest statement is a")
    print(f"  floor: at least {n_san / n_firms:.1%} of bidding firms, accounting for at")
    print(f"  least {val_san / val:.1%} of awarded value, have an adjudicated finding.")

    rows = [{"denominator": "firms", "sanctioned": n_san, "total": n_firms,
             "share": n_san / n_firms},
            {"denominator": "lot-bids placed", "sanctioned": int(bids_san),
             "total": int(bids), "share": bids_san / bids},
            {"denominator": "lots won", "sanctioned": int(wins_san), "total": int(wins),
             "share": wins_san / wins},
            {"denominator": "UAH won", "sanctioned": float(val_san), "total": float(val),
             "share": val_san / val}]
    pd.DataFrame(rows).to_csv(HERE / "base_rates.csv", index=False)
    print("\nwrote base_rates.csv")


if __name__ == "__main__":
    main()
