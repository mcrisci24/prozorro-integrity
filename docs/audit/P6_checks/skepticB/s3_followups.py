"""Follow-ups: Zhytomyr-oblast x 2020-2022 baseline (with and without the EVROBUD-9/Urartu pair),
bids on the council-enterprise duel, the private pair's co-bid footprint, Kovalchuk key footprint and head tags."""
import re
from s_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
src = open("s2_national.py", encoding="utf-8").read()
CTE = re.search(r'CTE = f"""(.*?)"""', src, re.S).group(1).replace("{B}", B).replace("{OWN}", OWN)
P = ("36427918", "13577250")
conn, cur = connect()
try:
    reg = q(cur, "Zhytomyr oblast x year baseline, lot ge2", CTE + f""",
      pfx AS (SELECT TID, LOT, MAX(IFF((W IN {P} AND L IN {P}), 1, 0)) THE_PAIR FROM pf GROUP BY 1,2)
      SELECT IFF(lf.REG ILIKE 'Житомирськ%', 'zhytomyr', 'other') R, IFF(lf.YR BETWEEN 2020 AND 2022, '2020-22', 'other') Y,
             IFF(lf.BUYER_ID = '04348409', 'oliivka', 'excl') S,
             COUNT(*) N, SUM(LU) LU, SUM(LC) LC, SUM(IFF(pfx.THE_PAIR = 1, 0, LC)) LC_NO_PAIR, SUM(pfx.THE_PAIR) PAIR_LOTS
      FROM lf JOIN pfx ON pfx.TID = lf.TID AND pfx.LOT = lf.LOT GROUP BY 1,2,3 ORDER BY 1,2,3""")
    for r in reg:
        print("  ", r["R"], r["Y"], r["S"], "N", r["N"], "LU", r["LU"], "LC", r["LC"], "LC_no_pair", r["LC_NO_PAIR"], "pair lots", r["PAIR_LOTS"],
              f"capped {100*r['LC']/r['N']:.3f}% | capped w/o pair {100*r['LC_NO_PAIR']/r['N']:.3f}% | uncapped {100*r['LU']/r['N']:.3f}%")
    duel = q(cur, "bids on the council-enterprise duel lot", f"""
      SELECT TID, LOT_ID, EDRPOU, BIDDER_NAME, AMOUNT, WINNER, AWARD_AMOUNT, METHOD, EVENT_DATE FROM {B}
      WHERE BUYER_ID = '04348409' AND EDRPOU IN ('42515118','41350320') ORDER BY EVENT_DATE""")
    for r in duel:
        print("  ", r["TID"][:8], str(r["LOT_ID"])[:8], r["EDRPOU"], r["BIDDER_NAME"][:40], "bid", r["AMOUNT"], "winner", r["WINNER"], "award", r["AWARD_AMOUNT"], r["METHOD"], str(r["EVENT_DATE"])[:10])
    cob = q(cur, "private pair co-bid lots by buyer", f"""
      WITH l AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, MIN(BUYER_ID) BUYER_ID, MIN(BUYER_NAME) BN, MAX(WINNER) W
                 FROM {B} GROUP BY 1,2
                 HAVING COUNT(DISTINCT IFF(EDRPOU IN {P}, EDRPOU, NULL)) = 2)
      SELECT BUYER_ID, BN, COUNT(*) LOTS, COUNT_IF(W = '{P[0]}') W_EVRO, COUNT_IF(W = '{P[1]}') W_URARTU FROM l GROUP BY 1,2 ORDER BY 3 DESC""")
    print("  co-bid lots:", sum(r["LOTS"] for r in cob), "buyers:", len(cob), "EVRO won", sum(r["W_EVRO"] for r in cob), "URARTU won", sum(r["W_URARTU"] for r in cob))
    for r in cob[:4]:
        print("    ", r["BUYER_ID"], r["BN"][:60], r["LOTS"], r["W_EVRO"], r["W_URARTU"])
    kov = q(cur, "Kovalchuk key footprint and roles", f"""
      WITH k AS (SELECT EDRPOU, ROLE, PARTY_NORM, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN})
      SELECT EDRPOU, ROLE, PARTY_NORM FROM k WHERE K = 'КОВАЛЬЧУКРУСЛАНАМИКОЛАЇВНА' OR (EDRPOU IN {P} AND PARTY_NORM LIKE '% КЕРІВНИК')
      GROUP BY 1,2,3 ORDER BY 1,2""")
    for r in kov:
        print("    ", r["EDRPOU"], r["ROLE"], r["PARTY_NORM"])
finally:
    print("QLOG", QLOG)
    conn.close()
