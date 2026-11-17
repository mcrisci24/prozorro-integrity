from ca_common import connect, q
conn, cur = connect()
try:
    d = q(cur, "gold cols", """SELECT COLUMN_NAME, DATA_TYPE FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
      WHERE TABLE_SCHEMA='GOLD' AND TABLE_NAME='GOLD_FEATURE_ENRICHED_TENDERS' ORDER BY ORDINAL_POSITION""")
    print(", ".join(d.column_name.tolist()))
    d = q(cur, "edr ent cols", "DESCRIBE TABLE PROZORRO.DEV.MC_EDR_ENTITIES_V20260929")
    print(d[["name","type"]].to_string(index=False))
    d = q(cur, "owners cols", "DESCRIBE VIEW PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST")
    print(d[["name","type"]].to_string(index=False))
finally:
    conn.close()
