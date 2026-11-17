"""Mykolaiv city education department (02145010): non-competitive shares, periods, top vendors."""
import time, snowflake.connector

conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")

def q(label, sql, params=None, maxrows=300):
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
BUYER = "02145010"

BASE = f"""
WITH d AS (
  SELECT TENDER_ID, TENDER_HASH_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, PROCUREMENT_METHOD pm, STATUS,
         VALUE_AMOUNT va, WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, WINNING_SUPPLIER_EDRPOU sup,
         SIGNAL_UNIQUE_BIDDER_COUNT ubc, SIGNAL_IS_SINGLE_BIDDER sb, STAT_PRIMARY_CPV_4DIGIT cpv4,
         FLAG_CPV_FOODSERVICE f_food, FLAG_CPV_ENERGY f_energy, FLAG_CPV_CONSTRUCTION f_constr
  FROM {G} WHERE PROCURER_EDRPOU = %(b)s
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1
), c AS (
  SELECT d.*,
    IFF(pmt IN ('reporting','negotiation','negotiation.quick'),1,0) nc_a,
    IFF(pm = 'limited',1,0) nc_b,
    IFF(pmt NOT IN ('reporting','negotiation','negotiation.quick') AND ubc = 1,1,0) single_comp,
    CASE WHEN DATE_CREATED < '2022-02-24' THEN '1_pre_invasion'
         WHEN DATE_CREATED < '2022-10-19' THEN '2_inv_to_1178'
         ELSE '3_post_1178' END period
  FROM d WHERE STATUS = 'complete'
)
"""

q("sample ids + ubc distribution on competitive complete", BASE + """
SELECT pmt, ubc, sb, COUNT(*) n, ANY_VALUE(TENDER_ID) tid_ex, ANY_VALUE(TENDER_HASH_ID) hash_ex
FROM c GROUP BY 1,2,3 ORDER BY 1,2
""", {"b": BUYER})

SHARES = """
  COUNT(*) n_all, SUM(nc_a) n_nc_a, SUM(nc_b) n_nc_b, SUM(GREATEST(nc_a,single_comp)) n_nc_c,
  ROUND(SUM(nc_a)/COUNT(*)*100,1) cnt_pct_a, ROUND(SUM(nc_b)/COUNT(*)*100,1) cnt_pct_b,
  ROUND(SUM(GREATEST(nc_a,single_comp))/COUNT(*)*100,1) cnt_pct_c,
  ROUND(SUM(tca)/1e6,1) tca_musd_uah, ROUND(SUM(IFF(nc_a=1,tca,0))/SUM(tca)*100,1) tca_pct_a,
  ROUND(SUM(IFF(nc_b=1,tca,0))/SUM(tca)*100,1) tca_pct_b,
  ROUND(SUM(IFF(GREATEST(nc_a,single_comp)=1,tca,0))/SUM(tca)*100,1) tca_pct_c,
  ROUND(SUM(waa)/1e6,1) waa_m, ROUND(SUM(IFF(nc_a=1,waa,0))/SUM(waa)*100,1) waa_pct_a,
  ROUND(SUM(IFF(GREATEST(nc_a,single_comp)=1,waa,0))/SUM(waa)*100,1) waa_pct_c,
  ROUND(SUM(va)/1e6,1) va_m, ROUND(SUM(IFF(nc_a=1,va,0))/SUM(va)*100,1) va_pct_a,
  ROUND(SUM(IFF(GREATEST(nc_a,single_comp)=1,va,0))/SUM(va)*100,1) va_pct_c,
  COUNT(tca) tca_pop, COUNT(waa) waa_pop, COUNT(va) va_pop
"""

q("shares: all years", BASE + f"SELECT 'all' w, {SHARES} FROM c", {"b": BUYER})
q("shares: since 2022-02-24", BASE + f"SELECT 'since_inv' w, {SHARES} FROM c WHERE DATE_CREATED >= '2022-02-24'", {"b": BUYER})
q("shares: since 2022-10-19", BASE + f"SELECT 'since_1178' w, {SHARES} FROM c WHERE DATE_CREATED >= '2022-10-19'", {"b": BUYER})
q("shares by period", BASE + f"SELECT period, {SHARES} FROM c GROUP BY 1 ORDER BY 1", {"b": BUYER})
q("shares by year", BASE + f"SELECT YEAR(DATE_CREATED) yr, {SHARES} FROM c GROUP BY 1 ORDER BY 1", {"b": BUYER})

q("value by method type x period (TCA, M UAH)", BASE + """
SELECT period, pmt, COUNT(*) n, ROUND(SUM(tca)/1e6,1) tca_m,
  ROUND(SUM(tca)/SUM(SUM(tca)) OVER (PARTITION BY period)*100,1) pct
FROM c GROUP BY 1,2 ORDER BY 1, tca_m DESC
""", {"b": BUYER})

