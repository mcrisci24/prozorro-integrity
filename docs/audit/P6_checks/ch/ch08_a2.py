import pandas as pd, numpy as np
from chc import connect, q, dump_log
from sqlparts import rel_cte, LB
BASE = f"""WITH {rel_cte()},
defs AS (SELECT DISTINCT d FROM rel WHERE d IN ('P5_all', 'P5_all_strict', 'P5_half', 'ours_2x')),
priced AS (
  SELECT TID, LOT_ID, EVENT_DATE, BUYER_ID, EDRPOU, AMOUNT, N_BIDDERS, WINNER,
         MIN(AMOUNT) OVER (PARTITION BY TID, LOT_ID) AS lot_min,
         MIN(IFF(EDRPOU <> WINNER, AMOUNT, NULL)) OVER (PARTITION BY TID, LOT_ID) AS min_rival,
         MAX(IFF(EDRPOU = WINNER, AMOUNT, NULL)) OVER (PARTITION BY TID, LOT_ID) AS w_amt
  FROM {LB}
  WHERE N_BIDDERS >= 2 AND WINNER IS NOT NULL AND BUYER_ID IS NOT NULL
  QUALIFY COUNT(AMOUNT) OVER (PARTITION BY TID, LOT_ID) = N_BIDDERS
      AND MAX(IFF(EDRPOU = WINNER, 1, 0)) OVER (PARTITION BY TID, LOT_ID) = 1
),
np AS (SELECT TENDER_HASH_ID AS tid, IFF(FLAG_NON_PRICE_AWARD_CRITERIA, 1, 0) AS nonprice
       FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS WHERE TENDER_HASH_ID IN (SELECT DISTINCT TID FROM priced)),
b AS (SELECT p.*, COALESCE(np.nonprice, -1) AS nonprice,
             CASE WHEN N_BIDDERS = 2 THEN '2' WHEN N_BIDDERS = 3 THEN '3' ELSE '4+' END AS nb,
             IFF(EVENT_DATE < '2022-02-24', 'prewar', 'war') AS period
      FROM priced p LEFT JOIN np ON np.tid = p.TID)"""
LOTS = BASE + """,
lots AS (SELECT * FROM b WHERE EDRPOU = WINNER),
x AS (SELECT defs.d, l.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp,
             (min_rival - w_amt) / NULLIF(w_amt, 0) AS gap
      FROM lots l CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = l.BUYER_ID AND r.supplier = l.WINNER)
SELECT d, grp, nb, nonprice, period, COUNT(*) lots, COUNT_IF(w_amt <= lot_min) w_cheapest, COUNT_IF(w_amt > lot_min) w_not_cheapest,
       COUNT_IF(gap > 0 AND gap <= 0.005) gap_0_05, COUNT_IF(gap > 0.005 AND gap <= 0.01) gap_05_1, COUNT_IF(gap > 0.01 AND gap <= 0.05) gap_1_5,
       COUNT_IF(gap > 0.05) gap_gt5, COUNT_IF(gap = 0) gap_tie, SUM(IFF(gap > 0, LEAST(gap, 1), 0)) sum_gap_pos, COUNT_IF(gap > 0) n_gap_pos
FROM x GROUP BY 1,2,3,4,5"""
MED = BASE + """,
lots AS (SELECT * FROM b WHERE EDRPOU = WINNER),
x AS (SELECT defs.d, l.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp,
             (min_rival - w_amt) / NULLIF(w_amt, 0) AS gap
      FROM lots l CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = l.BUYER_ID AND r.supplier = l.WINNER)
SELECT d, grp, COUNT(*) lots, MEDIAN(gap) med_gap_all, MEDIAN(IFF(gap > 0, gap, NULL)) med_gap_when_cheapest,
       MEDIAN(IFF(gap < 0, -gap, NULL)) med_overprice_when_not_cheapest,
       APPROX_PERCENTILE(IFF(gap > 0, gap, NULL), 0.25) p25_gap_cheapest
FROM x GROUP BY 1,2 ORDER BY 1,2"""
BIDS = BASE + """,
x AS (SELECT defs.d, b.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp
      FROM b CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = b.BUYER_ID AND r.supplier = b.EDRPOU)
SELECT d, grp, nb, IFF(AMOUNT <= lot_min, 1, 0) lowest, COUNT(*) bids, COUNT_IF(EDRPOU = WINNER) wins
FROM x GROUP BY 1,2,3,4"""
conn, cur = connect()
try:
    lots = q(cur, "A2 lots", LOTS, show=False)
    med = q(cur, "A2 price-gap medians", MED, show=False)
    bids = q(cur, "A2 bid-level", BIDS, show=False)
