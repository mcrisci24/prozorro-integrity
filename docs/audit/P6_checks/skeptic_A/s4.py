import time, json, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor(); cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
QIDS = []
def q(label, sql, params=None, maxrows=30):
    t = time.time(); cur.execute(sql, params or {}); rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]; QIDS.append(cur.sfqid)
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s"); print(" | ".join(cols))
    for r in rows: print(" | ".join(str(x)[:300] for x in r))
    return rows
q("DASU on Marhanets tenders", """
WITH t AS (SELECT DISTINCT TENDER_HASH_ID h, TENDER_ID tid, WINNING_SUPPLIER_EDRPOU sup FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS WHERE PROCURER_EDRPOU='02142359')
SELECT t.tid, t.sup, m.RAW_DATA:status::STRING st, m.RAW_DATA:conclusion:violationOccurred::STRING vo,
  m.RAW_DATA:conclusion:violationType vt, m.RAW_DATA:reasons rs, m.RAW_DATA:monitoringPeriod:startDate::STRING sd
FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m JOIN t ON m.RAW_DATA:tender_id::STRING = t.h""")
q("AMCU decision for 42459279", "SELECT * FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE='42459279'", maxrows=5)
q("EDR entity cols", "SELECT COLUMN_NAME FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='DEV' AND TABLE_NAME='MC_EDR_ENTITIES_V20260929' ORDER BY ORDINAL_POSITION", maxrows=40)
print("\nQIDS", json.dumps(QIDS)); conn.close()
