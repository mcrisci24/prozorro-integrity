# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Which buyers favour which suppliers, and which buyers award most to the 188 pairs.

From the 5 November meeting. The professor's idea was to look for a contracting officer
who picks the same company over and over, beyond what you would expect. We work at the
level of the BUYER (the government body or state company), not the individual officer:
the officer-level version is officer_favouritism.py (rule 8 now allows names).

Three questions, each answered inside Snowflake against MC_LOT_BIDS (build_lot_bids.py),
so only small aggregated tables come back:

  A. WHO AWARDS TO THE 188 PAIRS. Per buyer: how many lots it awarded to a firm in one of
     the 188 shared-owner pairs, how many of its lots had both firms of a pair bidding,
     and how often one of the two then won. Split 2020-2022 (the window the pairs were
     found in) and 2023 onwards (do they keep winning after?).

  B. FAVOURITISM BEYOND WHAT YOU WOULD EXPECT. The naive measure, "this buyer gives 40% of
     its contracts to one firm", punishes small markets where one firm is the only real
     supplier, which was Matt's objection. So the baseline is the supplier itself: how it
     does at every OTHER buyer, adjusted for how crowded each lot was. A firm that wins one
     lot in two everywhere is not favoured when it wins one in two here. A firm that wins
     one in ten elsewhere and one in two here is. Then the check that makes it worth
     anything: are firms AMCU found guilty of bid rigging over-represented among the
     favoured relationships? That is the same test the 8.4x passed.

  C. DO BUYERS PICK THE CHEAPEST OR THE FAMILIAR? Every competitive bid, sorted by whether
     it was the lowest price on its lot and whether the bidder had already won from this
     buyer before. A teammate's idea: a classifier that predicts the winner from track
     record rather than price. Split before and after the full-scale invasion
     (24 February 2022), which also answers the pre-war vs wartime question from Roman.

Outputs in data/gold/: buyer_pair_awards.csv, buyer_supplier_favouritism.csv,
buyer_favouritism_cells.csv, buyer_favouritism.txt (the printed summary).

    py -3.12 analysis/run.py buyer_favouritism        needs build_lot_bids first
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
from scipy.stats import fisher_exact, poisson
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"   # masked (zeroed) tenders removed
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
AMCU = "PROZORRO.DEV.MC_V_AMCU_FIRMS"
INVASION = "2022-02-24"
MIN_BIDS = 10        # a buyer-supplier relationship needs 10 competitive bids to judge

