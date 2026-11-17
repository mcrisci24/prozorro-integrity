from chc import connect, q, dump_log
conn, cur = connect()
try:
    q(cur, "silver/dev tables", """SELECT TABLE_SCHEMA, TABLE_NAME, ROW_COUNT FROM PROZORRO.INFORMATION_SCHEMA.TABLES
      WHERE TABLE_SCHEMA IN ('SILVER','DEV','GOLD','PLATINUM') AND (TABLE_NAME ILIKE '%AWARD%' OR TABLE_NAME ILIKE '%BID%' OR TABLE_NAME ILIKE '%QUALIF%'
        OR TABLE_NAME ILIKE '%EDR%' OR TABLE_NAME ILIKE '%LOT%' OR TABLE_SCHEMA='SILVER') ORDER BY 1,2""")
    q(cur, "gold cols", """SELECT COLUMN_NAME, DATA_TYPE FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
      WHERE TABLE_SCHEMA='GOLD' AND TABLE_NAME='GOLD_FEATURE_ENRICHED_TENDERS' ORDER BY ORDINAL_POSITION""")
    q(cur, "desc edr entities", "DESCRIBE TABLE PROZORRO.DEV.MC_EDR_ENTITIES_V20260929", show=False).pipe(lambda d: print(d[["name","type"]].to_string(index=False)))
    q(cur, "desc lot bids", "DESCRIBE VIEW PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED", show=False).pipe(lambda d: print(d[["name","type"]].to_string(index=False)))
    q(cur, "owner roles", "SELECT ROLE, COUNT(*) n, COUNT(DISTINCT EDRPOU) firms FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST GROUP BY 1 ORDER BY 2 DESC")
    q(cur, "dasu codes", """SELECT f.value::STRING code, COUNT(*) n, COUNT(DISTINCT m.RAW_DATA:tender_id::STRING) tids
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m, LATERAL FLATTEN(input => m.RAW_DATA:conclusion:violationType) f
      GROUP BY 1 ORDER BY 2 DESC""")
finally:
    dump_log(); conn.close()
