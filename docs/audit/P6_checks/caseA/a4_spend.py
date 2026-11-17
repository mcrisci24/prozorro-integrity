from ca_common import connect, q
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
D = f"""d AS (SELECT TENDER_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STATUS, VALUE_AMOUNT va, VALUE_CURRENCY cur,
             WINNING_SUPPLIER_EDRPOU sup, WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, STAT_PRIMARY_CPV_4DIGIT cpv4,
             FLAG_IS_WARTIME_REGIME war, PROCURER_EDRPOU buyer,
             IFF(PROCUREMENT_METHOD_TYPE IN ('reporting','negotiation','negotiation.quick'),'direct','other') grp
       FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','02145010')
       QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)"""
conn, cur = connect()
try:
    print(q(cur, "status x grp 2018-2025", f"""WITH {D}
      SELECT buyer, STATUS, grp, COUNT(*) n, COUNT(sup) n_sup, ROUND(SUM(va)/1e6,2) va_m, ROUND(SUM(waa)/1e6,2) waa_m, ROUND(SUM(tca)/1e6,2) tca_m,
             COUNT_IF(cur<>'UAH') non_uah
      FROM d WHERE YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 GROUP BY 1,2,3 ORDER BY 1,2,3""").to_string())
    print(q(cur, "pmt 2018-2025, awarded (sup not null, status not cancelled/unsuccessful)", f"""WITH {D}
      SELECT buyer, pmt, COUNT(*) n, ROUND(SUM(waa)/1e6,2) waa_m, ROUND(SUM(va)/1e6,2) va_m
      FROM d WHERE YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')
      GROUP BY 1,2 ORDER BY 1, waa_m DESC NULLS LAST""").to_string())
    for lab, flt in [("A complete, waa", "STATUS='complete'"),
                     ("B sup not null & not cancelled/unsuccessful, waa", "sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')"),
                     ("C sup not null any status, waa", "sup IS NOT NULL")]:
        print(q(cur, "share " + lab, f"""WITH {D}
          SELECT buyer, COUNT(*) n, ROUND(SUM(waa)/1e6,2) tot_m, ROUND(SUM(IFF(grp='direct',waa,0))/1e6,2) direct_m,
                 ROUND(100*SUM(IFF(grp='direct',waa,0))/NULLIF(SUM(waa),0),1) direct_pct,
                 ROUND(SUM(IFF(sup='42459279',waa,0))/1e6,2) v42_m, ROUND(100*SUM(IFF(sup='42459279',waa,0))/NULLIF(SUM(waa),0),1) v42_pct
          FROM d WHERE YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND {flt} GROUP BY 1 ORDER BY 1""").to_string())
    print(q(cur, "by year 02142359 (awarded B)", f"""WITH {D}
      SELECT YEAR(DATE_CREATED) yr, COUNT(*) n, ROUND(SUM(waa)/1e6,2) tot_m, ROUND(SUM(IFF(grp='direct',waa,0))/1e6,2) direct_m,
             ROUND(SUM(IFF(sup='42459279',waa,0))/1e6,2) v42_m
      FROM d WHERE buyer='02142359' AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful') GROUP BY 1 ORDER BY 1""").to_string())
    print(q(cur, "top suppliers 02142359 2018-2025 (B)", f"""WITH {D}, s AS (
      SELECT sup, COUNT(*) n, SUM(waa) amt, SUM(IFF(grp='direct',waa,0)) dir, LISTAGG(DISTINCT pmt, ',') pmts, LISTAGG(DISTINCT cpv4, ',') cpvs,
             MIN(DATE_CREATED)::DATE mn, MAX(DATE_CREATED)::DATE mx
      FROM d WHERE buyer='02142359' AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful') GROUP BY 1)
      SELECT s.sup, e.NAME, e.REG_DATE, s.n, ROUND(s.amt/1e6,2) amt_m, ROUND(100*s.amt/SUM(s.amt) OVER (),1) pct, ROUND(s.dir/1e6,2) dir_m, s.pmts, s.cpvs, s.mn, s.mx
      FROM s LEFT JOIN PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 e ON e.EDRPOU=s.sup
      ORDER BY s.amt DESC NULLS LAST LIMIT 12""").to_string())
finally:
    conn.close()
