"""Case B: the two linked firm pairs at Oliivka - bids, names, other buyers, AMCU, EDR, shared person's other firms."""
from caseB_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
ENT = "PROZORRO.DEV.MC_EDR_ENTITIES_V20260929"
KEY = "REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','')"
FIRMS = "('36427918','13577250','42515118','41350320')"
TIDS = "('6a3f319bccd74a6c855ffa99157d2700','b4c9ed4556d349729c5b4417dd19bfbe','84a3f2cc933d42cf877ad86b6aedd581','5ec057998b8747a5929be6702015774c','5b56368f351c4d00afed1f8da12e8487')"
conn, cur = connect()
try:
    q(cur, "all bids on the 5 linked Oliivka lots", f"""
      SELECT TID, LOT_ID, EVENT_DATE::DATE D, METHOD, CPV, EDRPOU, BIDDER_NAME, AMOUNT, IFF(EDRPOU = WINNER, 'WIN', '') W, AWARD_AMOUNT, N_BIDDERS
      FROM {B} WHERE BUYER_ID = '04348409' AND TID IN {TIDS} ORDER BY D, TID, AMOUNT""")
    q(cur, "EDR entity + AMCU for the 4 firms", f"""
      SELECT e.EDRPOU, e.NAME, e.REG_DATE, e.STAN, a.N_DECISIONS, a.FIRST_DECISION, a.LAST_DECISION
      FROM {ENT} e LEFT JOIN PROZORRO.DEV.MC_V_AMCU_FIRMS a ON a.EDRPOU = e.EDRPOU WHERE e.EDRPOU IN {FIRMS}""")
    q(cur, "AMCU decisions naming the 4 firms", f"""
      SELECT CODE, DECISION_DATE, DECISION_NUMBER, AMCU_BODY, FIRM_NAME FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE IN {FIRMS} ORDER BY 1,2""")
    q(cur, "EDR owners of the 4 firms", f"""
      SELECT EDRPOU, ROLE, PARTY_NORM, IS_CORPORATE FROM {OWN} WHERE EDRPOU IN {FIRMS} ORDER BY 1,2,3""")
    q(cur, "every company with the shared person key (Kovalchuk)", f"""
      SELECT o.EDRPOU, o.ROLE, o.PARTY_NORM, e.NAME, e.REG_DATE, e.STAN
      FROM {OWN} o LEFT JOIN {ENT} e ON e.EDRPOU = o.EDRPOU
      WHERE {KEY} = 'КОВАЛЬЧУКРУСЛАНАМИКОЛАЇВНА' ORDER BY 1,2""")
    q(cur, "how common is the surname КОВАЛЬЧУК in EDR owners", f"""
      SELECT COUNT(DISTINCT {KEY}) persons_keys, COUNT(DISTINCT EDRPOU) companies FROM {OWN} WHERE PARTY_NORM LIKE 'КОВАЛЬЧУК %'""")
    q(cur, "strict pairs table", f"""
      SELECT * FROM PROZORRO.DEV.MC_V_STRICT_PAIRS WHERE FIRM_A IN {FIRMS} OR FIRM_B IN {FIRMS}""")
    q(cur, "lots nationally where both firms of a pair bid", f"""
      WITH b AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, BUYER_ID, BUYER_NAME, EDRPOU, WINNER, EVENT_DATE, N_BIDDERS FROM {B} WHERE EDRPOU IN {FIRMS}),
      pr AS (SELECT * FROM VALUES ('36427918','13577250'), ('42515118','41350320') v(A, Bb))
      SELECT pr.A, pr.Bb, x.BUYER_ID, ANY_VALUE(x.BUYER_NAME) BUYER, COUNT(DISTINCT x.TID||x.LOT) LOTS, COUNT(DISTINCT x.TID) TIDS,
             COUNT_IF(x.WINNER = pr.A) A_WINS, COUNT_IF(x.WINNER = pr.Bb) B_WINS, COUNT_IF(x.WINNER IS NOT NULL AND x.WINNER NOT IN (pr.A, pr.Bb)) OTHER_WINS,
             MIN(x.EVENT_DATE)::DATE FIRST, MAX(x.EVENT_DATE)::DATE LAST, MIN(x.N_BIDDERS) MIN_NB, MAX(x.N_BIDDERS) MAX_NB
      FROM pr JOIN b x ON x.EDRPOU = pr.A JOIN b y ON y.TID = x.TID AND y.LOT = x.LOT AND y.EDRPOU = pr.Bb
      GROUP BY 1,2,3 ORDER BY 1,5 DESC""")
    q(cur, "each firm's activity: lots bid, lots won, distinct buyers, Oliivka share", f"""
      SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) NAME, COUNT(DISTINCT TID||COALESCE(LOT_ID,'~')) LOTS_BID,
             COUNT(DISTINCT IFF(WINNER = EDRPOU, TID||COALESCE(LOT_ID,'~'), NULL)) LOTS_WON,
             COUNT(DISTINCT BUYER_ID) BUYERS, COUNT(DISTINCT IFF(BUYER_ID='04348409', TID||COALESCE(LOT_ID,'~'), NULL)) OLIIVKA_LOTS,
             MIN(EVENT_DATE)::DATE FIRST, MAX(EVENT_DATE)::DATE LAST
      FROM {B} WHERE EDRPOU IN {FIRMS} GROUP BY 1""")
    q(cur, "buyers of the Kovalchuk firms (top)", f"""
      SELECT EDRPOU, BUYER_ID, ANY_VALUE(BUYER_NAME) B, ANY_VALUE(BUYER_REGION) R, COUNT(DISTINCT TID||COALESCE(LOT_ID,'~')) LOTS,
             COUNT(DISTINCT IFF(WINNER = EDRPOU, TID||COALESCE(LOT_ID,'~'), NULL)) WON
      FROM {B} WHERE EDRPOU IN ('36427918','13577250') GROUP BY 1,2 ORDER BY LOTS DESC LIMIT 30""")
    q(cur, "bid addresses of the 4 firms (distinct)", f"""
      SELECT EDRPOU, STREET, LOCALITY, COUNT(DISTINCT TID) N_TIDS FROM PROZORRO.DEV.MC_BID_CONTACTS_V20261106
      WHERE EDRPOU IN {FIRMS} GROUP BY 1,2,3 ORDER BY 1, 4 DESC LIMIT 40""")
    q(cur, "DASU monitorings on the 5 linked lots' tenders", f"""
      SELECT RAW_DATA:tender_id::STRING TID, RAW_DATA:status::STRING ST, RAW_DATA:conclusion:violationOccurred::STRING VIOL,
             RAW_DATA:conclusion:violationType::STRING VT
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS WHERE RAW_DATA:tender_id::STRING IN {TIDS}""")
finally:
    print("QLOG", QLOG)
    conn.close()
