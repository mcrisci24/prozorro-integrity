from s_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
F = "('36427918','13577250','42515118','41350320')"
conn, cur = connect()
try:
    r = q(cur, "DASU monitoring detail on Oliivka tenders with 2+ of the 4 firms", f"""
      WITH t AS (SELECT TID, ARRAY_AGG(DISTINCT EDRPOU) FIRMS, MAX(WINNER) W, MIN(EVENT_DATE) D FROM {B}
                 WHERE BUYER_ID = '04348409' AND EDRPOU IN {F} GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) >= 2)
      SELECT LEFT(t.TID, 8) TID8, t.FIRMS, t.W, t.D, m.RAW_DATA:status::STRING ST, m.RAW_DATA:conclusion:violationOccurred::STRING VO,
             m.RAW_DATA:conclusion:violationType::STRING VT, m.RAW_DATA:reasons::STRING RS
      FROM t JOIN PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m ON m.RAW_DATA:tender_id::STRING = t.TID""")
    for x in r: print(x)
finally:
    print("QLOG", QLOG); conn.close()
