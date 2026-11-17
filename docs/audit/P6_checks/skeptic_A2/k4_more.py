"""Follow-ups: CPI month ratios, per-year HHI, direct CPV mix, DASU conclusion text, sister firms."""
from k_common import connect, q, dump_log
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
CPI = "PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY"
conn, cur = connect()
try:
    q(cur, "CPI ratio CPI(m)/CPI(2021-12), 2023-06..2024-03", f"""SELECT "month" m, ROUND("cpi_index" / (SELECT "cpi_index" FROM {CPI} WHERE "month"='2021-12'), 4) ratio
      FROM {CPI} WHERE "month" BETWEEN '2023-01' AND '2024-03' ORDER BY 1""")
    D = f"""cpi AS (SELECT "month" m, "cpi_index" ci FROM {CPI}),
d AS (SELECT TENDER_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STATUS, WINNING_SUPPLIER_EDRPOU sup,
      COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT,0), WINNING_AWARD_AMOUNT) amt, STAT_PRIMARY_CPV_4DIGIT cpv4
      FROM {G} WHERE PROCURER_EDRPOU='02142359'
      QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC, TENDER_HASH_ID)=1),
k AS (SELECT d.*, YEAR(DATE_CREATED) yr, IFF(pmt IN ('reporting','negotiation','negotiation.quick'),1,0) dir,
      (SELECT ci FROM cpi WHERE m='2021-12')/c.ci rf FROM d LEFT JOIN cpi c ON c.m=TO_CHAR(DATE_CREATED,'YYYY-MM')
      WHERE sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful'))"""
    q(cur, "per-year HHI 02142359 (nominal and real tca), n awards", f"""WITH {D},
s AS (SELECT yr, sup, COUNT(*) n, SUM(amt) a, SUM(amt*rf) ra FROM k GROUP BY 1,2),
r AS (SELECT yr, sup, n, a/SUM(a) OVER (PARTITION BY yr) sh, ra/SUM(ra) OVER (PARTITION BY yr) rsh FROM s)
SELECT yr, SUM(n) n_awards, COUNT(*) nsup, ROUND(10000*SUM(sh*sh)) hhi_nom, ROUND(10000*SUM(rsh*rsh)) hhi_real, ROUND(100*MAX(sh),1) top1_pct
FROM r GROUP BY 1 ORDER BY 1""")
    q(cur, "direct CPV4 mix 2018-2025 nominal tca", f"""WITH {D}
SELECT cpv4, COUNT(*) n, ROUND(SUM(amt)/1e6,2) a_m, ROUND(100*SUM(amt)/SUM(SUM(amt)) OVER (),1) pct FROM k
WHERE yr BETWEEN 2018 AND 2025 AND dir=1 GROUP BY 1 ORDER BY a_m DESC LIMIT 5""")
    q(cur, "DASU conclusion text for the two 42459279 monitorings", f"""SELECT t.TENDER_ID, m.RAW_DATA:id::STRING mid,
   m.RAW_DATA:conclusion:violationType::STRING vtype,
   LEFT(m.RAW_DATA:conclusion:auditFinding::STRING, 1500) finding,
   LEFT(m.RAW_DATA:conclusion:stringsAttached::STRING, 600) strings,
   LEFT(m.RAW_DATA:eliminationReport:description::STRING, 600) elim,
   LEFT(m.RAW_DATA:eliminationResolution:description::STRING, 400) elim_res,
   m.RAW_DATA:eliminationResolution:result::STRING elim_result,
   LEFT(ARRAY_TO_STRING(m.RAW_DATA:reasons, ','),200) reasons, LEFT(ARRAY_TO_STRING(m.RAW_DATA:procuringStages, ','),200) stages
FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m
JOIN (SELECT DISTINCT TENDER_ID, TENDER_HASH_ID FROM {G} WHERE TENDER_ID IN ('UA-2023-12-14-022180-a','UA-2023-06-21-007092-a')) t
  ON t.TENDER_HASH_ID = m.RAW_DATA:tender_id::STRING""", show=10)
    q(cur, "sister firms of Padashulia: wins, value, Marhanets-named buyers", f"""WITH t AS (SELECT TENDER_ID, WINNING_SUPPLIER_EDRPOU sup, PROCURER_NAME, STATUS,
   COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT,0), WINNING_AWARD_AMOUNT) amt, DATE_CREATED
   FROM {G} WHERE TENDER_ID IN (SELECT DISTINCT TENDER_ID FROM {G} WHERE WINNING_SUPPLIER_EDRPOU IN ('37143481','44040901'))
   QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC, TENDER_HASH_ID)=1)
SELECT sup, COUNT(*) n, ROUND(SUM(amt)/1e6,2) amt_m, MIN(YEAR(DATE_CREATED)) y0, MAX(YEAR(DATE_CREATED)) y1,
   COUNT_IF(PROCURER_NAME ILIKE '%Марганец%') n_marh FROM t
WHERE sup IN ('37143481','44040901') AND STATUS NOT IN ('cancelled','unsuccessful') GROUP BY 1""")
finally:
    dump_log()
    conn.close()
