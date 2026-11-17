from ca_common import connect, q
DM = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
conn, cur = connect()
try:
    d = q(cur, "dasu text", f"""SELECT RAW_DATA:tender_id::STRING tid, RAW_DATA:status::STRING st, ARRAY_TO_STRING(RAW_DATA:reasons,',') reasons,
          ARRAY_TO_STRING(RAW_DATA:procuringStages,',') stages, LEFT(RAW_DATA:dateCreated::STRING,10) dc,
          LEFT(RAW_DATA:conclusion:date::STRING,10) cdate,
          LEFT(RAW_DATA:conclusion:description::STRING, 1800) descr,
          LEFT(RAW_DATA:conclusion:stringsAttached::STRING, 1200) attached,
          LEFT(RAW_DATA:eliminationReport:description::STRING, 800) elim,
          RAW_DATA:eliminationResolution:result::STRING elim_res, LEFT(RAW_DATA:eliminationResolution:description::STRING,600) elim_descr
        FROM {DM} WHERE RAW_DATA:tender_id::STRING IN ('c9f13e95c37742479dee362c504bb42f','9648869ec4764970bd13512e28a237c1')""")
    for _, r in d.iterrows():
        print("-----"); [print(f"{k}: {v}") for k, v in r.items()]
    print(q(cur, "amcu rows", """SELECT DECISION_NUMBER, DECISION_DATE, AMCU_BODY, FIRM_NAME, CODE, COURT_CASE, COURT_OUTCOME, COURT_STATUS, SRC
      FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE IN ('42459279','40371795')""").to_string())
    print(q(cur, "padashulia firms", """SELECT e.EDRPOU, e.NAME, e.REG_DATE, e.STAN, o.ROLE FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 e
      JOIN PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST o ON o.EDRPOU=e.EDRPOU
      WHERE e.EDRPOU IN ('37143481','44040901') AND o.PARTY_NORM LIKE 'ПАДАШУЛЯ%'""").to_string())
finally:
    conn.close()
