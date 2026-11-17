from ca_common import connect, q
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
DM = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
conn, cur = connect()
try:
    print(q(cur, "id formats", f"""SELECT TENDER_ID, TENDER_HASH_ID FROM {G} WHERE TENDER_ID IN
      ('UA-2023-12-14-022180-a','UA-2023-06-21-007092-a','UA-2023-06-30-002966-a','UA-2023-07-10-009116-a')""").to_string())
    print(q(cur, "lotbids tid sample", "SELECT TID FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED WHERE BUYER_ID='02142359' LIMIT 2").to_string())
    print(q(cur, "dasu keys", f"SELECT OBJECT_KEYS(RAW_DATA) k, RAW_DATA:tender_id::STRING tid FROM {DM} LIMIT 1").to_string())
    print(q(cur, "amcu desc", "DESCRIBE TABLE PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029")[["name","type"]].to_string())
    print(q(cur, "amcu hits", """SELECT 'decisions' src, CODE, COUNT(*) n, MIN(DECISION_DATE) mn, MAX(DECISION_DATE) mx FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029
        WHERE LTRIM(CODE,'0') IN ('2142359','2145010','42459279','3340989','40371795','45147150') GROUP BY 1,2
      UNION ALL SELECT 'firms', EDRPOU, COUNT(*), NULL, NULL FROM PROZORRO.DEV.MC_V_AMCU_FIRMS
        WHERE LTRIM(EDRPOU,'0') IN ('2142359','2145010','42459279','3340989','40371795','45147150') GROUP BY 1,2""").to_string())
    print(q(cur, "strict pairs", """SELECT FIRM_A, FIRM_B FROM PROZORRO.DEV.MC_V_STRICT_PAIRS WHERE '42459279' IN (FIRM_A, FIRM_B)""").to_string())
    print(q(cur, "person key reach", """WITH k AS (SELECT EDRPOU, ROLE, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') pk
        FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST)
      SELECT pk, LENGTH(pk) len, COUNT(DISTINCT EDRPOU) n_firms, LISTAGG(DISTINCT EDRPOU, ',') WITHIN GROUP (ORDER BY EDRPOU) firms
      FROM k WHERE pk IN (SELECT pk FROM k WHERE EDRPOU='42459279') GROUP BY 1,2""").to_string())
    # DASU monitorings: match on GOLD hash id and on UA code, for buyer 02142359 tenders and all 42459279 tenders
    print(q(cur, "dasu matches", f"""WITH t AS (SELECT DISTINCT TENDER_ID, TENDER_HASH_ID, PROCURER_EDRPOU, WINNING_SUPPLIER_EDRPOU FROM {G}
          WHERE PROCURER_EDRPOU IN ('02142359','02145010') OR WINNING_SUPPLIER_EDRPOU='42459279'),
        m AS (SELECT RAW_DATA:tender_id::STRING tid, RAW_DATA:id::STRING mid, RAW_DATA:status::STRING st, RAW_DATA:dateCreated::STRING dc,
                     RAW_DATA:conclusion:violationOccurred::STRING vio, ARRAY_TO_STRING(RAW_DATA:conclusion:violationType,',') vt
              FROM {DM})
      SELECT t.PROCURER_EDRPOU, t.WINNING_SUPPLIER_EDRPOU sup, t.TENDER_ID, m.st, LEFT(m.dc,10) dc, m.vio, m.vt
      FROM t JOIN m ON m.tid IN (t.TENDER_HASH_ID, t.TENDER_ID) ORDER BY 1, dc""").to_string())
    print(q(cur, "dasu buyer-level (any key mentioning edrpou)", f"""SELECT COUNT(*) n FROM {DM}
      WHERE RAW_DATA:procuringEntity:identifier:id::STRING IN ('02142359','02145010')""").to_string())
finally:
    conn.close()
