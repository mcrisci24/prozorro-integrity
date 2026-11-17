"""Case B check: name the linked pairs at Oliivka entities; their national footprint; AMCU/DASU; alt definitions."""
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
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
OLIV = "BUYER_NAME ILIKE '%ОЛІЇВСЬК%'"
LINKS = f"""
WITH ob AS (SELECT TID, LOT_ID, TID||'|'||LOT_ID LK, EDRPOU, BUYER_ID FROM {LB} WHERE N_BIDDERS>=2 AND {OLIV}),
own AS (SELECT DISTINCT EDRPOU, ROLE, PARTY_NORM, COALESCE(IS_CORPORATE,FALSE) CORP,
        REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN}),
kcnt AS (SELECT K, COUNT(DISTINCT EDRPOU) NF FROM own WHERE LENGTH(K)>=12 GROUP BY 1),
bk AS (SELECT DISTINCT b.LK, b.EDRPOU, o.K, kc.NF FROM ob b JOIN own o ON o.EDRPOU=b.EDRPOU JOIN kcnt kc ON kc.K=o.K),
ep AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB, a.K, a.NF FROM bk a JOIN bk c ON c.LK=a.LK AND c.K=a.K AND a.EDRPOU<c.EDRPOU),
con AS (SELECT DISTINCT TID, EDRPOU, PHONE9 V FROM {CON} WHERE PHONE9 IS NOT NULL AND LENGTH(PHONE9)>=9
        UNION SELECT DISTINCT TID, EDRPOU, LOWER(TRIM(EMAIL)) FROM {CON} WHERE EMAIL LIKE '%@%'),
cok AS (SELECT V FROM con GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) BETWEEN 2 AND 5),
bc AS (SELECT DISTINCT b.LK, b.EDRPOU, c.V FROM ob b JOIN con c ON c.TID=b.TID AND c.EDRPOU=b.EDRPOU JOIN cok USING (V)),
cp AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB, a.V FROM bc a JOIN bc c ON c.LK=a.LK AND c.V=a.V AND a.EDRPOU<c.EDRPOU),
spn AS (SELECT DISTINCT LEAST(FIRM_A,FIRM_B) A, GREATEST(FIRM_A,FIRM_B) B FROM {SP}),
spp AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB FROM ob a JOIN spn ON spn.A=a.EDRPOU JOIN ob c ON c.LK=a.LK AND c.EDRPOU=spn.B),
lk AS (SELECT LK, FA, FB, 'edr:'||K||' nf='||NF why FROM ep WHERE NF<=10
       UNION ALL SELECT LK, FA, FB, 'edr_freq>10:'||K||' nf='||NF FROM ep WHERE NF>10
       UNION ALL SELECT LK, FA, FB, 'contact:'||V FROM cp UNION ALL SELECT LK, FA, FB, 'strict_pair' FROM spp)
"""
q("all linked pairs at Oliivka entities (lot-level)", LINKS + f"""
SELECT FA, FB, why, COUNT(DISTINCT LK) lots, LISTAGG(DISTINCT SPLIT_PART(LK,'|',1), ',') tids FROM lk GROUP BY 1,2,3 ORDER BY lots DESC""")

q("lot detail: every bid on linked Oliivka lots (strict or edr<=10 or contact)", LINKS + f"""
, L AS (SELECT DISTINCT LK FROM lk WHERE why NOT LIKE 'edr_freq%')
SELECT b.EVENT_DATE::DATE d, b.BUYER_ID, b.TID, b.LOT_ID, b.METHOD, b.CPV, b.N_BIDDERS nb, b.EDRPOU, b.BIDDER_NAME,
       ROUND(b.AMOUNT) amount, b.WINNER, ROUND(b.AWARD_AMOUNT) award
FROM {LB} b JOIN L ON L.LK=b.TID||'|'||b.LOT_ID ORDER BY d, b.TID, b.LOT_ID, b.AMOUNT""", maxrows=300)
conn.close()
