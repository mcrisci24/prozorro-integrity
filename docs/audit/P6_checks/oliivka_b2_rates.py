"""Case B check: share of competitive lots (N_BIDDERS>=2) with a linked bidder pair, Oliivka vs benchmarks."""
import time, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
def q(label, sql, params=None, maxrows=200):
    t = time.time(); cur.execute(sql, params or {}); rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s"); print(" | ".join(cols))
    for r in rows: print(" | ".join(str(x) for x in r))
    return rows

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"; SP = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
OLI3 = "('04348409','43930030','42515118')"
BASE = f"""
WITH bids AS (SELECT TID, LOT_ID, TID||'|'||LOT_ID AS LK, EDRPOU, BUYER_ID, BUYER_NAME, BUYER_REGION, BUYER_KIND, N_BIDDERS
              FROM {LB} WHERE N_BIDDERS >= 2),
own AS (SELECT DISTINCT EDRPOU, ROLE, COALESCE(IS_CORPORATE,FALSE) CORP,
               REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') AS K FROM {OWN}),
kcnt AS (SELECT K, COUNT(DISTINCT EDRPOU) NF FROM own WHERE LENGTH(K) >= 12 GROUP BY 1),
bk AS (SELECT DISTINCT b.LK, b.EDRPOU, o.K, kc.NF, o.ROLE, o.CORP FROM bids b JOIN own o ON o.EDRPOU=b.EDRPOU JOIN kcnt kc ON kc.K=o.K),
ep AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB, a.K, a.NF, (a.ROLE<>'signer' AND c.ROLE<>'signer') AS OWNROLE, (a.CORP OR c.CORP) AS CORP
       FROM bk a JOIN bk c ON c.LK=a.LK AND c.K=a.K AND a.EDRPOU < c.EDRPOU),
con AS (SELECT DISTINCT TID, EDRPOU, PHONE9 AS V FROM {CON} WHERE PHONE9 IS NOT NULL AND LENGTH(PHONE9)>=9
        UNION SELECT DISTINCT TID, EDRPOU, LOWER(TRIM(EMAIL)) FROM {CON} WHERE EMAIL IS NOT NULL AND EMAIL LIKE '%@%'),
cok AS (SELECT V FROM con GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) BETWEEN 2 AND 5),
bc AS (SELECT DISTINCT b.LK, b.EDRPOU, c.V FROM bids b JOIN con c ON c.TID=b.TID AND c.EDRPOU=b.EDRPOU JOIN cok USING (V)),
cp AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB FROM bc a JOIN bc c ON c.LK=a.LK AND c.V=a.V AND a.EDRPOU < c.EDRPOU),
spn AS (SELECT DISTINCT LEAST(FIRM_A,FIRM_B) A, GREATEST(FIRM_A,FIRM_B) B FROM {SP}),
spp AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB FROM bids a JOIN spn ON spn.A=a.EDRPOU JOIN bids c ON c.LK=a.LK AND c.EDRPOU=spn.B),
lots AS (SELECT LK, MIN(TID) TID, ANY_VALUE(BUYER_ID) BID, ANY_VALUE(BUYER_NAME) BN, ANY_VALUE(BUYER_REGION) BR, MAX(N_BIDDERS) NB FROM bids GROUP BY 1),
fl AS (SELECT l.*,
   l.LK IN (SELECT LK FROM ep WHERE NF <= 10) AS F_EDR,
   l.LK IN (SELECT LK FROM ep WHERE NF <= 10 AND NOT CORP) AS F_EDR_PERSON,
   l.LK IN (SELECT LK FROM ep WHERE NF <= 10 AND OWNROLE) AS F_EDR_OWNERS,
   l.LK IN (SELECT LK FROM ep) AS F_EDR_NOFREQ,
   l.LK IN (SELECT LK FROM cp) AS F_CON,
   l.LK IN (SELECT LK FROM spp) AS F_SP,
   (BR ILIKE '%Житомир%') ZH, (BN ILIKE '%СІЛЬСЬКА РАДА%') VC, (BN ILIKE '%ОЛІЇВСЬК%') OALL,
   (BID IN {OLI3}) O3, (BID='04348409') O1
  FROM lots l)
"""
AGG = """COUNT(*) lots, COUNT(DISTINCT TID) tenders, COUNT(DISTINCT BID) buyers,
 COUNT_IF(F_EDR) edr, ROUND(100*COUNT_IF(F_EDR)/COUNT(*),3) edr_pct,
 COUNT_IF(F_EDR_PERSON) edr_person, COUNT_IF(F_EDR_OWNERS) edr_ownrole, COUNT_IF(F_EDR_NOFREQ) edr_nofreq,
 COUNT_IF(F_CON) con, ROUND(100*COUNT_IF(F_CON)/COUNT(*),3) con_pct,
 COUNT_IF(F_SP) sp, ROUND(100*COUNT_IF(F_SP)/COUNT(*),3) sp_pct,
 COUNT_IF(F_EDR OR F_CON OR F_SP) any_link, ROUND(100*COUNT_IF(F_EDR OR F_CON OR F_SP)/COUNT(*),3) any_pct,
 COUNT(DISTINCT IFF(F_EDR,TID,NULL)) edr_tenders, COUNT(DISTINCT IFF(F_EDR OR F_CON OR F_SP,TID,NULL)) any_tenders"""
