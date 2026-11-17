"""Benchmark: city-council education buyers, non-competitive value share and top-2 vendor share."""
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

# Materialise per-buyer metrics as a temp result via RESULT_SCAN-free approach: one CTE, several summaries.
CTE = f"""
WITH d AS (
  SELECT TENDER_ID, PROCURER_EDRPOU b, PROCURER_NAME nm, PROCURER_REGION rg, DATE_CREATED dc,
         PROCUREMENT_METHOD_TYPE pmt, STATUS, TOTAL_CONTRACT_AMOUNT tca, WINNING_SUPPLIER_EDRPOU sup,
         SIGNAL_UNIQUE_BIDDER_COUNT ubc
  FROM {G}
  WHERE PROCURER_NAME ILIKE '%%освіти%%' AND PROCURER_NAME ILIKE '%%міської ради%%'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1
), c AS (
  SELECT d.*, IFF(pmt IN ('reporting','negotiation','negotiation.quick'),1,0) nc_a,
         IFF(pmt IN ('reporting','negotiation','negotiation.quick') OR ubc = 1,1,0) nc_c,
         IFF(dc < '2022-02-24','pre','post') per
  FROM d WHERE STATUS = 'complete' AND COALESCE(tca,0) >= 0
), w AS (  -- windows: all, pre-invasion, since 1178
  SELECT 'all' win, c.* FROM c
  UNION ALL SELECT 'pre_inv', c.* FROM c WHERE dc < '2022-02-24'
  UNION ALL SELECT 'since_1178', c.* FROM c WHERE dc >= '2022-10-19'
), bs AS (
  SELECT win, b, sup, nc_a, SUM(tca) v FROM w GROUP BY 1,2,3,4
), top2_all AS (
  SELECT win, b, SUM(IFF(rk<=2, v, 0)) / NULLIF(SUM(v),0) top2_all FROM (
    SELECT win, b, sup, SUM(v) v, ROW_NUMBER() OVER (PARTITION BY win, b ORDER BY SUM(v) DESC NULLS LAST) rk
    FROM bs GROUP BY 1,2,3) GROUP BY 1,2
), top2_nc AS (
  SELECT win, b, SUM(IFF(rk<=2, v, 0)) / NULLIF(SUM(v),0) top2_nc FROM (
    SELECT win, b, sup, v, ROW_NUMBER() OVER (PARTITION BY win, b ORDER BY v DESC NULLS LAST) rk
    FROM bs WHERE nc_a = 1) GROUP BY 1,2
), pb AS (
  SELECT win, b, ANY_VALUE(nm) nm, ANY_VALUE(rg) rg,
    IFF(ANY_VALUE(nm) ILIKE 'управління освіти%%' OR ANY_VALUE(nm) ILIKE 'департамент освіти%%'
        OR ANY_VALUE(nm) ILIKE 'відділ освіти%%' OR ANY_VALUE(nm) ILIKE 'департамент гуманітарної%%', 1, 0) is_dept,
    COUNT(*) n, SUM(tca) tot, SUM(nc_a)/COUNT(*) cnt_a,
    SUM(IFF(nc_a=1,tca,0))/NULLIF(SUM(tca),0) val_a, SUM(IFF(nc_c=1,tca,0))/NULLIF(SUM(tca),0) val_c
  FROM w GROUP BY 1,2
), m AS (
  SELECT pb.*, t1.top2_all, t2.top2_nc FROM pb
  LEFT JOIN top2_all t1 USING (win, b) LEFT JOIN top2_nc t2 USING (win, b)
  WHERE pb.n >= %(minn)s
)
"""

SUMM = """
SELECT win, {grp} grp, COUNT(*) n_buyers,
  ROUND(MEDIAN(val_a)*100,1) med_val_a, ROUND(PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY val_a)*100,1) p25_val_a,
  ROUND(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY val_a)*100,1) p75_val_a,
  ROUND(MEDIAN(val_c)*100,1) med_val_c, ROUND(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY val_c)*100,1) p75_val_c,
  ROUND(MEDIAN(cnt_a)*100,1) med_cnt_a,
  ROUND(MEDIAN(top2_all)*100,1) med_top2_all, ROUND(MEDIAN(top2_nc)*100,1) med_top2_nc,
  ROUND(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY top2_nc)*100,1) p75_top2_nc
FROM m {where} GROUP BY 1,2 ORDER BY 1,2
"""
RANK = """
, r AS (
  SELECT m.*,
    PERCENT_RANK() OVER (PARTITION BY win ORDER BY val_a) pr_val_a,
    PERCENT_RANK() OVER (PARTITION BY win ORDER BY val_c) pr_val_c,
    PERCENT_RANK() OVER (PARTITION BY win ORDER BY cnt_a) pr_cnt_a,
    PERCENT_RANK() OVER (PARTITION BY win ORDER BY top2_nc) pr_top2_nc,
    PERCENT_RANK() OVER (PARTITION BY win ORDER BY top2_all) pr_top2_all,
    COUNT(*) OVER (PARTITION BY win) n_peers
  FROM m {where}
)
SELECT win, n_peers, n, ROUND(tot/1e6,1) tot_m, ROUND(val_a*100,1) val_a, ROUND(pr_val_a*100) pct_val_a,
  ROUND(val_c*100,1) val_c, ROUND(pr_val_c*100) pct_val_c, ROUND(cnt_a*100,1) cnt_a, ROUND(pr_cnt_a*100) pct_cnt_a,
  ROUND(top2_all*100,1) top2_all, ROUND(pr_top2_all*100) pct_top2_all,
  ROUND(top2_nc*100,1) top2_nc, ROUND(pr_top2_nc*100) pct_top2_nc
FROM r WHERE b = '02145010' ORDER BY win
"""

for minn in (200,):
    q(f"peer summary, all 'освіти'+'міської ради' buyers, n>={minn}", CTE + SUMM.format(grp="'all'", where=""), {"minn": minn})
    q(f"peer summary, departments only (name starts управління/департамент/відділ освіти), n>={minn}",
      CTE + SUMM.format(grp="'dept'", where="WHERE is_dept=1"), {"minn": minn})
    q("02145010 percentile among all peers", CTE + RANK.format(where=""), {"minn": minn})
    q("02145010 percentile among departments only", CTE + RANK.format(where="WHERE is_dept=1"), {"minn": minn})
    q("largest 20 department peers since 1178 (by value)", CTE + """
SELECT b, LEFT(nm,70) nm, LEFT(rg,20) rg, n, ROUND(tot/1e6,1) tot_m, ROUND(val_a*100,1) val_a, ROUND(val_c*100,1) val_c,
  ROUND(cnt_a*100,1) cnt_a, ROUND(top2_all*100,1) top2_all, ROUND(top2_nc*100,1) top2_nc
FROM m WHERE win='since_1178' AND is_dept=1 ORDER BY tot DESC LIMIT 20
""", {"minn": minn})
    q("largest 20 department peers pre-invasion (by value)", CTE + """
SELECT b, LEFT(nm,70) nm, LEFT(rg,20) rg, n, ROUND(tot/1e6,1) tot_m, ROUND(val_a*100,1) val_a, ROUND(val_c*100,1) val_c,
  ROUND(cnt_a*100,1) cnt_a, ROUND(top2_all*100,1) top2_all, ROUND(top2_nc*100,1) top2_nc
FROM m WHERE win='pre_inv' AND is_dept=1 ORDER BY tot DESC LIMIT 20
""", {"minn": minn})
conn.close()
