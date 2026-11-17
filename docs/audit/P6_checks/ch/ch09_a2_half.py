import pandas as pd
from chc import connect, q, dump_log
from sqlparts import rel_cte, LB
BASE = f"""WITH {rel_cte()},
priced AS (
  SELECT TID, LOT_ID, EVENT_DATE, METHOD, BUYER_ID, EDRPOU, AMOUNT, N_BIDDERS, WINNER,
         MIN(AMOUNT) OVER (PARTITION BY TID, LOT_ID) AS lot_min,
         MIN(IFF(EDRPOU <> WINNER, AMOUNT, NULL)) OVER (PARTITION BY TID, LOT_ID) AS min_rival,
         MAX(IFF(EDRPOU = WINNER, AMOUNT, NULL)) OVER (PARTITION BY TID, LOT_ID) AS w_amt
  FROM {LB}
  WHERE N_BIDDERS >= 2 AND WINNER IS NOT NULL AND BUYER_ID IS NOT NULL
  QUALIFY COUNT(AMOUNT) OVER (PARTITION BY TID, LOT_ID) = N_BIDDERS
      AND MAX(IFF(EDRPOU = WINNER, 1, 0)) OVER (PARTITION BY TID, LOT_ID) = 1
),
gid AS (SELECT TENDER_HASH_ID AS tid, TENDER_ID FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS
        WHERE TENDER_HASH_ID IN (SELECT DISTINCT TID FROM priced)),
b AS (SELECT p.*, gid.TENDER_ID, IFF(EVENT_DATE < '2022-02-24', 'prewar', 'war') AS period,
             CASE WHEN N_BIDDERS = 2 THEN '2' WHEN N_BIDDERS = 3 THEN '3' ELSE '4+' END AS nb
      FROM priced p LEFT JOIN gid ON gid.tid = p.TID)"""
conn, cur = connect()
try:
    meth = q(cur, "A2 proxy by method (all winners)", BASE + """
      SELECT METHOD, period, COUNT(*) lots, ROUND(COUNT_IF(w_amt > lot_min) / COUNT(*), 4) a2_proxy
      FROM b WHERE EDRPOU = WINNER GROUP BY 1,2 HAVING COUNT(*) >= 1000 ORDER BY 1,2""")
    q(cur, "gold id coverage", BASE + " SELECT COUNT(*) bids, COUNT(TENDER_ID) with_gold_id FROM b")
    half = q(cur, "A2 split-half (fav from even tenders, lots from odd tenders)", BASE + """,
      x AS (SELECT b.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp
            FROM b LEFT JOIN rel r ON r.d = 'P5_half' AND r.buyer = b.BUYER_ID AND r.supplier = b.EDRPOU
            WHERE MOD(ABS(HASH(b.TENDER_ID)), 2) = 1)
      SELECT grp, period, nb, IFF(AMOUNT <= lot_min, 1, 0) lowest, COUNT(*) bids, COUNT_IF(EDRPOU = WINNER) wins,
             COUNT_IF(EDRPOU = WINNER AND w_amt > lot_min) wins_not_cheapest,
             COUNT_IF(EDRPOU = WINNER AND min_rival > w_amt AND (min_rival - w_amt) / w_amt <= 0.005) wins_gap_05,
             COUNT_IF(EDRPOU = WINNER AND min_rival > w_amt) wins_gap_pos
      FROM x GROUP BY 1,2,3,4""", show=False)
finally:
    dump_log(); conn.close()
for c in ("bids", "wins", "wins_not_cheapest", "wins_gap_05", "wins_gap_pos", "lowest"):
    half[c] = pd.to_numeric(half[c])
half.to_csv("a2_half.csv", index=False)
print("\n=== split-half: favoured defined on even tenders (all channels, 5x, q<0.05), measured on odd-tender competitive lots")
for per in ("all", "prewar", "war"):
    h = half if per == "all" else half[half.period == per]
    for grp, g in (("fav", h[h.grp == "fav"]), ("ord_tested", h[h.grp == "ord_tested"]), ("all_other", h[h.grp != "fav"])):
        w = g.wins.sum(); wnc = g.wins_not_cheapest.sum()
        lo = g[g.lowest == 1]; nl = g[g.lowest == 0]
        print(f"  [{per:<6}] {grp:<11} wins {int(w):>7,}  A2 proxy {wnc/w:6.2%} | bids lowest {lo.bids.sum()/g.bids.sum():6.2%}"
              f" | P(win|lowest) {lo.wins.sum()/lo.bids.sum():6.2%} | P(win|undercut) {nl.wins.sum()/nl.bids.sum():6.2%} (n={int(nl.bids.sum()):,})"
              f" | cheapest wins within 0.5% of rival {g.wins_gap_05.sum()/g.wins_gap_pos.sum():5.1%}")
# MH over bidder-count strata for P(win|undercut), fav vs all_other
nl = half[half.lowest == 0]
num = den = 0
for k, s in nl.groupby(["nb", "period"]):
    f = s[s.grp == "fav"][["bids", "wins"]].sum(); o = s[s.grp != "fav"][["bids", "wins"]].sum()
    N = f.bids + o.bids; num += f.wins * o.bids / N; den += o.wins * f.bids / N
print(f"  MH RR P(win|undercut) fav vs all-other within bidder-count x period: {num/den:.2f}")
num = den = 0
for k, s in nl.groupby(["nb", "period"]):
    f = s[s.grp == "fav"][["bids", "wins"]].sum(); o = s[s.grp == "ord_tested"][["bids", "wins"]].sum()
    N = f.bids + o.bids; num += f.wins * o.bids / N; den += o.wins * f.bids / N
print(f"  MH RR P(win|undercut) fav vs tested-ordinary within bidder-count x period: {num/den:.2f}")