GROUPS = [("national","TRUE"),("national_excl_oliivka_all","NOT OALL"),("zhytomyr","ZH"),("zhytomyr_excl_oliivka","ZH AND NOT OALL"),
          ("village_councils","VC"),("village_councils_zhytomyr","VC AND ZH"),("village_councils_excl_oliivka","VC AND NOT OALL"),
          ("oliivka_council_04348409","O1"),("oliivka_3_buyers","O3"),("oliivka_all_entities","OALL")]
sel = "\nUNION ALL ".join(f"SELECT '{g}' AS grp, {AGG} FROM fl WHERE {c}" for g, c in GROUPS)
# group rates already run: qid 01c878b1-0104-14ca-001b-805b01f1f0a6

# distinct linked pairs per group
q("distinct linked pairs per group", BASE + """, lg AS (SELECT LK, BID, BN FROM lots),
x AS (SELECT LK,FA,FB,'edr' t FROM ep WHERE NF<=10 UNION ALL SELECT LK,FA,FB,'con' FROM cp UNION ALL SELECT LK,FA,FB,'sp' FROM spp),
y AS (SELECT x.*, lg.BID, lg.BN FROM x JOIN lg USING (LK)),
z AS (SELECT 'national' grp, * FROM y UNION ALL SELECT 'zhytomyr_vc', y.* FROM y JOIN lots l USING (LK) WHERE l.BR ILIKE '%Житомир%' AND l.BN ILIKE '%СІЛЬСЬКА РАДА%'
      UNION ALL SELECT 'O1', * FROM y WHERE BID='04348409'
      UNION ALL SELECT 'O3', * FROM y WHERE BID IN """ + OLI3 + """ UNION ALL SELECT 'OALL', * FROM y WHERE BN ILIKE '%ОЛІЇВСЬК%')
SELECT grp, COUNT(DISTINCT IFF(t='edr',FA||'-'||FB,NULL)) edr_pairs, COUNT(DISTINCT IFF(t='con',FA||'-'||FB,NULL)) con_pairs,
 COUNT(DISTINCT IFF(t='sp',FA||'-'||FB,NULL)) sp_pairs FROM z GROUP BY grp ORDER BY grp""")

# per-buyer distribution: buyers with >= 30 competitive lots
q("buyer distribution of edr-link share (buyers with >=30 lots) + Oliivka rank", BASE + """,
pb AS (SELECT BID, ANY_VALUE(BN) BN, ANY_VALUE(BR) BR, COUNT(*) n, COUNT_IF(F_EDR) e, COUNT_IF(F_EDR OR F_CON OR F_SP) a, COUNT_IF(F_EDR)/COUNT(*) s, BOOLOR_AGG(VC) VC
       FROM fl GROUP BY 1 HAVING COUNT(*) >= 30),
r AS (SELECT pb.*, PERCENT_RANK() OVER (ORDER BY s) pr, RANK() OVER (ORDER BY s DESC) rk,
             RANK() OVER (PARTITION BY VC ORDER BY s DESC) rk_vc, COUNT(*) OVER (PARTITION BY VC) n_vc, COUNT(*) OVER () nb FROM pb)
SELECT 'summary' tag, NULL BID, NULL BN, NULL BR, nb n, NULL e, NULL a, ROUND(MEDIAN(s)*100,3) s_pct, ROUND(AVG(s)*100,3) pr, COUNT_IF(e>0) rk, NULL rk_vc, NULL n_vc
  FROM r GROUP BY nb
UNION ALL SELECT 'oliivka', BID, BN, BR, n, e, a, ROUND(s*100,2), ROUND(pr,4), rk, rk_vc, n_vc FROM r WHERE BN ILIKE '%ОЛІЇВСЬК%'
UNION ALL SELECT 'top', BID, BN, BR, n, e, a, ROUND(s*100,2), ROUND(pr,4), rk, rk_vc, n_vc FROM r QUALIFY RANK() OVER (ORDER BY s DESC) <= 15
ORDER BY tag, s_pct DESC""", maxrows=60)

# market thinness: bidders per lot, distinct bidders
q("market thinness: mean bidders/lot, share of 2-bidder lots, distinct bidders", BASE + """
SELECT grp, COUNT(*) lots, ROUND(AVG(NB),2) mean_nb, ROUND(100*COUNT_IF(NB=2)/COUNT(*),1) pct_2bidders FROM (
 SELECT 'national' grp, NB FROM fl UNION ALL SELECT 'zhytomyr', NB FROM fl WHERE ZH UNION ALL SELECT 'village_councils', NB FROM fl WHERE VC
 UNION ALL SELECT 'oliivka_council', NB FROM fl WHERE O1 UNION ALL SELECT 'oliivka_3', NB FROM fl WHERE O3 UNION ALL SELECT 'oliivka_all', NB FROM fl WHERE OALL)
GROUP BY grp ORDER BY grp""")
conn.close()
