"""Skeptic re-derivation of Case A (buyer 02142359, vendor 42459279). Dedup FIRST over all rows, filter after."""
from k_common import connect, q, dump_log
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
CPI = "PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY"
LY = "UA-2023-12-14-022180-a"
DIRECT = "('reporting','negotiation','negotiation.quick')"
KEEP = "WHERE sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')"


def base(b, keep=True):
    return f"""
cpi AS (SELECT "month" m, "cpi_index" ci FROM {CPI}),
d AS (SELECT TENDER_ID, TENDER_HASH_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STATUS, VALUE_AMOUNT va, VALUE_CURRENCY cur,
             WINNING_SUPPLIER_EDRPOU sup, WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, STAT_PRIMARY_CPV_4DIGIT cpv4
      FROM {G} WHERE PROCURER_EDRPOU = '{b}'
      QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC, TENDER_HASH_ID) = 1),
k AS (SELECT d.*, YEAR(DATE_CREATED) yr, IFF(pmt IN {DIRECT},1,0) dir,
             COALESCE(NULLIF(tca,0), waa) amt,
             (SELECT ci FROM cpi WHERE m='2021-12') / c.ci rf
      FROM d LEFT JOIN cpi c ON c.m = TO_CHAR(d.DATE_CREATED,'YYYY-MM')
      {KEEP if keep else ''})"""


def headline(b, types="n_tca, n_waa, n_va, r_tca, r_waa, r_va, n_tca_xly, r_tca_xly"):
    return f"""WITH {base(b)},
u AS (SELECT TENDER_ID, yr, sup, dir, amt::FLOAT n_tca, waa::FLOAT n_waa, va::FLOAT n_va, (amt*rf)::FLOAT r_tca,
             (waa*rf)::FLOAT r_waa, (va*rf)::FLOAT r_va,
             IFF(TENDER_ID='{LY}', NULL, amt)::FLOAT n_tca_xly, IFF(TENDER_ID='{LY}', NULL, amt*rf)::FLOAT r_tca_xly FROM k),
p AS (SELECT * FROM u UNPIVOT (a FOR amt_type IN ({types}))),
win AS (SELECT '2017-2025' w, 2017 y0 UNION ALL SELECT '2018-2025', 2018),
s AS (SELECT w, amt_type, sup, COUNT(*) n, SUM(a) a, SUM(IFF(dir=1,a,0)) da FROM p JOIN win ON yr BETWEEN y0 AND 2025 GROUP BY 1,2,3),
r AS (SELECT s.*, a/SUM(a) OVER (PARTITION BY w, amt_type) sh, ROW_NUMBER() OVER (PARTITION BY w, amt_type ORDER BY a DESC) rk FROM s)
SELECT w, amt_type, SUM(n) n_tenders, ROUND(SUM(a)/1e6,2) tot_m, ROUND(100*SUM(da)/SUM(a),1) dir_pct,
       ROUND(SUM(IFF(sup='42459279',a,0))/1e6,2) v42_m, ROUND(100*SUM(IFF(sup='42459279',sh,0)),1) v42_pct,
       MAX(IFF(rk=1,sup,NULL)) top1, ROUND(100*MAX(IFF(rk=1,sh,0)),1) top1_pct, MAX(IFF(rk=2,sup,NULL)) top2,
       ROUND(100*SUM(IFF(rk<=2,sh,0)),1) top2_pct, ROUND(10000*SUM(sh*sh)) hhi
FROM r GROUP BY 1,2 ORDER BY 1,2"""


