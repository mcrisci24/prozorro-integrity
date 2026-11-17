from caseB_common import connect, q, QLOG
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
conn, cur = connect()
try:
    q(cur, "tables with BID/TENDERER in name", """SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE, ROW_COUNT FROM PROZORRO.INFORMATION_SCHEMA.TABLES
       WHERE (TABLE_NAME ILIKE '%BID%' OR TABLE_NAME ILIKE '%TENDERER%' OR TABLE_NAME ILIKE '%OFFICER%') ORDER BY 1,2""")
    q(cur, "GOLD Oliivka method mix by count and value (latest version, UAH)", f"""
      WITH g AS (SELECT TENDER_ID, PROCUREMENT_METHOD_TYPE M, VALUE_AMOUNT V, VALUE_CURRENCY C, DATE_CREATED
                 FROM {G} WHERE PROCURER_EDRPOU = '04348409'
                 QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1)
      SELECT IFF(M IN ('reporting','negotiation','negotiation.quick'), 'non-competitive', 'competitive') CLS,
             COUNT(*) N, ROUND(SUM(IFF(C='UAH', V, 0))) V_UAH, COUNT_IF(C IS DISTINCT FROM 'UAH') NON_UAH,
             RATIO_TO_REPORT(COUNT(*)) OVER () SHARE_N, RATIO_TO_REPORT(SUM(IFF(C='UAH', V, 0))) OVER () SHARE_V
      FROM g WHERE YEAR(TRY_TO_TIMESTAMP(DATE_CREATED::STRING)) BETWEEN 2018 AND 2025 GROUP BY 1""")
finally:
    print("QLOG", QLOG)
    conn.close()