# ---------------------------------------------------------------------------- A
SQL_A = f"""
WITH pf AS (SELECT firm_a AS edrpou FROM {PAIRS} UNION SELECT firm_b FROM {PAIRS}),
lots AS (                               -- one row per lot; lot fields repeat on every bid
    SELECT tid, lot_id, ANY_VALUE(event_date) AS event_date,
           ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(buyer_name) AS buyer_name,
           ANY_VALUE(buyer_region) AS buyer_region, ANY_VALUE(buyer_kind) AS buyer_kind,
           ANY_VALUE(winner) AS winner, ANY_VALUE(award_amount) AS award_amount
    FROM {LB} GROUP BY 1, 2
),
staged AS (                             -- lots where both firms of a shared-owner pair bid
    SELECT DISTINCT a.tid, a.lot_id, p.firm_a, p.firm_b
    FROM {LB} a
    JOIN {LB} b ON b.tid = a.tid AND b.lot_id = a.lot_id
    JOIN {PAIRS} p ON p.firm_a = a.edrpou AND p.firm_b = b.edrpou
),
staged_lot AS (                         -- one row per lot, however many pairs met on it
    SELECT s.tid, s.lot_id,
           MAX(IFF(l.winner IN (s.firm_a, s.firm_b), 1, 0)) AS pair_won
    FROM staged s JOIN lots l ON l.tid = s.tid AND l.lot_id = s.lot_id
    GROUP BY 1, 2
),
pairs_met AS (                          -- distinct pairs seen at each buyer
    SELECT l.buyer_id, IFF(l.event_date < '2023-01-01', '2020-2022', '2023+') AS period,
           COUNT(DISTINCT s.firm_a || s.firm_b) AS pairs_met
    FROM staged s JOIN lots l ON l.tid = s.tid AND l.lot_id = s.lot_id
    GROUP BY 1, 2
),
per_buyer AS (
    SELECT l.buyer_id, ANY_VALUE(l.buyer_name) AS buyer_name,
           ANY_VALUE(l.buyer_region) AS region, ANY_VALUE(l.buyer_kind) AS kind,
           IFF(l.event_date < '2023-01-01', '2020-2022', '2023+') AS period,
           COUNT_IF(l.winner IS NOT NULL)                  AS lots_awarded,
           COUNT_IF(pf.edrpou IS NOT NULL)                 AS lots_to_pair_firms,
           SUM(IFF(pf.edrpou IS NOT NULL, l.award_amount, 0)) AS value_to_pair_firms,
           COUNT(DISTINCT pf.edrpou)                       AS pair_firms_paid,
           COUNT_IF(s.tid IS NOT NULL)                     AS lots_both_bid,
           COUNT_IF(s.pair_won = 1)                        AS lots_both_bid_one_won
    FROM lots l
    LEFT JOIN pf ON pf.edrpou = l.winner
    LEFT JOIN staged_lot s ON s.tid = l.tid AND s.lot_id = l.lot_id
    WHERE l.buyer_id IS NOT NULL
    GROUP BY l.buyer_id, period
)
SELECT p.*, COALESCE(m.pairs_met, 0) AS pairs_met
FROM per_buyer p
LEFT JOIN pairs_met m ON m.buyer_id = p.buyer_id AND m.period = p.period
WHERE p.lots_to_pair_firms > 0 OR p.lots_both_bid > 0
"""

# ---------------------------------------------------------------------------- B
# inv_n is 1 / bidders on the lot: the win chance of a bidder no better than its rivals.
# Summed over a supplier's bids it is the number of wins "par" would give it, so
# wins / sum(inv_n) is how much better than par the supplier does, and comparing that
# here vs elsewhere is the favouritism measure.
SQL_B = f"""
WITH comp AS (
    SELECT buyer_id, edrpou, winner, 1.0 / n_bidders AS inv_n,
           IFF(event_date < '{INVASION}', 'prewar', 'war') AS period
    FROM {LB}
    WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL
),
bs AS (
    SELECT buyer_id, edrpou, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins,
           SUM(inv_n) AS par
    FROM comp GROUP BY 1, 2
),
tot AS (SELECT edrpou, SUM(bids) AS bids_all, SUM(wins) AS wins_all, SUM(par) AS par_all
        FROM bs GROUP BY 1)
SELECT bs.buyer_id, bs.edrpou, bs.bids, bs.wins, bs.par,
       t.bids_all - bs.bids AS bids_else, t.wins_all - bs.wins AS wins_else,
       t.par_all - bs.par AS par_else,
       (a.edrpou IS NOT NULL) AS amcu,
       (pf.edrpou IS NOT NULL) AS pair_firm
FROM bs JOIN tot t ON t.edrpou = bs.edrpou
LEFT JOIN {AMCU} a ON a.edrpou = bs.edrpou
LEFT JOIN (SELECT firm_a AS edrpou FROM {PAIRS} UNION SELECT firm_b FROM {PAIRS}) pf
       ON pf.edrpou = bs.edrpou
WHERE bs.bids >= {MIN_BIDS} AND t.bids_all - bs.bids >= {MIN_BIDS}
"""

SQL_BUYERS = f"""
SELECT buyer_id, ANY_VALUE(buyer_name), ANY_VALUE(buyer_region), ANY_VALUE(buyer_kind),
       COUNT(DISTINCT tid || lot_id)
FROM {LB} WHERE buyer_id IS NOT NULL GROUP BY 1
"""

