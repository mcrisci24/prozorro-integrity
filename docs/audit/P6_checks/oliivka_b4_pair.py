"""Case B check: pair Urartu (13577250) / Yevrobud-9 (36427918): owners, national footprint, AMCU, DASU, prices."""
import time, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
def q(label, sql, params=None, maxrows=200):
    t = time.time(); cur.execute(sql, params or {}); rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s"); print(" | ".join(cols))
    for r in rows: print(" | ".join(str(x) for x in r))
    return rows
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
SP = "PROZORRO.DEV.MC_V_STRICT_PAIRS"; G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
DZ = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
A, B = '13577250', '36427918'
FIRMS = "('13577250','36427918','41198416','31481658','39974495','03449947','41350320','42515118')"
T7 = "('5f0fb48560c2498c83ceae4717c86b3f','6a3f319bccd74a6c855ffa99157d2700','84a3f2cc933d42cf877ad86b6aedd581','2b23e95a42c84f9e855003fe599f7972','972943ee35404d3c846fd93d85a8d77e','b4c9ed4556d349729c5b4417dd19bfbe','60a2889768d0445bb718b3492593c2cc')"
q("owners of the firms on the linked lots (+ key frequency)", f"""
WITH own AS (SELECT DISTINCT EDRPOU, ROLE, PARTY_NORM, IS_CORPORATE, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN}),
kc AS (SELECT K, COUNT(DISTINCT EDRPOU) NF FROM own GROUP BY 1)
SELECT o.EDRPOU, o.ROLE, o.PARTY_NORM, o.IS_CORPORATE, kc.NF FROM own o JOIN kc USING (K) WHERE o.EDRPOU IN {FIRMS} ORDER BY 1,2""")
q("all companies of the shared person key", f"""
WITH own AS (SELECT DISTINCT EDRPOU, ROLE, PARTY_NORM, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN})
SELECT o.EDRPOU, o.ROLE, o.PARTY_NORM, (SELECT ANY_VALUE(BIDDER_NAME) FROM {LB} b WHERE b.EDRPOU=o.EDRPOU) bidder_name,
  (SELECT COUNT(*) FROM {LB} b WHERE b.EDRPOU=o.EDRPOU) n_bids
FROM own o WHERE K='КОВАЛЬЧУКРУСЛАНАМИКОЛАЇВНА' ORDER BY 1""")
q("strict-pairs register row", f"SELECT * FROM {SP} WHERE (FIRM_A='{A}' AND FIRM_B='{B}') OR (FIRM_A='{B}' AND FIRM_B='{A}')")
q("pair national co-bidding by buyer", f"""
WITH a AS (SELECT TID, LOT_ID, BUYER_ID, BUYER_NAME, BUYER_REGION, EVENT_DATE, WINNER, AWARD_AMOUNT, N_BIDDERS FROM {LB} WHERE EDRPOU='{A}'),
     b AS (SELECT TID, LOT_ID FROM {LB} WHERE EDRPOU='{B}')
SELECT a.BUYER_ID, ANY_VALUE(a.BUYER_NAME) bn, ANY_VALUE(a.BUYER_REGION) br, COUNT(*) lots, MIN(a.EVENT_DATE)::DATE first_d, MAX(a.EVENT_DATE)::DATE last_d,
  COUNT_IF(WINNER='{A}') win_urartu, COUNT_IF(WINNER='{B}') win_yevrobud, COUNT_IF(WINNER NOT IN ('{A}','{B}')) win_other, ROUND(AVG(N_BIDDERS),1) mean_nb,
  ROUND(SUM(IFF(WINNER IN ('{A}','{B}'),AWARD_AMOUNT,0))) pair_award_sum
FROM a JOIN b USING (TID, LOT_ID) GROUP BY 1 ORDER BY lots DESC""")
q("each firm's overall bidding (all lots in view)", f"""
SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) nm, COUNT(*) bids, COUNT(DISTINCT BUYER_ID) buyers, COUNT_IF(WINNER=EDRPOU) wins,
  COUNT(DISTINCT IFF(BUYER_ID='04348409', TID||LOT_ID, NULL)) oliivka_bids, COUNT_IF(BUYER_ID='04348409' AND WINNER=EDRPOU) oliivka_wins,
  MIN(EVENT_DATE)::DATE, MAX(EVENT_DATE)::DATE, COUNT_IF(AMOUNT IS NULL) null_amt
FROM {LB} WHERE EDRPOU IN {FIRMS} GROUP BY 1 ORDER BY bids DESC""")
q("AMCU decisions for firms", f"SELECT CODE, FIRM_NAME, DECISION_NUMBER, DECISION_DATE, AMCU_BODY, COURT_STATUS FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE IN {FIRMS}")
q("AMCU firm register", f"SELECT * FROM PROZORRO.DEV.MC_V_AMCU_FIRMS WHERE EDRPOU IN {FIRMS}")
q("GOLD rows for the 7 linked tenders (id format probe)", f"""
SELECT TENDER_ID, TENDER_HASH_ID, DATE_MODIFIED, PROCUREMENT_METHOD_TYPE, STATUS, VALUE_AMOUNT, WINNING_SUPPLIER_EDRPOU, WINNING_AWARD_AMOUNT, TOTAL_CONTRACT_AMOUNT, SIGNAL_UNIQUE_BIDDER_COUNT
FROM {G} WHERE PROCURER_EDRPOU='04348409' AND (TENDER_ID IN {T7} OR TENDER_HASH_ID IN {T7})
QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1""")
q("DASU probe: keys of one row", f"SELECT OBJECT_KEYS(RAW_DATA) FROM {DZ} LIMIT 1")
q("DASU monitorings on the 7 linked tenders", f"""
SELECT RAW_DATA:tender_id::STRING tid, RAW_DATA:status::STRING st, RAW_DATA:dateCreated::STRING dc,
  RAW_DATA:conclusion:violationOccurred::STRING vo, ARRAY_TO_STRING(RAW_DATA:conclusion:violationType::ARRAY, ',') vt, RAW_DATA:reasons::STRING reasons
FROM {DZ} WHERE RAW_DATA:tender_id::STRING IN {T7}""")
q("DASU monitorings on any Oliivka-entity tender (competitive view TIDs + GOLD ids)", f"""
WITH t AS (SELECT DISTINCT TID FROM {LB} WHERE BUYER_NAME ILIKE '%ОЛІЇВСЬК%'
           UNION SELECT DISTINCT TENDER_ID FROM {G} WHERE PROCURER_NAME ILIKE '%ОЛІЇВСЬК%')
SELECT RAW_DATA:tender_id::STRING tid, RAW_DATA:status::STRING st, RAW_DATA:dateCreated::STRING::DATE dc,
  RAW_DATA:conclusion:violationOccurred::STRING vo, ARRAY_TO_STRING(RAW_DATA:conclusion:violationType::ARRAY, ',') vt,
  ARRAY_TO_STRING(RAW_DATA:reasons::ARRAY, ',') reasons, (SELECT COUNT(*) FROM t) n_oliivka_tids
FROM {DZ} WHERE RAW_DATA:tender_id::STRING IN (SELECT TID FROM t) ORDER BY dc""")
conn.close()
