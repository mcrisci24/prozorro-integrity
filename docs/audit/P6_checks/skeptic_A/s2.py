"""Skeptic check of Case A on Peter's stated code 02142359 (Marhanets) and re-derive 02145010 headline numbers."""
import time, json, urllib.request, snowflake.connector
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
BASE = f"""
WITH d AS (
  SELECT TENDER_ID, TENDER_HASH_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STATUS,
         VALUE_AMOUNT va, WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, WINNING_SUPPLIER_EDRPOU sup,
         SIGNAL_UNIQUE_BIDDER_COUNT ubc, STAT_PRIMARY_CPV_4DIGIT cpv4
  FROM {G} WHERE PROCURER_EDRPOU = %(b)s
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1
), c AS (
  SELECT d.*, YEAR(DATE_CREATED) yr,
    IFF(pmt IN ('reporting','negotiation','negotiation.quick'),1,0) nc_a,
    IFF(pmt NOT IN ('reporting','negotiation','negotiation.quick') AND ubc = 1,1,0) sc
  FROM d WHERE STATUS = 'complete'
)"""
SH = """COUNT(*) n, ROUND(SUM(tca)/1e6,2) tca_m, ROUND(SUM(va)/1e6,2) va_m, ROUND(SUM(waa)/1e6,2) waa_m,
  ROUND(SUM(IFF(nc_a=1,tca,0))/NULLIF(SUM(tca),0)*100,1) pct_a_tca,
  ROUND(SUM(IFF(nc_a=1 OR sc=1,tca,0))/NULLIF(SUM(tca),0)*100,1) pct_c_tca,
  ROUND(SUM(IFF(nc_a=1,waa,0))/NULLIF(SUM(waa),0)*100,1) pct_a_waa,
  ROUND(SUM(IFF(nc_a=1 AND tca>=200000,tca,0))/NULLIF(SUM(tca),0)*100,1) pct_a_ge200k,
  ROUND(SUM(nc_a)/COUNT(*)*100,1) cnt_pct_a"""
M = {"b": "02142359"}
q("Marhanets status mix", BASE.replace("FROM d WHERE STATUS = 'complete'", "FROM d") + """
SELECT STATUS, COUNT(*) n, ROUND(SUM(tca)/1e6,2) tca_m, ROUND(SUM(va)/1e6,2) va_m FROM c GROUP BY 1 ORDER BY 2 DESC""", M)
q("Marhanets shares by window", BASE + f"""
SELECT 'all' w, {SH} FROM c UNION ALL SELECT '2017-2025', {SH} FROM c WHERE yr BETWEEN 2017 AND 2025
UNION ALL SELECT '2018-2025', {SH} FROM c WHERE yr BETWEEN 2018 AND 2025
UNION ALL SELECT 'pre_inv', {SH} FROM c WHERE DATE_CREATED < '2022-02-24'
UNION ALL SELECT 'since_1178', {SH} FROM c WHERE DATE_CREATED >= '2022-10-19'""", M)
q("Marhanets by year", BASE + f"SELECT yr, {SH} FROM c GROUP BY yr ORDER BY yr", M, maxrows=20)
q("Marhanets top vendors 2017-2025 (tca)", BASE + """
, v AS (SELECT sup, COUNT(*) n, SUM(tca) s, SUM(IFF(nc_a=1,tca,0)) s_a, LISTAGG(DISTINCT pmt, ',') pmts FROM c WHERE yr BETWEEN 2017 AND 2025 GROUP BY 1)
SELECT sup, n, ROUND(s/1e6,2) tca_m, ROUND(s/SUM(s) OVER ()*100,1) pct, ROUND(SUM(s) OVER (ORDER BY s DESC ROWS UNBOUNDED PRECEDING)/SUM(s) OVER ()*100,1) cum_pct,
  ROUND(s_a/1e6,2) direct_m, pmts FROM v ORDER BY s DESC""", M, maxrows=8)
