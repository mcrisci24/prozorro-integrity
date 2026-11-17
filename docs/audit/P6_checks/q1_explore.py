import time, snowflake.connector

conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")

def q(label, sql, params=None, maxrows=200):
    t = time.time()
    cur.execute(sql, params or {})
    rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s")
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(str(x) for x in r))
    return rows

G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"

q("candidate Mykolaiv city education buyers", f"""
SELECT PROCURER_EDRPOU, ANY_VALUE(PROCURER_NAME) nm, ANY_VALUE(PROCURER_REGION) rg,
       COUNT(*) n_rows, COUNT(DISTINCT TENDER_ID) n_tenders
FROM {G}
WHERE (PROCURER_NAME ILIKE '%освіти%' AND PROCURER_NAME ILIKE '%Миколаївськ%' AND PROCURER_NAME ILIKE '%міськ%')
   OR PROCURER_EDRPOU = '02145010'
GROUP BY 1 ORDER BY n_tenders DESC
""")

q("column population for buyer 02145010", f"""
SELECT COUNT(*) n, COUNT(DISTINCT TENDER_ID) nt, COUNT(DISTINCT TENDER_HASH_ID) nh,
 COUNT(TOTAL_CONTRACT_AMOUNT) tca, COUNT(WINNING_AWARD_AMOUNT) waa, COUNT(VALUE_AMOUNT) va,
 COUNT(WINNING_SUPPLIER_EDRPOU) wse, COUNT(SIGNAL_UNIQUE_BIDDER_COUNT) sub, COUNT(SIGNAL_IS_SINGLE_BIDDER) sisb,
 COUNT(PROCUREMENT_METHOD_TYPE) pmt, COUNT(PROCUREMENT_METHOD) pm, COUNT(FLAG_NO_CALL_FOR_TENDER) fnc,
 COUNT(FLAG_RESTRICTED_PROCEDURE) frp, MIN(DATE_CREATED) dmin, MAX(DATE_CREATED) dmax,
 COUNT(DISTINCT VALUE_CURRENCY) ncur
FROM {G} WHERE PROCURER_EDRPOU = '02145010'
""")

q("status x method type (rows, distinct tenders)", f"""
SELECT STATUS, PROCUREMENT_METHOD, PROCUREMENT_METHOD_TYPE, COUNT(*) n, COUNT(DISTINCT TENDER_ID) nt,
  SUM(TOTAL_CONTRACT_AMOUNT) tca, SUM(WINNING_AWARD_AMOUNT) waa, SUM(VALUE_AMOUNT) va
FROM {G} WHERE PROCURER_EDRPOU = '02145010'
GROUP BY 1,2,3 ORDER BY nt DESC
""")

q("duplicate structure", f"""
SELECT n_per, COUNT(*) tenders FROM (
  SELECT TENDER_ID, COUNT(*) n_per FROM {G} WHERE PROCURER_EDRPOU='02145010' GROUP BY 1)
GROUP BY 1 ORDER BY 1
""")

q("currency", f"""
SELECT VALUE_CURRENCY, COUNT(*) FROM {G} WHERE PROCURER_EDRPOU='02145010' GROUP BY 1
""")
conn.close()