# ---------------------------------------------------------------------------- C
# Only lots where every bidder has a price, so "lowest" means something. prior_wins is
# the bidder's earlier wins from this same buyer (strictly earlier rows by date), which
# is the "known to the buyer" measure; prior_all is its earlier wins from anyone, a size
# proxy, so familiarity is not just bigness.
SQL_C = f"""
WITH priced AS (
    SELECT * FROM {LB}
    WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL
    QUALIFY COUNT(amount) OVER (PARTITION BY tid, lot_id) = n_bidders
),
f AS (
    SELECT IFF(event_date < '{INVASION}', 'prewar', 'war') AS period,
           IFF(amount = MIN(amount) OVER (PARTITION BY tid, lot_id), 1, 0) AS lowest,
           COALESCE(SUM(IFF(winner = edrpou, 1, 0)) OVER (
               PARTITION BY buyer_id, edrpou ORDER BY event_date
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_wins,
           COALESCE(SUM(IFF(winner = edrpou, 1, 0)) OVER (
               PARTITION BY edrpou ORDER BY event_date
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS prior_all,
           n_bidders, IFF(winner = edrpou, 1, 0) AS won
    FROM priced
)
SELECT period, lowest,
       CASE WHEN prior_wins = 0 THEN '0' WHEN prior_wins <= 2 THEN '1-2'
            WHEN prior_wins <= 9 THEN '3-9' ELSE '10+' END AS known,
       CASE WHEN prior_all = 0 THEN '0' WHEN prior_all <= 9 THEN '1-9'
            WHEN prior_all <= 99 THEN '10-99' ELSE '100+' END AS size,
       CASE WHEN n_bidders = 2 THEN '2' WHEN n_bidders = 3 THEN '3'
            WHEN n_bidders <= 5 THEN '4-5' ELSE '6+' END AS bidders,
       COUNT(*) AS bids, SUM(won) AS wins
FROM f GROUP BY 1, 2, 3, 4, 5
"""


# ---------------------------------------------------------------------------- D
# Favouritism is the BUYER's behaviour, so the fair outside check is DASU, which audits
# buyers (AMCU judges bidders). Among tenders at buyers with a favoured supplier: are the
# ones the favoured supplier won audited more often, and when audited, does DASU more
# often record corruptionAwarded ("the winner should have been rejected")? Codes stop in
# late 2024, so the second rate only uses monitorings that carry codes.
SQL_D = f"""
WITH fav (buyer_id, edrpou) AS (SELECT * FROM VALUES {{values}}),
wins AS (SELECT DISTINCT tid, buyer_id, winner FROM {LB}
         WHERE winner = edrpou AND n_bidders >= 2
           AND buyer_id IN (SELECT buyer_id FROM fav)),
t AS (SELECT w.tid, MAX(IFF(f.edrpou IS NOT NULL, 1, 0)) AS favoured
      FROM wins w LEFT JOIN fav f ON f.buyer_id = w.buyer_id AND f.edrpou = w.winner
      GROUP BY 1),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS violation,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT,
                     COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0))
                 AS wrong_winner
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS GROUP BY 1)
SELECT t.favoured, COUNT(*) AS tenders, COUNT(m.tid) AS audited,
       COALESCE(SUM(m.violation), 0) AS violation, COALESCE(SUM(m.coded), 0) AS coded,
       COALESCE(SUM(m.wrong_winner), 0) AS wrong_winner
FROM t LEFT JOIN m ON m.tid = t.tid
GROUP BY 1
"""


