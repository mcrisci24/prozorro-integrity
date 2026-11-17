"""Rest of the DASU auditFinding text for the two 42459279 monitorings."""
from k_common import connect, q, dump_log
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
conn, cur = connect()
try:
    rows = q(cur, "DASU finding text, chars 1400-5400", f"""SELECT t.TENDER_ID, LENGTH(m.RAW_DATA:conclusion:auditFinding::STRING) len,
   SUBSTR(m.RAW_DATA:conclusion:auditFinding::STRING, 1400, 4000) rest
FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS m
JOIN (SELECT DISTINCT TENDER_ID, TENDER_HASH_ID FROM {G} WHERE TENDER_ID IN ('UA-2023-12-14-022180-a','UA-2023-06-21-007092-a')) t
  ON t.TENDER_HASH_ID = m.RAW_DATA:tender_id::STRING""", show=0)
    for r in rows:
        print("\n=====", r["tender_id"], r["len"]); print(r["rest"])
finally:
    dump_log()
    conn.close()