finally:
    dump_log(); conn.close()
num = lambda df: df.apply(lambda s: pd.to_numeric(s) if s.name not in ("d", "grp", "nb", "period") else s)
lots, bids = num(lots), num(bids)
lots.to_csv("a2_lots.csv", index=False); bids.to_csv("a2_bids.csv", index=False); med.to_csv("a2_med.csv", index=False)
tot = lots[lots.d == "ours_2x"]
print(f"fully priced competitive lots: {int(tot.lots.sum()):,}; nonprice flag: {tot.groupby('nonprice').lots.sum().to_dict()}")
def summ(g):
    s = g[["lots", "w_cheapest", "w_not_cheapest", "gap_0_05", "gap_05_1", "gap_1_5", "gap_gt5", "gap_tie", "sum_gap_pos", "n_gap_pos"]].sum()
    return s
for d in ("P5_all", "P5_all_strict", "P5_half", "ours_2x"):
    print(f"\n=== {d}: winner-level on fully priced competitive lots")
    g = lots[lots.d == d]
    for lab, sub in (("all lots", g), ("price-only lots (nonprice=0)", g[g.nonprice == 0])):
        rows = {}
        for grp, gg in [("fav", sub[sub.grp == "fav"]), ("ord_tested", sub[sub.grp == "ord_tested"]), ("all_other", sub[sub.grp != "fav"])]:
            s = summ(gg); rows[grp] = s
            print(f"  [{lab}] {grp:<11} lots {int(s.lots):>8,}  winner cheapest {s.w_cheapest/s.lots:6.2%}  A2 proxy (winner not cheapest) {s.w_not_cheapest/s.lots:6.2%}"
                  f"  | among cheapest wins: gap<=0.5% {s.gap_0_05/s.n_gap_pos:5.1%}, <=1% {(s.gap_0_05+s.gap_05_1)/s.n_gap_pos:5.1%}, >5% {s.gap_gt5/s.n_gap_pos:5.1%}, mean gap {s.sum_gap_pos/s.n_gap_pos:5.2%}")
        # standardised: favoured A2 rate if it had ordinary's mix of bidder counts
        f = sub[sub.grp == "fav"].groupby("nb")[["lots", "w_not_cheapest"]].sum(); o = sub[sub.grp != "fav"].groupby("nb")[["lots", "w_not_cheapest"]].sum()
        std = (f.w_not_cheapest / f.lots * o.lots).sum() / o.lots.sum()
        print(f"  [{lab}] favoured A2 proxy standardised to all-other bidder-count mix: {std:6.2%} (all-other {o.w_not_cheapest.sum()/o.lots.sum():6.2%}); fav mix {dict((f.lots/f.lots.sum()).round(3))} other mix {dict((o.lots/o.lots.sum()).round(3))}")
print("\n=== price-gap medians (gap = (cheapest rival - winner bid) / winner bid)")
print(med.to_string(index=False))
print("\n=== bid-level: P(win | bid), split by whether the bid was the lowest on the lot")
for d in ("P5_all", "P5_all_strict", "P5_half", "ours_2x"):
    g = bids[bids.d == d]
    for grp, gg in [("fav", g[g.grp == "fav"]), ("ord_tested", g[g.grp == "ord_tested"]), ("all_other", g[g.grp != "fav"])]:
        t = gg.groupby("lowest")[["bids", "wins"]].sum()
        nl = t.loc[0]; lo = t.loc[1]
        by_nb = gg[gg.lowest == 0].groupby("nb")[["bids", "wins"]].sum()
        nbs = "  ".join(f"nb{k}: {r.wins/r.bids:5.2%} ({int(r.bids):,})" for k, r in by_nb.iterrows())
        print(f"  {d:<14}{grp:<11} share of bids that were lowest {lo.bids/(lo.bids+nl.bids):6.2%} | P(win|lowest) {lo.wins/lo.bids:6.2%} | P(win|undercut) {nl.wins/nl.bids:6.2%} (n={int(nl.bids):,}) | {nbs}")
