import time, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor(); cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
t=time.time(); cur.execute("SELECT EDRPOU, NAME, STAN FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 WHERE EDRPOU IN ('40371795','45147150','42459279','02142359')")
print("qid", cur.sfqid, f"{time.time()-t:.1f}s")
for r in cur.fetchmany(10): print(r)
conn.close()
