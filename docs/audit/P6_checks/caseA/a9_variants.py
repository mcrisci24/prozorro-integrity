from ca_common import connect, q
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
D = f"""d AS (SELECT TENDER_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE pmt, STATUS, VALUE_AMOUNT va, WINNING_SUPPLIER_EDRPOU sup,
             WINNING_AWARD_AMOUNT waa, NULLIF(TOTAL_CONTRACT_AMOUNT,0) tca,
             IFF(PROCUREMENT_METHOD_TYPE IN ('reporting','negotiation','negotiation.quick'),1,0) dir
       FROM {G} WHERE PROCURER_EDRPOU='02142359' AND WINNING_SUPPLIER_EDRPOU IS NOT NULL AND STATUS NOT IN ('cancelled','unsuccessful')
       QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)"""
conn, cur = connect()
try:
    rows = []
    for col in ["waa", "tca", "va", "COALESCE(tca,waa)"]:
        for y0 in (2017, 2018):
            r = q(cur, f"variant {col} {y0}-2025", f"""WITH {D}, s AS (SELECT sup, SUM({col}) amt, SUM(IFF(dir=1,{col},0)) damt FROM d
                  WHERE YEAR(DATE_CREATED) BETWEEN {y0} AND 2025 GROUP BY 1),
                r AS (SELECT sup, amt, damt, ROW_NUMBER() OVER (ORDER BY amt DESC NULLS LAST) rk, amt/SUM(amt) OVER () sh FROM s)
              SELECT '{col}' amount_col, '{y0}-2025' win, ROUND(SUM(amt)/1e6,2) total_m, ROUND(100*SUM(damt)/SUM(amt),1) direct_pct,
                ROUND(100*MAX(IFF(sup='42459279',sh,0)),1) v42_pct, MAX(IFF(rk=2,sup,NULL)) second_sup, ROUND(100*MAX(IFF(rk=2,sh,0)),1) second_pct,
                ROUND(100*SUM(IFF(rk<=2,sh,0)),1) top2_pct, ROUND(10000*SUM(sh*sh)) hhi_window FROM r""")
            rows.append(r)
    import pandas as pd
    print(pd.concat(rows).to_string(index=False))
    print(q(cur, "HHI and direct share by year (COALESCE(tca,waa))", f"""WITH {D}, s AS (SELECT YEAR(DATE_CREATED) yr, sup, SUM(COALESCE(tca,waa)) amt, SUM(IFF(dir=1,COALESCE(tca,waa),0)) damt, COUNT(*) n
         FROM d GROUP BY 1,2)
      SELECT yr, SUM(n) n_awards, ROUND(SUM(amt)/1e6,2) total_m, ROUND(100*SUM(damt)/SUM(amt),1) direct_pct,
             ROUND(10000*SUM(POWER(amt/tot,2))) hhi, ROUND(100*MAX(amt/tot),1) top1_pct
      FROM (SELECT s.*, SUM(amt) OVER (PARTITION BY yr) tot FROM s) GROUP BY 1 ORDER BY 1""").to_string(index=False))
    print(q(cur, "amcu-ish tables in DEV", "SHOW TABLES LIKE '%AMCU%' IN SCHEMA PROZORRO.DEV")[["name","rows"]].to_string(index=False))
    print(q(cur, "Padashulia sister firms as GOLD winners", f"""WITH t AS (SELECT * FROM {G} WHERE WINNING_SUPPLIER_EDRPOU IN ('44040901','37143481')
          QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
      SELECT WINNING_SUPPLIER_EDRPOU sup, COUNT(*) n, COUNT(DISTINCT PROCURER_EDRPOU) nbuyers, ROUND(SUM(WINNING_AWARD_AMOUNT)/1e6,2) waa_m,
             COUNT_IF(PROCURER_NAME ILIKE '%Марганец%') n_marhanets, MIN(DATE_CREATED)::DATE mn, MAX(DATE_CREATED)::DATE mx FROM t GROUP BY 1""").to_string(index=False))
    print(q(cur, "42459279 total GOLD wins", f"""WITH t AS (SELECT * FROM {G} WHERE WINNING_SUPPLIER_EDRPOU='42459279'
          QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
      SELECT COUNT(*) n, COUNT(DISTINCT PROCURER_EDRPOU) nbuyers, ROUND(SUM(WINNING_AWARD_AMOUNT)/1e6,2) waa_m,
        ROUND(SUM(IFF(PROCURER_EDRPOU IN ('02142359','03340989'),WINNING_AWARD_AMOUNT,0))/1e6,2) marh_m,
        COUNT_IF(WINNING_AWARD_AMOUNT BETWEEN 190000 AND 200000) n_190_200k, MIN(DATE_CREATED)::DATE mn, MAX(DATE_CREATED)::DATE mx FROM t""").to_string(index=False))
finally:
    conn.close()