def run(cur, name, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    cols = [c[0].lower() for c in cur.description]
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    return pd.DataFrame(rows, columns=cols)


def score(b):
    """The favouritism test on the buyer-supplier table, in place. See section B."""
    for col in ("bids", "wins", "par", "bids_else", "wins_else", "par_else"):
        b[col] = pd.to_numeric(b[col])
    # how much better than par the supplier does elsewhere, applied to its lots here
    strength_else = (b["wins_else"] + 0.5) / (b["par_else"] + 0.5)
    b["expected"] = strength_else * b["par"]
    b["ratio"] = b["wins"] / b["expected"].clip(lower=0.5)
    b["p"] = poisson.sf(b["wins"] - 1, b["expected"].clip(lower=1e-9))
    b["q"] = bh(b["p"])
    b["favoured"] = (b["q"] < 0.01) & (b["ratio"] >= 2)
    return b


def favoured_pairs(b):
    """(buyer, supplier) codes of the favoured relationships, for the DASU check."""
    s = score(b.copy())
    ok = s["favoured"] & s["buyer_id"].str.fullmatch(r"\d{8,10}") & s["edrpou"].str.fullmatch(r"\d{8,10}")
    return list(zip(s.loc[ok, "buyer_id"], s.loc[ok, "edrpou"]))


def bh(p):
    """Benjamini-Hochberg: with ~100k relationships tested, some p < 0.001 by luck."""
    p = np.asarray(p)
    order = np.argsort(p)
    ranked = p[order] * len(p) / (np.arange(len(p)) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(q)
    out[order] = np.minimum(q, 1)
    return out


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_buyer_favouritism")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark buyer favouritism (read-only)'")
        a = run(cur, "A pair awards by buyer", SQL_A)
        b = run(cur, "B buyer-supplier", SQL_B)
        buyers = run(cur, "buyers", SQL_BUYERS)
        c = run(cur, "C cells", SQL_C)
        b_tmp = favoured_pairs(b)
        values = ", ".join(f"('{x}', '{y}')" for x, y in b_tmp)
        d = run(cur, "D DASU check", SQL_D.format(values=values)) if b_tmp else None
    finally:
        conn.close()
    buyers.columns = ["buyer_id", "buyer_name", "region", "kind", "lots"]
    buyers["lots"] = pd.to_numeric(buyers["lots"])

    # ------------------------------------------------------------------ A
    for col in a.columns[5:]:
        a[col] = pd.to_numeric(a[col])
    a.to_csv(GOLD / "buyer_pair_awards.csv", index=False)
    say("=" * 78)
    say("A. WHICH BUYERS AWARD MOST TO THE 188 SHARED-OWNER PAIRS")
    say("=" * 78)
    for per in ("2020-2022", "2023+"):
        g = a[a["period"] == per]
        say(f"\n{per}: {g['buyer_id'].nunique():,} buyers awarded {int(g['lots_to_pair_firms'].sum()):,} "
            f"lots ({g['value_to_pair_firms'].sum() / 1e6:,.0f}m UAH) to pair firms; "
            f"both firms of a pair bid on {int(g['lots_both_bid'].sum()):,} lots, "
            f"and one of the two won {int(g['lots_both_bid_one_won'].sum()):,}")
        top = g.sort_values("lots_both_bid", ascending=False).head(15)
        say(f"  top buyers by lots where both firms of a pair bid:")
        say(f"  {'buyer':<46}{'region':<22}{'both bid':>9}{'pair won':>9}{'pairs':>6}{'all lots':>9}")
        for _, r in top.iterrows():
            say(f"  {str(r['buyer_name'])[:45]:<46}{str(r['region'])[:21]:<22}"
                f"{int(r['lots_both_bid']):>9,}{int(r['lots_both_bid_one_won']):>9,}"
                f"{int(r['pairs_met']):>6}{int(r['lots_awarded']):>9,}")
    conc = a[a["period"] == "2020-2022"]["lots_both_bid"].sort_values(ascending=False)
    if conc.sum():
        say(f"\n  concentration: the top 10 buyers hold {conc.head(10).sum() / conc.sum():.0%} "
            f"of all lots where a pair bid together (2020-2022)")

    # where, by region: each region's share of the lots where a pair bid together,
    # against its share of all lots. A ratio of 3 means three times its normal weight.
    early = a[a["period"] == "2020-2022"].groupby("region")["lots_both_bid"].sum()
    allr = buyers.groupby("region")["lots"].sum()
    reg = pd.DataFrame({"staged": early, "all": allr}).fillna(0)
    reg["staged_share"] = reg["staged"] / reg["staged"].sum()
    reg["all_share"] = reg["all"] / reg["all"].sum()
    reg["ratio"] = reg["staged_share"] / reg["all_share"]
    say("\n  by region, 2020-2022 (share of lots where a pair bid together vs share of all lots):")
    for name, r in reg[reg["staged"] >= 20].sort_values("ratio", ascending=False).iterrows():
        say(f"  {str(name)[:30]:<32}{int(r['staged']):>6,} lots  {r['staged_share']:>6.1%} vs "
            f"{r['all_share']:>6.1%}  {r['ratio']:>4.1f}x")

    # the same buyers, ranked by how much of their own business it is
    sh = a[(a["period"] == "2020-2022") & (a["lots_both_bid"] >= 5)].copy()
    sh["share"] = sh["lots_both_bid"] / sh["lots_awarded"].clip(lower=1)
    say("\n  buyers where pairs bidding together is the largest share of their own lots "
        "(5+ such lots):")
    for _, r in sh.sort_values("share", ascending=False).head(10).iterrows():
        say(f"  {str(r['buyer_name'])[:48]:<50}{str(r['region'])[:20]:<22}"
            f"{int(r['lots_both_bid']):>4} of {int(r['lots_awarded']):>4} lots ({r['share']:.0%})")

    # ------------------------------------------------------------------ B
    b = score(b)
    b = b.merge(buyers[["buyer_id", "buyer_name", "region", "kind"]], on="buyer_id",
                how="left")
    b.to_csv(GOLD / "buyer_supplier_favouritism.csv", index=False)

    say("")
    say("=" * 78)
    say("B. DOES A BUYER GIVE A SUPPLIER MORE WINS THAN THE SUPPLIER GETS ELSEWHERE?")
    say("=" * 78)
    say(f"buyer-supplier relationships with {MIN_BIDS}+ competitive bids here and elsewhere: "
        f"{len(b):,}")
    say(f"favoured (2x expected wins or more, false-discovery rate under 1%): "
        f"{int(b['favoured'].sum()):,} ({b['favoured'].mean():.1%})")
    for lab, col in (("firms AMCU found guilty of bid rigging", "amcu"),
                     ("firms in the 188 shared-owner pairs", "pair_firm")):
        k = int((b["favoured"] & b[col]).sum()); n = int(b[col].sum())
        K = int((b["favoured"] & ~b[col]).sum()); N = int((~b[col]).sum())
        if n and N:
            _, p = fisher_exact([[k, n - k], [K, N - K]])
            say(f"  {lab}: {k}/{n} relationships favoured ({k / n:.1%}) vs "
                f"{K / N:.1%} for other firms, {k / n / (K / N):.1f}x, p = {p:.2g}")
    fb = (b[b["favoured"]].assign(excess=lambda d: d["wins"] - d["expected"])
          .groupby(["buyer_id", "buyer_name", "region"], dropna=False)
          .agg(favoured_suppliers=("edrpou", "nunique"), excess_wins=("excess", "sum"))
          .reset_index().merge(buyers[["buyer_id", "lots"]], on="buyer_id", how="left"))
    fb["excess_share"] = fb["excess_wins"] / fb["lots"]
    say(f"\nbuyers with at least one favoured supplier: {len(fb):,} of {len(buyers):,}")
    say("  largest by excess wins (wins above what the suppliers earn elsewhere):")
    for _, r in fb.sort_values("excess_wins", ascending=False).head(12).iterrows():
        say(f"  {str(r['buyer_name'])[:50]:<52}{str(r['region'])[:20]:<22}"
            f"{int(r['favoured_suppliers']):>3} firms {r['excess_wins']:>7.0f} extra wins "
            f"({r['excess_share']:.1%} of its lots)")

    if d is not None and len(d):
        d = d.apply(pd.to_numeric)
        say("\n  DASU check, tenders at buyers with a favoured supplier:")
        rows = {int(r["favoured"]): r for _, r in d.iterrows()}
        for k, lab in ((1, "won by the favoured supplier"), (0, "won by anyone else")):
            if k in rows:
                r = rows[k]
                say(f"  {lab:<30}{int(r['tenders']):>8,} tenders, audited "
                    f"{r['audited'] / r['tenders']:.2%}; of audits with codes, "
                    f"'winner should have been rejected' {r['wrong_winner'] / max(r['coded'], 1):.1%} "
                    f"({int(r['wrong_winner'])}/{int(r['coded'])})")
        if 0 in rows and 1 in rows:
            r1, r0 = rows[1], rows[0]
            _, p1 = fisher_exact([[r1["audited"], r1["tenders"] - r1["audited"]],
                                  [r0["audited"], r0["tenders"] - r0["audited"]]])
            _, p2 = fisher_exact([[r1["wrong_winner"], r1["coded"] - r1["wrong_winner"]],
                                  [r0["wrong_winner"], r0["coded"] - r0["wrong_winner"]]])
            say(f"  p (audited) = {p1:.2g}; p (winner should have been rejected) = {p2:.2g}")

    # ------------------------------------------------------------------ C
    c["bids"] = pd.to_numeric(c["bids"]); c["wins"] = pd.to_numeric(c["wins"])
    c.to_csv(GOLD / "buyer_favouritism_cells.csv", index=False)
    say("")
    say("=" * 78)
    say("C. DO BUYERS PICK THE CHEAPEST, OR THE FIRM THEY ALREADY KNOW?")
    say("=" * 78)
    for per in ("prewar", "war"):
        g = c[c["period"] == per]
        t = g.groupby(["lowest", "known"])[["bids", "wins"]].sum()
        t["rate"] = t["wins"] / t["bids"]
        say(f"\n{per}: win rate by price position and earlier wins from this buyer")
        say(f"  {'':<22}" + "".join(f"{k:>10}" for k in ("0", "1-2", "3-9", "10+")))
        for low, lab in ((1, "lowest price"), (0, "not lowest")):
            say(f"  {lab:<22}" + "".join(
                f"{t.loc[(low, k), 'rate']:>10.1%}" if (low, k) in t.index else f"{'':>10}"
                for k in ("0", "1-2", "3-9", "10+")))
        newcomer_low = t.loc[(1, "0"), "rate"] if (1, "0") in t.index else np.nan
        known_high = t.loc[(0, "10+"), "rate"] if (0, "10+") in t.index else np.nan
        say(f"  a cheapest newcomer wins {newcomer_low:.1%}; a firm that is NOT cheapest but "
            f"has won 10+ times from this buyer wins {known_high:.1%}")

    # the classifier, fitted on the cell table with bid counts as weights: rows are
    # (cell, won) and (cell, lost). Trained before the invasion, tested in wartime.
    def expand(d):
        won = d.assign(y=1, w=d["wins"]); lost = d.assign(y=0, w=d["bids"] - d["wins"])
        return pd.concat([won, lost])[lambda x: x["w"] > 0]
    feats = ["lowest", "known", "size", "bidders"]
    tr, te = expand(c[c["period"] == "prewar"]), expand(c[c["period"] == "war"])
    X = pd.get_dummies(pd.concat([tr, te])[feats].astype(str), drop_first=True).astype(float)
    Xtr, Xte = X.iloc[:len(tr)], X.iloc[len(tr):]
    say("\nwinner classifier, trained before the invasion, tested on wartime lots (AUC):")
    for lab, cols in (("price position only", [k for k in X if k.startswith("lowest")]),
                      ("track record with the buyer only", [k for k in X if k.startswith("known")]),
                      ("price + track record + size + crowding", list(X.columns))):
        m = LogisticRegression(max_iter=1000).fit(Xtr[cols], tr["y"], sample_weight=tr["w"])
        auc = roc_auc_score(te["y"], m.predict_proba(Xte[cols])[:, 1], sample_weight=te["w"])
        say(f"  {lab:<42}{auc:.3f}")

    (GOLD / "buyer_favouritism.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote buyer_pair_awards.csv, buyer_supplier_favouritism.csv, "
          f"buyer_favouritism_cells.csv, buyer_favouritism.txt in {GOLD}")


if __name__ == "__main__":
    main()