conn, cur = connect()
try:
    q(cur, "A identity in GOLD (all rows)", f"""
SELECT PROCURER_EDRPOU, COUNT(*) n_rows, COUNT(DISTINCT TENDER_ID) n_tid, COUNT(DISTINCT TENDER_HASH_ID) n_hash,
       COUNT(DISTINCT PROCURER_NAME) n_names, ANY_VALUE(PROCURER_REGION) region, MIN(DATE_CREATED)::DATE mn, MAX(DATE_CREATED)::DATE mx,
       COUNT_IF(VALUE_CURRENCY<>'UAH') non_uah
FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','02145010') GROUP BY 1 ORDER BY 1""")
    q(cur, "A2 names under each code", f"""SELECT PROCURER_EDRPOU, PROCURER_NAME, PROCURER_REGION, COUNT(*) n FROM {G}
      WHERE PROCURER_EDRPOU IN ('02142359','02145010') GROUP BY 1,2,3 ORDER BY 1, n DESC""")
    q(cur, "A3 lot-bids buyer names", """SELECT BUYER_ID, BUYER_NAME, BUYER_REGION, COUNT(DISTINCT TID) n_tid FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED
      WHERE BUYER_ID IN ('02142359','02145010') GROUP BY 1,2,3 ORDER BY 1""")
    q(cur, "A4 EDR entity names", """SELECT EDRPOU, NAME, REG_DATE, STAN FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929
      WHERE EDRPOU IN ('02142359','02145010','42459279','40371795','45147150','03340989','05475854','37143481','44040901') ORDER BY 1""")
    q(cur, "B status x method 02142359 2018-2025 (dedup-first, no filter)", f"""WITH {base('02142359', keep=False)}
SELECT STATUS, dir, (sup IS NOT NULL) has_sup, COUNT(*) n, ROUND(SUM(amt)/1e6,2) amt_m, ROUND(SUM(va)/1e6,2) va_m, COUNT_IF(cur<>'UAH') non_uah
FROM k WHERE yr BETWEEN 2018 AND 2025 GROUP BY 1,2,3 ORDER BY 1,2,3""")
    q(cur, "C headline variants 02142359 (n_=nominal, r_=real Dec-2021 UAH via DATE_CREATED month)", headline('02142359'))
    q(cur, "C2 per-year 02142359 (nominal tca, real tca)", f"""WITH {base('02142359')}
SELECT yr, COUNT(*) n, ROUND(SUM(amt)/1e6,2) n_m, ROUND(SUM(amt*rf)/1e6,2) r_m, ROUND(AVG(rf),3) avg_rf,
       ROUND(SUM(IFF(dir=1,amt,0))/1e6,2) n_dir_m, ROUND(SUM(IFF(sup='42459279',amt,0))/1e6,2) v42_m
FROM k WHERE yr BETWEEN 2016 AND 2026 GROUP BY 1 ORDER BY 1""")
    q(cur, "C3 2023 buyer-year HHI + top1 (nominal tca)", f"""WITH {base('02142359')}, s AS (SELECT sup, SUM(amt) a FROM k WHERE yr=2023 GROUP BY 1),
r AS (SELECT sup, a/SUM(a) OVER () sh FROM s)
SELECT COUNT(*) nsup, ROUND(10000*SUM(sh*sh)) hhi, ROUND(100*MAX(sh),1) top1 FROM r""")
    q(cur, "C4 wartime share of direct money 2018-2025 (nominal tca)", f"""WITH {base('02142359')}
SELECT ROUND(SUM(IFF(dir=1,amt,0))/1e6,2) dir_m, ROUND(SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24',amt,0))/1e6,2) dir_war_m,
  ROUND(100*SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24',amt,0))/SUM(IFF(dir=1,amt,0)),1) war_pct,
  ROUND(100*SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24' AND sup<>'42459279',amt,0))/SUM(IFF(dir=1 AND sup<>'42459279',amt,0)),1) war_pct_x42
FROM k WHERE yr BETWEEN 2018 AND 2025""")
    q(cur, "C5 top vendors 02142359 2018-2025 nominal tca", f"""WITH {base('02142359')}, s AS (SELECT sup, COUNT(*) n, SUM(amt) a, SUM(amt*rf) ra,
   LISTAGG(DISTINCT pmt, ',') pmts, LISTAGG(DISTINCT cpv4, ',') cpvs, MIN(yr) y0, MAX(yr) y1 FROM k WHERE yr BETWEEN 2018 AND 2025 GROUP BY 1)
SELECT sup, n, ROUND(a/1e6,2) a_m, ROUND(100*a/SUM(a) OVER (),1) pct, ROUND(ra/1e6,2) real_m, ROUND(100*ra/SUM(ra) OVER (),1) real_pct,
   pmts, cpvs, y0, y1 FROM s ORDER BY a DESC LIMIT 5""")
    q(cur, "D lyceum tender: every GOLD row", f"""SELECT TENDER_ID, TENDER_HASH_ID, PROCURER_EDRPOU, DATE_CREATED, DATE_MODIFIED, STATUS, PROCUREMENT_METHOD_TYPE,
  VALUE_AMOUNT, WINNING_AWARD_AMOUNT, TOTAL_CONTRACT_AMOUNT, WINNING_SUPPLIER_EDRPOU, STAT_PRIMARY_CPV_4DIGIT FROM {G} WHERE TENDER_ID='{LY}'""")
    q(cur, "D2 any GOLD row carrying the lyceum amount (duplicate publication check)", f"""SELECT TENDER_ID, PROCURER_EDRPOU, STATUS, PROCUREMENT_METHOD_TYPE, DATE_CREATED::DATE dc,
  VALUE_AMOUNT, WINNING_AWARD_AMOUNT, TOTAL_CONTRACT_AMOUNT, WINNING_SUPPLIER_EDRPOU FROM {G}
  WHERE VALUE_AMOUNT BETWEEN 233175000 AND 233176000 OR TOTAL_CONTRACT_AMOUNT BETWEEN 233175000 AND 233176000
     OR WINNING_AWARD_AMOUNT BETWEEN 233175000 AND 233176000""")
    q(cur, "E 42459279 rows vs tenders, all statuses", f"""SELECT COUNT(*) n_rows, COUNT(DISTINCT TENDER_ID) n_tid FROM {G} WHERE WINNING_SUPPLIER_EDRPOU='42459279'""")
    q(cur, "E2 Marhanets edu + water: 42459279 tenders and any 2023+ tender >20M, dedup-first, all statuses", f"""WITH t AS (
  SELECT TENDER_ID, PROCURER_EDRPOU, STATUS, PROCUREMENT_METHOD_TYPE pmt, DATE_CREATED::DATE dc, VALUE_AMOUNT va,
         WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, STAT_PRIMARY_CPV_4DIGIT cpv4, WINNING_SUPPLIER_EDRPOU sup
  FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','03340989')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC, TENDER_HASH_ID)=1)
SELECT * FROM t WHERE sup='42459279' OR (dc >= '2023-01-01' AND GREATEST(COALESCE(va,0),COALESCE(tca,0)) > 20e6) ORDER BY dc""")
    q(cur, "E3 42459279 lifetime by year, dedup-first then filter", f"""WITH t AS (SELECT TENDER_ID, PROCURER_EDRPOU b, STATUS, DATE_CREATED,
  WINNING_SUPPLIER_EDRPOU sup, COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT,0), WINNING_AWARD_AMOUNT) amt, WINNING_AWARD_AMOUNT waa
  FROM {G} WHERE TENDER_ID IN (SELECT DISTINCT TENDER_ID FROM {G} WHERE WINNING_SUPPLIER_EDRPOU='42459279')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC, TENDER_HASH_ID)=1)
SELECT YEAR(DATE_CREATED) yr, COUNT(*) n, COUNT(DISTINCT b) nb, ROUND(SUM(amt)/1e6,2) amt_m, ROUND(SUM(waa)/1e6,2) waa_m,
  COUNT_IF(waa BETWEEN 190000 AND 200000) n_190_200, ROUND(SUM(IFF(b IN ('02142359','03340989'),amt,0))/1e6,2) marh_m
FROM t WHERE sup='42459279' AND STATUS NOT IN ('cancelled','unsuccessful') GROUP BY ROLLUP(YEAR(DATE_CREATED)) ORDER BY 1""")
    q(cur, "I Mykolaiv 02145010 headline", headline('02145010', types="n_tca, n_waa, r_tca"))
    q(cur, "J owners of 42459279 / 40371795", """SELECT EDRPOU, ROLE, PARTY_NORM, IS_CORPORATE FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST
      WHERE EDRPOU IN ('42459279','40371795') ORDER BY 1,2""")
    q(cur, "J2 person keys on 42459279: national firm counts", """WITH o AS (SELECT EDRPOU,
   REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') pk
   FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST WHERE NOT COALESCE(IS_CORPORATE,FALSE))
SELECT pk, LENGTH(pk) len, COUNT(DISTINCT EDRPOU) n_firms, LISTAGG(DISTINCT EDRPOU, ',') firms FROM o
WHERE pk IN (SELECT pk FROM o WHERE EDRPOU='42459279') GROUP BY 1,2""")
    q(cur, "K AMCU decisions", """SELECT CODE, FIRM_NAME, DECISION_NUMBER, DECISION_DATE, AMCU_BODY, COURT_CASE, COURT_OUTCOME, COURT_STATUS, SRC
   FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE IN ('42459279','40371795','02142359','03340989','37143481','44040901')""")
    q(cur, "L DASU monitorings on Marhanets edu + 42459279 tenders", f"""WITH t AS (SELECT DISTINCT TENDER_ID, TENDER_HASH_ID, PROCURER_EDRPOU,
   WINNING_SUPPLIER_EDRPOU FROM {G} WHERE PROCURER_EDRPOU='02142359' OR WINNING_SUPPLIER_EDRPOU='42459279')
SELECT t.TENDER_ID, t.PROCURER_EDRPOU, t.WINNING_SUPPLIER_EDRPOU, m.RAW_DATA:status::STRING st, m.RAW_DATA:dateCreated::STRING dcr,
   m.RAW_DATA:conclusion:violationOccurred::STRING vio, m.RAW_DATA:conclusion:violationType::STRING vtype
FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m JOIN t ON t.TENDER_HASH_ID = m.RAW_DATA:tender_id::STRING ORDER BY dcr""")
finally:
    dump_log()
    conn.close()