q("reporting contracts by size bucket x period", BASE + """
SELECT period,
  CASE WHEN tca < 50000 THEN 'a <50k' WHEN tca < 200000 THEN 'b 50-200k' WHEN tca < 1500000 THEN 'c 200k-1.5M'
       WHEN tca < 10000000 THEN 'd 1.5-10M' ELSE 'e >=10M' END bucket,
  COUNT(*) n, ROUND(SUM(tca)/1e6,1) tca_m
FROM c WHERE nc_a = 1 GROUP BY 1,2 ORDER BY 1,2
""", {"b": BUYER})

q("non-competitive value by CPV4 (top 15)", BASE + """
SELECT cpv4, COUNT(*) n, ROUND(SUM(tca)/1e6,1) tca_m, ROUND(SUM(tca)/SUM(SUM(tca)) OVER ()*100,1) pct,
  MAX(f_food) food, MAX(f_energy) energy, MAX(f_constr) constr
FROM c WHERE nc_a = 1 GROUP BY 1 ORDER BY tca_m DESC LIMIT 15
""", {"b": BUYER})

TOP = """
SELECT sup, COUNT(*) n, ROUND(SUM(tca)/1e6,2) tca_m, ROUND(SUM(tca)/SUM(SUM(tca)) OVER ()*100,1) pct,
  SUM(nc_a) n_nc, ROUND(SUM(IFF(nc_a=1,tca,0))/1e6,2) nc_tca_m,
  LISTAGG(DISTINCT pmt, ',') pmts, MIN(DATE_CREATED)::DATE first_d, MAX(DATE_CREATED)::DATE last_d
FROM c {w} GROUP BY 1 ORDER BY tca_m DESC NULLS LAST LIMIT 8
"""
q("top vendors, all complete, all years (TCA)", BASE + TOP.format(w=""), {"b": BUYER})
q("top vendors, non-competitive (a) only, all years", BASE + TOP.format(w="WHERE nc_a=1"), {"b": BUYER})
q("top vendors, all complete, since 2022-02-24", BASE + TOP.format(w="WHERE DATE_CREATED >= '2022-02-24'"), {"b": BUYER})
q("top vendors, non-competitive (a), since 2022-02-24", BASE + TOP.format(w="WHERE nc_a=1 AND DATE_CREATED >= '2022-02-24'"), {"b": BUYER})
q("top vendors, all complete, since 2022-10-19", BASE + TOP.format(w="WHERE DATE_CREATED >= '2022-10-19'"), {"b": BUYER})
q("top vendors, nc (a), since 2022-10-19", BASE + TOP.format(w="WHERE nc_a=1 AND DATE_CREATED >= '2022-10-19'"), {"b": BUYER})

q("top-2 share summary by window and set (TCA and WAA)", BASE + """
, s AS (
  SELECT 'all' w, 'all' st, sup, SUM(tca) v, SUM(waa) v2 FROM c GROUP BY sup
  UNION ALL SELECT 'all','nc_a', sup, SUM(tca), SUM(waa) FROM c WHERE nc_a=1 GROUP BY sup
  UNION ALL SELECT 'all','nc_c', sup, SUM(tca), SUM(waa) FROM c WHERE GREATEST(nc_a,single_comp)=1 GROUP BY sup
  UNION ALL SELECT 'since_inv','all', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED>='2022-02-24' GROUP BY sup
  UNION ALL SELECT 'since_inv','nc_a', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED>='2022-02-24' AND nc_a=1 GROUP BY sup
  UNION ALL SELECT 'since_1178','all', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED>='2022-10-19' GROUP BY sup
  UNION ALL SELECT 'since_1178','nc_a', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED>='2022-10-19' AND nc_a=1 GROUP BY sup
  UNION ALL SELECT 'pre_inv','all', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED<'2022-02-24' GROUP BY sup
  UNION ALL SELECT 'pre_inv','nc_a', sup, SUM(tca), SUM(waa) FROM c WHERE DATE_CREATED<'2022-02-24' AND nc_a=1 GROUP BY sup
), r AS (
  SELECT s.*, ROW_NUMBER() OVER (PARTITION BY w, st ORDER BY v DESC NULLS LAST) rk,
         ROW_NUMBER() OVER (PARTITION BY w, st ORDER BY v2 DESC NULLS LAST) rk2 FROM s
)
SELECT w, st, COUNT(*) n_sup, ROUND(SUM(v)/1e6,1) tot_m,
  ROUND(SUM(IFF(rk=1,v,0))/SUM(v)*100,1) top1_pct, ROUND(SUM(IFF(rk<=2,v,0))/SUM(v)*100,1) top2_pct_tca,
  ROUND(SUM(IFF(rk2<=2,v2,0))/SUM(v2)*100,1) top2_pct_waa,
  LISTAGG(IFF(rk<=2, sup, NULL), ',') WITHIN GROUP (ORDER BY rk) top2
FROM r GROUP BY 1,2 ORDER BY 1,2
""", {"b": BUYER})

q("largest 15 complete tenders by TCA", BASE + """
SELECT TENDER_ID, DATE_CREATED::DATE d, pmt, ubc, ROUND(tca/1e6,2) tca_m, ROUND(waa/1e6,2) waa_m, sup, cpv4
FROM c ORDER BY tca DESC NULLS LAST LIMIT 15
""", {"b": BUYER})
conn.close()
