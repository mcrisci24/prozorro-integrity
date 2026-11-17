from caseB_common import connect, q
conn, cur = connect()
try:
    q(cur, "desc amcu decisions", "DESCRIBE TABLE PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029")
    q(cur, "desc amcu firms", "DESCRIBE VIEW PROZORRO.DEV.MC_V_AMCU_FIRMS")
    q(cur, "desc strict pairs", "DESCRIBE VIEW PROZORRO.DEV.MC_V_STRICT_PAIRS")
    q(cur, "amcu sample", "SELECT * FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 SAMPLE (3 ROWS)")
finally:
    conn.close()
