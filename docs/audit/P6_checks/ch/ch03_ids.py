import pandas as pd
from chc import connect, q, dump_log
b = pd.read_csv("C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str})
f = b[b.favoured == True]
ok = f.buyer_id.str.fullmatch(r"\d{8,10}") & f.edrpou.str.fullmatch(r"\d{8,10}")
print("csv rows", len(b), "favoured", len(f), "favoured with 8-10 digit codes", int(ok.sum()), "distinct fav suppliers", f.edrpou.nunique(), "fav buyers", f.buyer_id.nunique())
print("fav kinds", f.kind.value_counts(dropna=False).to_dict())
conn, cur = connect()
try:
    q(cur, "gold tid format", """SELECT TENDER_ID, TENDER_HASH_ID, LENGTH(TENDER_ID) l FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS SAMPLE (3 ROWS)""")
    q(cur, "lb tid format + overlap", """WITH t AS (SELECT DISTINCT TID FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED SAMPLE (2000 ROWS))
       SELECT COUNT(*) n, COUNT(g.TENDER_ID) in_gold, ANY_VALUE(t.TID) ex, COUNT_IF(g.FLAG_NON_PRICE_AWARD_CRITERIA) nonprice
       FROM t LEFT JOIN PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS g ON g.TENDER_ID = t.TID""")
    q(cur, "lb basics", """WITH l AS (SELECT TID, LOT_ID, MAX(N_BIDDERS) nb, COUNT(AMOUNT) np, MAX(WINNER) w,
         MAX(IFF(EDRPOU=WINNER,1,0)) w_in, MIN(EVENT_DATE) d FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED GROUP BY 1,2)
       SELECT COUNT(*) lots, COUNT_IF(nb>=2) lots2, COUNT_IF(nb>=2 AND w IS NOT NULL) lots2w, COUNT_IF(nb>=2 AND w_in=1) lots2_w_in,
              COUNT_IF(nb>=2 AND w_in=1 AND np=nb) lots2_priced, MIN(d), MAX(d) FROM l""")
finally:
    dump_log(); conn.close()
