# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""How spread out is each buyer's business: the professor's distribution, 5 November meeting.

The professor's picture: take a buyer's contracts and ask how many different companies
got them. At one end every contract goes to a different firm; at the other end every
contract goes to the same firm, which "looks bad", though sometimes there is a good
reason. buyer_favouritism.py already answers the sharper version ("beyond what you would
expect", using the supplier's record at other buyers). This script draws the plain
distribution itself and then asks how much of it is innocent:

  1. THE DISTRIBUTION. For every buyer with 20+ awarded contested lots (2+ bidders) in a
     period: the top supplier's share of those lots, the number of different winners per
     100 lots, and a concentration index (HHI). Pre-war vs wartime, split at 24 February
     2022. All lots (single-bidder included) are shown too, because a lot nobody else bid
     on is not a choice the buyer made.

  2. HOW MUCH IS JUST A SMALL MARKET. Matt's point: some buyers only ever see a handful of
     firms. Concentration by the number of different firms that bid at the buyer.

  3. CONCENTRATED IS NOT THE SAME AS FAVOURED. Of the concentrated buyers, how many have
     a supplier that the favouritism test flags (wins at least twice what it wins
     elsewhere)? Read from data/gold/buyer_supplier_favouritism.csv, so run
     buyer_favouritism first.

  4. THE OUTSIDE CHECK. DASU audits buyers. Within buyers whose top supplier holds half or
     more of their contested lots: are tenders won by that top supplier flagged
     corruptionAwarded more often than tenders the same buyers awarded to anyone else?

Everything is aggregated inside Snowflake against MC_V_LOT_BIDS_UNMASKED (masked
martial-law tenders removed); only one row per buyer and period comes back.

Outputs in data/gold/: buyer_spread.csv (one row per buyer, period and scope; buyer and
supplier EDRPOU codes only, no names of people), buyer_spread.txt (the printed summary).

    py -3.12 analysis/run.py buyer_spread        needs build_lot_bids and buyer_favouritism
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import numpy as np
import pandas as pd
import snowflake.connector
from scipy.stats import chi2, fisher_exact

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"   # masked (zeroed) tenders removed
INVASION = "2022-02-24"
MIN_LOTS = 20        # a buyer needs 20 awarded lots in a period before its spread means much
CONC = 0.5           # "concentrated": the top supplier holds half or more of the lots

# one row per lot: lot fields repeat on every bid row of MC_LOT_BIDS
LOTS = f"""
lots AS (
    SELECT tid, lot_id, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(event_date) AS event_date,
           ANY_VALUE(winner) AS winner, ANY_VALUE(n_bidders) AS n_bidders
    FROM {LB} WHERE buyer_id IS NOT NULL GROUP BY 1, 2
)"""

# ---------------------------------------------------------------------------- 1-3
SQL_SPREAD = f"""
WITH {LOTS},
tagged AS (
    SELECT buyer_id, winner, n_bidders, IFF(event_date < '{INVASION}', 'prewar', 'war') AS period
    FROM lots WHERE winner IS NOT NULL
    UNION ALL
    SELECT buyer_id, winner, n_bidders, 'all years' FROM lots WHERE winner IS NOT NULL
),
scoped AS (
    SELECT buyer_id, period, 'contested' AS scope, winner FROM tagged WHERE n_bidders >= 2
    UNION ALL
    SELECT buyer_id, period, 'all lots', winner FROM tagged
),
cnt AS (SELECT buyer_id, period, scope, winner, COUNT(*) AS lots
        FROM scoped GROUP BY 1, 2, 3, 4),
agg AS (
    SELECT buyer_id, period, scope, SUM(lots) AS n_lots, COUNT(*) AS n_winners,
           MAX(lots) AS top_lots, SUM(lots * lots) AS sumsq
    FROM cnt GROUP BY 1, 2, 3
    HAVING SUM(lots) >= {MIN_LOTS}
),
top AS (
    SELECT buyer_id, period, scope, winner AS top_winner FROM cnt
    QUALIFY ROW_NUMBER() OVER (PARTITION BY buyer_id, period, scope
                               ORDER BY lots DESC, winner) = 1
),
firms AS (                -- different firms that bid on the buyer's contested lots
    SELECT buyer_id, IFF(event_date < '{INVASION}', 'prewar', 'war') AS period,
           COUNT(DISTINCT edrpou) AS n_firms
    FROM {LB} WHERE n_bidders >= 2 AND buyer_id IS NOT NULL GROUP BY 1, 2
    UNION ALL
    SELECT buyer_id, 'all years', COUNT(DISTINCT edrpou)
    FROM {LB} WHERE n_bidders >= 2 AND buyer_id IS NOT NULL GROUP BY 1
)
SELECT a.buyer_id, a.period, a.scope, a.n_lots, a.n_winners, a.top_lots, a.sumsq,
       t.top_winner, f.n_firms
FROM agg a
JOIN top t ON t.buyer_id = a.buyer_id AND t.period = a.period AND t.scope = a.scope
LEFT JOIN firms f ON f.buyer_id = a.buyer_id AND f.period = a.period
"""

# ---------------------------------------------------------------------------- 4
# Same DASU fields as buyer_favouritism.py section D. Codes stop in late 2024, so the
# corruptionAwarded rate only uses monitorings that carry codes.
SQL_DASU = f"""
WITH {LOTS},
aw AS (SELECT DISTINCT tid, buyer_id, winner FROM lots
       WHERE winner IS NOT NULL AND n_bidders >= 2),
cnt AS (SELECT buyer_id, winner, COUNT(*) AS lots FROM lots
        WHERE winner IS NOT NULL AND n_bidders >= 2 GROUP BY 1, 2),
conc AS (SELECT buyer_id, MAX(lots) / SUM(lots) AS top_share
         FROM cnt GROUP BY 1 HAVING SUM(lots) >= {MIN_LOTS}),
top AS (SELECT buyer_id, winner AS top_winner FROM cnt
        QUALIFY ROW_NUMBER() OVER (PARTITION BY buyer_id ORDER BY lots DESC, winner) = 1),
t AS (SELECT a.tid,
             ANY_VALUE(CASE WHEN c.top_share >= {CONC} THEN 'concentrated'
                            WHEN c.top_share >= 0.25 THEN 'middle'
                            ELSE 'spread' END) AS band,
             MAX(IFF(a.winner = tp.top_winner, 1, 0)) AS top_won
      FROM aw a JOIN conc c ON c.buyer_id = a.buyer_id
      JOIN top tp ON tp.buyer_id = a.buyer_id
      GROUP BY 1),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT,
                     COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0))
                 AS wrong_winner
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS GROUP BY 1)
SELECT t.band, t.top_won, COUNT(*) AS tenders, COUNT(m.tid) AS audited,
       COALESCE(SUM(m.coded), 0) AS coded, COALESCE(SUM(m.wrong_winner), 0) AS wrong_winner
FROM t LEFT JOIN m ON m.tid = t.tid
GROUP BY 1, 2
"""


def run(cur, name, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    cols = [c[0].lower() for c in cur.description]
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    return pd.DataFrame(rows, columns=cols)


def bands(share):
    return pd.cut(share, [0, 0.10, 0.25, 0.50, 0.75, 1.0001], right=False,
                  labels=["under 10%", "10-25%", "25-50%", "50-75%", "75% or more"])


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    fav_path = GOLD / "buyer_supplier_favouritism.csv"
    if not fav_path.exists():
        raise SystemExit(f"missing {fav_path}: run buyer_favouritism first")

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_buyer_spread")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark buyer spread (read-only)'")
        s = run(cur, "spread per buyer", SQL_SPREAD)
        d = run(cur, "DASU by concentration", SQL_DASU)
    finally:
        conn.close()

    for col in ("n_lots", "n_winners", "top_lots", "sumsq", "n_firms"):
        s[col] = pd.to_numeric(s[col])
    s["top_share"] = s["top_lots"] / s["n_lots"]
    s["hhi"] = s["sumsq"] / s["n_lots"] ** 2
    s["winners_per_100"] = 100 * s["n_winners"] / s["n_lots"]
    s.to_csv(GOLD / "buyer_spread.csv", index=False)

    say("=" * 78)
    say("HOW SPREAD OUT IS EACH BUYER'S BUSINESS? (the professor's distribution)")
    say("=" * 78)
    say(f"buyers with {MIN_LOTS}+ awarded lots in the period; masked tenders excluded")

    # ------------------------------------------------------------------ 1
    for scope in ("contested", "all lots"):
        say(f"\n{scope.upper()} lots" + (" (2+ bidders: the buyer had a choice)"
                                         if scope == "contested" else
                                         " (single-bidder lots included)"))
        say(f"  {'':<26}{'buyers':>8}{'median lots':>13}{'median top':>12}"
            f"{'top 50%+':>10}{'top 75%+':>10}{'winners/100':>13}")
        for per in ("prewar", "war", "all years"):
            g = s[(s["scope"] == scope) & (s["period"] == per)]
            if not len(g):
                continue
            say(f"  {per:<26}{len(g):>8,}{g['n_lots'].median():>13,.0f}"
                f"{g['top_share'].median():>12.1%}{(g['top_share'] >= 0.5).mean():>10.1%}"
                f"{(g['top_share'] >= 0.75).mean():>10.1%}{g['winners_per_100'].median():>13.1f}")

    say("\n  the distribution, contested lots: share of buyers by the top supplier's share")
    say(f"  {'top supplier holds':<22}" + "".join(f"{p:>12}" for p in ("prewar", "war")))
    tab = {}
    for per in ("prewar", "war"):
        g = s[(s["scope"] == "contested") & (s["period"] == per)]
        tab[per] = bands(g["top_share"]).value_counts(normalize=True).sort_index()
    for lab in tab["prewar"].index:
        say(f"  {lab:<22}" + "".join(f"{tab[p].get(lab, 0):>12.1%}" for p in ("prewar", "war")))

    # ------------------------------------------------------------------ 2
    w = s[(s["scope"] == "contested") & (s["period"] == "all years")].copy()
    say("\n  is it just a small market? contested lots, all years, by how many different")
    say("  firms ever bid at the buyer:")
    w["market"] = pd.cut(w["n_firms"], [0, 5, 20, 100, np.inf],
                         labels=["5 or fewer", "6-20", "21-100", "over 100"])
    say(f"  {'firms that bid':<18}{'buyers':>8}{'median top':>12}{'top 50%+':>10}")
    for lab, g in w.groupby("market", observed=True):
        say(f"  {str(lab):<18}{len(g):>8,}{g['top_share'].median():>12.1%}"
            f"{(g['top_share'] >= 0.5).mean():>10.1%}")
    rho = w[["n_firms", "top_share"]].corr(method="spearman").iloc[0, 1]
    say(f"  rank correlation, firms that bid vs top supplier's share: {rho:.2f}")

    # ------------------------------------------------------------------ 3
    fav = pd.read_csv(fav_path, dtype={"buyer_id": str, "edrpou": str})
    fav["favoured"] = fav["favoured"].astype(str).str.lower().eq("true")
    fav_rel = set(zip(fav.loc[fav["favoured"], "buyer_id"], fav.loc[fav["favoured"], "edrpou"]))
    fav_buyers = {b for b, _ in fav_rel}
    judged = set(zip(fav["buyer_id"], fav["edrpou"]))   # relationships the test could judge
    pairs = list(zip(w["buyer_id"], w["top_winner"]))
    w["top_tested"] = [p in judged for p in pairs]
    w["top_favoured"] = [p in fav_rel for p in pairs]
    w["any_favoured"] = w["buyer_id"].isin(fav_buyers)
    conc = w[w["top_share"] >= CONC]
    rest = w[w["top_share"] < CONC]
    say(f"\n  concentrated buyers (top supplier holds {CONC:.0%}+ of contested lots, all years): "
        f"{len(conc):,} of {len(w):,}")
    say(f"    top supplier could be tested for favouritism (10+ bids here and elsewhere): "
        f"{int(conc['top_tested'].sum()):,}")
    if conc["top_tested"].sum():
        k = int(conc["top_favoured"].sum()); n = int(conc["top_tested"].sum())
        say(f"    ...and the test flags it as favoured: {k:,} ({k / n:.1%})")
    say(f"    concentrated buyers with any favoured supplier: {int(conc['any_favoured'].sum()):,} "
        f"({conc['any_favoured'].mean():.1%}); other buyers: {rest['any_favoured'].mean():.1%}")
    say(f"    buyers with a favoured supplier that are concentrated: "
        f"{int(w.loc[w['any_favoured'], 'top_share'].ge(CONC).sum()):,} of "
        f"{int(w['any_favoured'].sum()):,} (of the {len(fav_buyers):,} favoured buyers, "
        f"{len(fav_buyers & set(w['buyer_id'])):,} have {MIN_LOTS}+ contested lots)")

    # ------------------------------------------------------------------ 4
    for col in ("top_won", "tenders", "audited", "coded", "wrong_winner"):
        d[col] = pd.to_numeric(d[col]).astype(int)
    say("\n  DASU check, contested tenders, by how concentrated the buyer is:")
    say(f"  {'buyer':<14}{'won by':<14}{'tenders':>9}{'audited':>9}{'coded':>7}"
        f"{'wrong winner':>14}")
    for band in ("concentrated", "middle", "spread"):
        for tw, lab in ((1, "top supplier"), (0, "anyone else")):
            r = d[(d["band"] == band) & (d["top_won"] == tw)]
            if not len(r):
                continue
            r = r.iloc[0]
            say(f"  {band:<14}{lab:<14}{r['tenders']:>9,}{r['audited'] / r['tenders']:>9.2%}"
                f"{r['coded']:>7,}{r['wrong_winner'] / max(r['coded'], 1):>14.1%}")
    # top supplier vs anyone else at the same kind of buyer, band by band, then pooled
    # across bands with a Cochran-Mantel-Haenszel test so buyer type cannot drive it
    strata = []
    for band in ("concentrated", "middle", "spread"):
        c1 = d[(d["band"] == band) & (d["top_won"] == 1)]
        c0 = d[(d["band"] == band) & (d["top_won"] == 0)]
        if not (len(c1) and len(c0)):
            continue
        r1, r0 = c1.iloc[0], c0.iloc[0]
        a, b = r1["wrong_winner"], r1["coded"] - r1["wrong_winner"]
        c, e = r0["wrong_winner"], r0["coded"] - r0["wrong_winner"]
        _, pa = fisher_exact([[r1["audited"], r1["tenders"] - r1["audited"]],
                              [r0["audited"], r0["tenders"] - r0["audited"]]])
        _, pw = fisher_exact([[a, b], [c, e]])
        say(f"  {band} buyers, top supplier vs anyone else: p (audited) = {pa:.2g}; "
            f"p (wrong winner) = {pw:.2g}")
        strata.append((a, b, c, e))
    if strata:
        st = np.array(strata, dtype=float)
        a, b, c, e = st.T
        n = a + b + c + e
        ea = (a + b) * (a + c) / n
        va = (a + b) * (c + e) * (a + c) * (b + e) / (n ** 2 * (n - 1))
        chi = (abs(a.sum() - ea.sum()) - 0.5) ** 2 / va.sum()
        mh_or = (a * e / n).sum() / (b * c / n).sum()
        say(f"  pooled over the three bands (Mantel-Haenszel): odds ratio {mh_or:.2f}, "
            f"p = {chi2.sf(chi, 1):.2g}")
    by_band = d.groupby("band")[["tenders", "audited", "coded", "wrong_winner"]].sum()
    if {"concentrated", "spread"} <= set(by_band.index):
        a, b = by_band.loc["concentrated"], by_band.loc["spread"]
        _, pb = fisher_exact([[a["wrong_winner"], a["coded"] - a["wrong_winner"]],
                              [b["wrong_winner"], b["coded"] - b["wrong_winner"]]])
        say(f"  concentrated vs spread buyers, wrong-winner rate among coded audits: "
            f"{a['wrong_winner'] / max(a['coded'], 1):.1%} vs "
            f"{b['wrong_winner'] / max(b['coded'], 1):.1%}, p = {pb:.2g}")

    (GOLD / "buyer_spread.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote buyer_spread.csv, buyer_spread.txt in {GOLD}")


if __name__ == "__main__":
    main()
