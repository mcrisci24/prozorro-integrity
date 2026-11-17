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
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
for t in [B, "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST", "PROZORRO.DEV.MC_V_STRICT_PAIRS",
          "PROZORRO.DEV.MC_BID_CONTACTS_V20261106", "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029", "PROZORRO.DEV.MC_V_AMCU_FIRMS"]:
    q("describe "+t, f"DESCRIBE TABLE {t}" if not t.split('.')[-1].startswith('MC_V_') else f"DESCRIBE VIEW {t}", maxrows=40)
q("oliivka buyers in bids view", f"""
SELECT BUYER_ID, ANY_VALUE(BUYER_NAME), ANY_VALUE(BUYER_REGION), ANY_VALUE(BUYER_KIND), COUNT(*) n_rows,
 COUNT(DISTINCT TID) n_tid, COUNT(DISTINCT TID||'|'||COALESCE(LOT_ID,'')) n_lots,
 COUNT(DISTINCT IFF(N_BIDDERS>=2, TID||'|'||COALESCE(LOT_ID,''), NULL)) n_lots2,
 COUNT(DISTINCT EDRPOU) n_bidders, MIN(EVENT_DATE), MAX(EVENT_DATE)
FROM {B} WHERE BUYER_ID IN ('04348409','43930030','42515118') OR BUYER_NAME ILIKE '%ОЛІЇВСЬК%' GROUP BY 1""")
q("national bids view basics", f"""
SELECT COUNT(*) n_rows, COUNT(DISTINCT TID||'|'||COALESCE(LOT_ID,'')) n_lots,
 COUNT(DISTINCT IFF(N_BIDDERS>=2, TID||'|'||COALESCE(LOT_ID,''), NULL)) n_lots2,
 COUNT_IF(LOT_ID IS NULL) null_lot, COUNT(DISTINCT BUYER_ID) nbuy,
 COUNT_IF(N_BIDDERS IS NULL) nnb
FROM {B}""")
q("N_BIDDERS consistency: rows per lot vs N_BIDDERS", f"""
WITH l AS (SELECT TID, LOT_ID, MAX(N_BIDDERS) nb, COUNT(*) nr, COUNT(DISTINCT EDRPOU) ne FROM {B} GROUP BY 1,2)
SELECT (nb=ne) same, (nr=ne) nodup, COUNT(*) FROM l GROUP BY 1,2 ORDER BY 3 DESC""")
q("region values like Zhytomyr", f"SELECT BUYER_REGION, COUNT(DISTINCT BUYER_ID) FROM {B} WHERE BUYER_REGION ILIKE '%Житомир%' GROUP BY 1")
q("buyer kinds", f"SELECT BUYER_KIND, COUNT(DISTINCT BUYER_ID) FROM {B} GROUP BY 1 ORDER BY 2 DESC", maxrows=20)
q("owner roles + sample", "SELECT ROLE, COUNT(*), COUNT(DISTINCT EDRPOU) FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST GROUP BY 1 ORDER BY 2 DESC", maxrows=20)
conn.close()
