"""AMCU firm list and DASU monitorings for the four linked firms / Oliivka linked tenders."""
from s_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
F = "('36427918','13577250','42515118','41350320')"
conn, cur = connect()
try:
    a = q(cur, "AMCU firms", f"SELECT EDRPOU FROM PROZORRO.DEV.MC_V_AMCU_FIRMS WHERE EDRPOU IN {F}")
    print("AMCU rows:", a)
    d = q(cur, "DASU monitorings on Oliivka tenders where 2 of the 4 firms bid", f"""
      WITH t AS (SELECT TID FROM {B} WHERE BUYER_ID = '04348409' AND EDRPOU IN {F} GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) >= 2)
      SELECT (SELECT COUNT(*) FROM t) N_TIDS, COUNT(m.RAW_DATA) N_MON
      FROM t LEFT JOIN PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m ON m.RAW_DATA:tender_id::STRING = t.TID""")
    print("DASU:", d)
    o = q(cur, "DASU monitorings on any Oliivka tender", f"""
      SELECT COUNT(DISTINCT m.RAW_DATA:tender_id::STRING) N FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m
      WHERE m.RAW_DATA:tender_id::STRING IN (SELECT DISTINCT TID FROM {B} WHERE BUYER_ID = '04348409')""")
    print("DASU any Oliivka competitive tender:", o)
finally:
    print("QLOG", QLOG)
    conn.close()