q("Marhanets HHI by year on tca (pct^2)", BASE + """
, v AS (SELECT yr, sup, SUM(tca) s FROM c GROUP BY 1,2)
SELECT yr, COUNT(*) n_sup, ROUND(SUM(POWER(s/t*100,2))) hhi, ROUND(MAX(s/t)*100,1) top1
FROM (SELECT v.*, SUM(s) OVER (PARTITION BY yr) t FROM v) WHERE t>0 GROUP BY yr ORDER BY yr""", M, maxrows=20)
q("Marhanets large contracts (tca >= 5M)", BASE + """
SELECT TENDER_ID, TENDER_HASH_ID, DATE_CREATED, pmt, sup, cpv4, ubc, ROUND(va/1e6,2) va_m, ROUND(waa/1e6,2) waa_m, ROUND(tca/1e6,2) tca_m
FROM c WHERE tca >= 5e6 ORDER BY tca DESC""", M, maxrows=15)
# second vendor names
q("names for top vendors", """SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) nm FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED
 WHERE EDRPOU IN (SELECT WINNING_SUPPLIER_EDRPOU FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS WHERE PROCURER_EDRPOU='02142359' AND TOTAL_CONTRACT_AMOUNT>=5e6) GROUP BY 1""")
q("AMCU / strict pair / owners for 42459279", """
SELECT 'amcu_dec' src, COUNT(*) n FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE='42459279'
UNION ALL SELECT 'amcu_firm', COUNT(*) FROM PROZORRO.DEV.MC_V_AMCU_FIRMS WHERE EDRPOU='42459279'
UNION ALL SELECT 'strict_pair', COUNT(*) FROM PROZORRO.DEV.MC_V_STRICT_PAIRS WHERE FIRM_A='42459279' OR FIRM_B='42459279'""")
q("DASU monitorings on Marhanets tenders", f"""
WITH t AS (SELECT DISTINCT TENDER_HASH_ID h, WINNING_SUPPLIER_EDRPOU sup FROM {G} WHERE PROCURER_EDRPOU='02142359')
SELECT COUNT(*) n_mon, COUNT_IF(m.RAW_DATA:conclusion:violationOccurred::BOOLEAN) n_viol, COUNT_IF(t.sup='42459279') n_on_42459279,
  LISTAGG(DISTINCT IFF(t.sup='42459279', m.RAW_DATA:tender_id::STRING, NULL), ',') tids_42459279
FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m JOIN t ON m.RAW_DATA:tender_id::STRING = t.h""")
# re-derive reproduction's 02145010 headline numbers independently
N = {"b": "02145010"}
q("Mykolaiv headline: def c since invasion, def a since invasion", BASE + f"""
SELECT 'since_inv' w, {SH} FROM c WHERE DATE_CREATED >= '2022-02-24'
UNION ALL SELECT 'since_1178', {SH} FROM c WHERE DATE_CREATED >= '2022-10-19'""", N)
q("Mykolaiv top-2 of direct (a) since invasion", BASE + """
, v AS (SELECT sup, SUM(tca) s FROM c WHERE nc_a=1 AND DATE_CREATED >= '2022-02-24' GROUP BY 1)
SELECT sup, ROUND(s/1e6,1) m, ROUND(s/SUM(s) OVER ()*100,1) pct FROM v ORDER BY s DESC""", N, maxrows=4)
q("Mykolaiv tca/va ratio outliers, complete", BASE + """
SELECT COUNT_IF(tca > 1.5*va) n_tca_gt_15va, ROUND(SUM(IFF(tca > 1.5*va, tca-va,0))/1e6,1) excess_m,
 COUNT_IF(va IS NULL) n_va_null, COUNT_IF(tca=0) n_tca0 FROM c WHERE DATE_CREATED >= '2022-02-24'""", N)
print("\nQIDS", json.dumps(QIDS))
conn.close()
