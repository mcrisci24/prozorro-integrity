"""Decompose 'non-competitive (c)' value since 1178 by supplier; catering firm by period; sample hashes for name lookup."""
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
BASE = f"""
WITH d AS (
  SELECT TENDER_ID, TENDER_HASH_ID h, DATE_CREATED dc, PROCUREMENT_METHOD_TYPE pmt, STATUS, TOTAL_CONTRACT_AMOUNT tca,
         WINNING_SUPPLIER_EDRPOU sup, SIGNAL_UNIQUE_BIDDER_COUNT ubc, STAT_PRIMARY_CPV_4DIGIT cpv4
  FROM {G} WHERE PROCURER_EDRPOU = '02145010'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1
), c AS (
  SELECT d.*, IFF(pmt IN ('reporting','negotiation','negotiation.quick'),1,0) nc_a,
         IFF(pmt NOT IN ('reporting','negotiation','negotiation.quick') AND ubc=1,1,0) sbc,
         CASE WHEN dc < '2022-02-24' THEN '1_pre' WHEN dc < '2022-10-19' THEN '2_mid' ELSE '3_post1178' END per
  FROM d WHERE STATUS='complete'
)
"""
q("since 1178: value split into direct (a) vs single-bidder competitive, by supplier (top 6 each)", BASE + """
SELECT IFF(nc_a=1,'direct_a','single_bid_comp') kind, sup, COUNT(*) n, ROUND(SUM(tca)/1e6,1) m,
  ROUND(SUM(tca)/(SELECT SUM(tca) FROM c WHERE per='3_post1178')*100,1) pct_of_total
FROM c WHERE per='3_post1178' AND (nc_a=1 OR sbc=1)
GROUP BY 1,2 QUALIFY ROW_NUMBER() OVER (PARTITION BY kind ORDER BY SUM(tca) DESC) <= 6 ORDER BY 1, m DESC
""")
q("since 1178: kind totals", BASE + """
SELECT IFF(nc_a=1,'direct_a',IFF(sbc=1,'single_bid_comp','competitive_2plus')) kind, COUNT(*) n, ROUND(SUM(tca)/1e6,1) m,
  ROUND(SUM(tca)/SUM(SUM(tca)) OVER ()*100,1) pct
FROM c WHERE per='3_post1178' GROUP BY 1 ORDER BY 1
""")
q("since 1178: top-2 share of non-competitive (c) value", BASE + """
SELECT ROUND(SUM(IFF(rk<=2,v,0))/SUM(v)*100,1) top2_pct, LISTAGG(IFF(rk<=2,sup,NULL),',') top2 FROM (
 SELECT sup, SUM(tca) v, ROW_NUMBER() OVER (ORDER BY SUM(tca) DESC) rk FROM c
 WHERE per='3_post1178' AND (nc_a=1 OR sbc=1) GROUP BY 1)
""")
q("catering firm 05475854 by period: tenders, bidder counts, value", BASE + """
SELECT per, pmt, COUNT(*) n, ROUND(AVG(ubc),2) avg_ubc, SUM(IFF(ubc=1,1,0)) n_single, ROUND(SUM(tca)/1e6,1) m
FROM c WHERE sup='05475854' GROUP BY 1,2 ORDER BY 1,2
""")
q("school catering CPV 5551/5552/5552 all suppliers by period (competitive only)", BASE + """
SELECT per, cpv4, COUNT(*) n, ROUND(AVG(ubc),2) avg_ubc, SUM(IFF(ubc=1,1,0)) n_single, ROUND(SUM(tca)/1e6,1) m,
  LISTAGG(DISTINCT sup, ',') sups
FROM c WHERE cpv4 LIKE '555%' AND nc_a=0 GROUP BY 1,2 ORDER BY 1,2
""")
q("heat CPV 0932 by period", BASE + """
SELECT per, pmt, COUNT(*) n, ROUND(SUM(tca)/1e6,1) m, LISTAGG(DISTINCT sup, ',') sups
FROM c WHERE cpv4='0932' GROUP BY 1,2 ORDER BY 1,2
""")
q("pre-1178 unsuccessful competitive tenders (single-bid rule)", f"""
SELECT PROCUREMENT_METHOD_TYPE pmt, IFF(DATE_CREATED<'2022-02-24','pre','post') per, STATUS, COUNT(*) n,
  SUM(IFF(SIGNAL_UNIQUE_BIDDER_COUNT=1,1,0)) n_one_bid, SUM(IFF(SIGNAL_UNIQUE_BIDDER_COUNT=0,1,0)) n_zero
FROM {G} WHERE PROCURER_EDRPOU='02145010' AND STATUS='unsuccessful' GROUP BY 1,2,3 ORDER BY 1,2
""")
q("sample hash per vendor for API name lookup", BASE + """
SELECT sup, ANY_VALUE(h) h FROM c WHERE sup IN ('30083966','24789699','23399393','31448144') GROUP BY 1
""")
conn.close()
