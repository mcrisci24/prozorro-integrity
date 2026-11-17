from k_common import connect, q, dump_log
conn, cur = connect()
try:
    for t in ["PROZORRO.DEV.MC_EDR_ENTITIES_V20260929", "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029", "PROZORRO.DEV.MC_V_AMCU_FIRMS", "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"]:
        r = q(cur, "describe " + t, f"DESCRIBE TABLE {t}" if "_V_" not in t else f"DESCRIBE VIEW {t}", show=0)
        print([x["name"] + ":" + x["type"][:12] for x in r])
    q(cur, "cpi-like tables", "SHOW TABLES LIKE '%CPI%' IN DATABASE PROZORRO")
    q(cur, "deflator-like tables", "SHOW TABLES LIKE '%DEFL%' IN DATABASE PROZORRO")
    q(cur, "inflation-like tables", "SHOW TABLES LIKE '%INFL%' IN DATABASE PROZORRO")
finally:
    dump_log(); conn.close()
