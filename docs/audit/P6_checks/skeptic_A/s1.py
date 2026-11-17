"""Skeptic check of Case A: buyer identity (Peter's 02142359 vs reproduction's 02145010), vendor 42459279."""
import time, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
QIDS = []
def q(label, sql, params=None, maxrows=60):
    t = time.time(); cur.execute(sql, params or {}); rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]; QIDS.append(cur.sfqid)
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s"); print(" | ".join(cols))
    for r in rows: print(" | ".join(str(x) for x in r))
    return rows
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
# 1. both codes: identity, rows vs distinct, currency
q("identity of 02142359 and 02145010", f"""
SELECT PROCURER_EDRPOU, ANY_VALUE(PROCURER_NAME) nm, ANY_VALUE(PROCURER_REGION) rg, COUNT(*) n_rows,
 COUNT(DISTINCT TENDER_ID) n_tid, COUNT(DISTINCT TENDER_HASH_ID) n_hash, MIN(DATE_CREATED) mn, MAX(DATE_CREATED) mx,
 COUNT_IF(VALUE_CURRENCY<>'UAH') non_uah, COUNT(DISTINCT PROCURER_NAME) n_names
FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','02145010') GROUP BY 1""")
q("names used under each code", f"""
SELECT PROCURER_EDRPOU, PROCURER_NAME, COUNT(*) n FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','02145010')
GROUP BY 1,2 ORDER BY 1,3 DESC""", maxrows=20)
# 2. vendor 42459279: who it sells to
q("42459279 wins by buyer (dedup, complete)", f"""
WITH d AS (SELECT TENDER_ID, PROCURER_EDRPOU, PROCURER_NAME, STATUS, PROCUREMENT_METHOD_TYPE pmt, TOTAL_CONTRACT_AMOUNT tca, DATE_CREATED
  FROM {G} WHERE WINNING_SUPPLIER_EDRPOU='42459279'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
SELECT PROCURER_EDRPOU, ANY_VALUE(PROCURER_NAME) nm, COUNT(*) n, COUNT_IF(STATUS='complete') n_compl,
  ROUND(SUM(IFF(STATUS='complete',tca,0))/1e6,1) tca_m, LISTAGG(DISTINCT pmt, ',') pmts, MIN(DATE_CREATED) mn, MAX(DATE_CREATED) mx
FROM d GROUP BY 1 ORDER BY tca_m DESC NULLS LAST""", maxrows=15)
q("42459279 name from bids", """SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) nm, COUNT(*) n FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED WHERE EDRPOU='42459279' GROUP BY 1""")
q("42459279 EDR owners", """SELECT EDRPOU, ROLE, PARTY_NORM FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST WHERE EDRPOU IN ('42459279','02142359') ORDER BY 1,2""", maxrows=20)
# 3. candidate Mykolaiv education buyers
q("Mykolaiv-city education buyers", f"""
SELECT PROCURER_EDRPOU, ANY_VALUE(PROCURER_NAME) nm, ANY_VALUE(PROCURER_REGION) rg, COUNT(DISTINCT TENDER_ID) n_tid
FROM {G} WHERE PROCURER_NAME ILIKE '%освіт%' AND (PROCURER_NAME ILIKE '%Миколаїв%міськ%' OR PROCURER_NAME ILIKE '%Миколаївськ%міськ%')
GROUP BY 1 ORDER BY n_tid DESC""", maxrows=30)
print("\nQIDS", QIDS)
conn.close()
