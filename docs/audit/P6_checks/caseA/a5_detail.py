from ca_common import connect, q
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
D = f"""d AS (SELECT TENDER_ID, TENDER_HASH_ID, DATE_CREATED, DATE_AWARDED, DATE_CONTRACT_SIGNED, PROCUREMENT_METHOD_TYPE pmt, STATUS, VALUE_AMOUNT va,
             WINNING_SUPPLIER_EDRPOU sup, WINNING_AWARD_AMOUNT waa, TOTAL_CONTRACT_AMOUNT tca, STAT_PRIMARY_CPV_4DIGIT cpv4,
             FLAG_IS_WARTIME_REGIME war, PROCURER_EDRPOU buyer, SIGNAL_UNIQUE_BIDDER_COUNT nb, SIGNAL_ITEM_COUNT items,
             IFF(PROCUREMENT_METHOD_TYPE IN ('reporting','negotiation','negotiation.quick'),'direct','other') grp
       FROM {G} WHERE PROCURER_EDRPOU IN ('02142359','02145010','03340989') OR WINNING_SUPPLIER_EDRPOU='42459279'
       QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)"""
conn, cur = connect()
try:
    print(q(cur, "largest tenders 02142359", f"""WITH {D}
      SELECT TENDER_ID, DATE_CREATED::DATE dc, DATE_CONTRACT_SIGNED::DATE ds, pmt, STATUS, sup, ROUND(va/1e6,2) va_m, ROUND(waa/1e6,2) waa_m, ROUND(tca/1e6,2) tca_m, cpv4, items, war
      FROM d WHERE buyer='02142359' ORDER BY GREATEST(COALESCE(va,0),COALESCE(waa,0),COALESCE(tca,0)) DESC LIMIT 15""").to_string())
    print(q(cur, "42459279 contracts with Marhanets bodies", f"""WITH {D}
      SELECT buyer, TENDER_ID, DATE_CREATED::DATE dc, DATE_CONTRACT_SIGNED::DATE ds, pmt, STATUS, ROUND(va/1e6,2) va_m, ROUND(waa/1e6,2) waa_m, ROUND(tca/1e6,2) tca_m, cpv4, nb, war
      FROM d WHERE sup='42459279' AND buyer IN ('02142359','03340989') ORDER BY dc""").to_string())
    print(q(cur, "42459279 all buyers: pmt x cpv", f"""WITH {D}
      SELECT pmt, cpv4, COUNT(*) n, ROUND(SUM(waa)/1e6,2) waa_m, MIN(DATE_CREATED)::DATE mn, MAX(DATE_CREATED)::DATE mx
      FROM d WHERE sup='42459279' GROUP BY 1,2 ORDER BY waa_m DESC""").to_string())
    print(q(cur, "wartime split (awarded, 2018-2025)", f"""WITH {D}
      SELECT buyer, IFF(DATE_CREATED>='2022-02-24','wartime','prewar') per, grp, COUNT(*) n, ROUND(SUM(waa)/1e6,2) waa_m, ROUND(SUM(va)/1e6,2) va_m
      FROM d WHERE buyer IN ('02142359','02145010') AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')
      GROUP BY 1,2,3 ORDER BY 1,2,3""").to_string())
    print(q(cur, "direct awards top CPV 02142359", f"""WITH {D}
      SELECT cpv4, COUNT(*) n, ROUND(SUM(waa)/1e6,2) waa_m, ROUND(100*SUM(waa)/SUM(SUM(waa)) OVER (),1) pct, COUNT(DISTINCT sup) nsup
      FROM d WHERE buyer='02142359' AND grp='direct' AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')
      GROUP BY 1 ORDER BY waa_m DESC LIMIT 10""").to_string())
    print(q(cur, "top suppliers 02145010 (Mykolaiv) 2018-2025", f"""WITH {D}, s AS (
      SELECT sup, COUNT(*) n, SUM(waa) amt, SUM(IFF(grp='direct',waa,0)) dir FROM d
      WHERE buyer='02145010' AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025 AND sup IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful') GROUP BY 1)
      SELECT s.sup, e.NAME, s.n, ROUND(s.amt/1e6,2) amt_m, ROUND(100*s.amt/SUM(s.amt) OVER (),1) pct, ROUND(s.dir/1e6,2) dir_m
      FROM s LEFT JOIN PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 e ON e.EDRPOU=s.sup ORDER BY s.amt DESC LIMIT 5""").to_string())
    print(q(cur, "edr+owners water KP 03340989 and heat suppliers", """SELECT e.EDRPOU, e.NAME, e.REG_DATE, e.STAN, o.ROLE, o.PARTY_NORM
      FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 e LEFT JOIN PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST o ON o.EDRPOU=e.EDRPOU
      WHERE e.EDRPOU IN ('03340989','40371795','45147150') ORDER BY 1,5""").to_string())
finally:
    conn.close()
