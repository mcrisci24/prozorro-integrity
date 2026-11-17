from ca_common import connect, q
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
D = f"""d AS (SELECT TENDER_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STAT_PRIMARY_CPV_4DIGIT cpv4, WINNING_SUPPLIER_EDRPOU sup,
             COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT,0), WINNING_AWARD_AMOUNT) amt,
             IFF(PROCUREMENT_METHOD_TYPE IN ('reporting','negotiation','negotiation.quick'),1,0) dir
       FROM {G} WHERE PROCURER_EDRPOU='02142359' AND WINNING_SUPPLIER_EDRPOU IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')
       QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)"""
W = "YEAR(DATE_CREATED) BETWEEN 2018 AND 2025"
conn, cur = connect()
try:
    print(q(cur, "wartime share of direct money (tca|waa)", f"""WITH {D}
      SELECT ROUND(SUM(IFF(dir=1,amt,0))/1e6,2) direct_m, ROUND(SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24',amt,0))/1e6,2) direct_war_m,
             ROUND(100*SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24',amt,0))/SUM(IFF(dir=1,amt,0)),1) war_pct_of_direct,
             ROUND(100*SUM(IFF(dir=1 AND DATE_CREATED>='2022-02-24' AND sup<>'42459279',amt,0))/NULLIF(SUM(IFF(dir=1 AND sup<>'42459279',amt,0)),0),1) war_pct_excl_v42
      FROM d WHERE {W}""").to_string(index=False))
    print(q(cur, "direct top CPV4 (tca|waa)", f"""WITH {D}
      SELECT cpv4, COUNT(*) n, ROUND(SUM(amt)/1e6,2) amt_m, ROUND(100*SUM(amt)/SUM(SUM(amt)) OVER (),1) pct, COUNT(DISTINCT sup) nsup,
             LISTAGG(DISTINCT pmt, ',') pmts
      FROM d WHERE {W} AND dir=1 GROUP BY 1 ORDER BY amt_m DESC LIMIT 8""").to_string(index=False))
    print(q(cur, "robustness: without UA-2023-12-14-022180-a", f"""WITH {D}, s AS (SELECT sup, SUM(amt) a, SUM(IFF(dir=1,amt,0)) da FROM d
         WHERE {W} AND TENDER_ID<>'UA-2023-12-14-022180-a' GROUP BY 1),
       r AS (SELECT sup, a, da, a/SUM(a) OVER () sh, ROW_NUMBER() OVER (ORDER BY a DESC) rk FROM s)
      SELECT ROUND(SUM(a)/1e6,2) total_m, ROUND(100*SUM(da)/SUM(a),1) direct_pct, MAX(IFF(rk=1,sup,NULL)) top1, ROUND(100*MAX(IFF(rk=1,sh,0)),1) top1_pct,
             ROUND(100*SUM(IFF(rk<=2,sh,0)),1) top2_pct, ROUND(10000*SUM(sh*sh)) hhi FROM r""").to_string(index=False))
    print(q(cur, "42459279 wins by year", f"""WITH t AS (SELECT * FROM {G} WHERE WINNING_SUPPLIER_EDRPOU='42459279'
          QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
      SELECT YEAR(DATE_CREATED) yr, COUNT(*) n, COUNT(DISTINCT PROCURER_EDRPOU) nbuyers, ROUND(SUM(WINNING_AWARD_AMOUNT)/1e6,2) waa_m,
             LISTAGG(DISTINCT PROCUREMENT_METHOD_TYPE, ',') pmts FROM t GROUP BY 1 ORDER BY 1""").to_string(index=False))
finally:
    conn.close()
