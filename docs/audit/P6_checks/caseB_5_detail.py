"""Case B detail: every linked winner-loser pair at Oliivka (04348409); denominators variants;
the same pairs at other buyers; council as founder. Read-only."""
from caseB_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
KEY = "REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','')"
BASE = f"""
WITH bids AS (
  SELECT TID, COALESCE(LOT_ID,'~') LOT, BUYER_ID, EDRPOU, BIDDER_NAME, WINNER, EVENT_DATE, METHOD, AMOUNT, AWARD_AMOUNT
  FROM {B} WHERE BUYER_ID = '04348409' AND EDRPOU IS NOT NULL),
lots AS (
  SELECT TID, LOT, MIN(EVENT_DATE) D, ANY_VALUE(METHOD) METHOD, COUNT(DISTINCT EDRPOU) NB, COUNT(DISTINCT WINNER) NW,
         MAX(WINNER) W, COUNT_IF(EDRPOU = WINNER) W_ROWS, MAX(AWARD_AMOUNT) AWARD
  FROM bids GROUP BY 1,2),
pairs AS (
  SELECT DISTINCT l.TID, l.LOT, l.D, l.METHOD, l.NB, l.AWARD, l.W, b.EDRPOU L
  FROM lots l JOIN bids b ON b.TID = l.TID AND b.LOT = l.LOT AND b.EDRPOU <> l.W
  WHERE l.NW = 1 AND l.W_ROWS >= 1 AND l.NB >= 2),
firms AS (SELECT W E FROM pairs UNION SELECT L FROM pairs),
pkey AS (SELECT DISTINCT EDRPOU, ROLE, IS_CORPORATE, PARTY_NORM, {KEY} K FROM {OWN} WHERE PARTY_NORM IS NOT NULL),
kn AS (SELECT K, COUNT(DISTINCT EDRPOU) NCO FROM pkey WHERE K <> '' AND K IN (SELECT K FROM pkey WHERE EDRPOU IN (SELECT E FROM firms)) GROUP BY K),
inedr AS (SELECT DISTINCT EDRPOU FROM pkey WHERE EDRPOU IN (SELECT E FROM firms))
"""
conn, cur = connect()
try:
    # 1. shared person keys, every Oliivka winner-loser pair
    q(cur, "linked pairs at Oliivka: shared person keys", BASE + f"""
      SELECT p.D::DATE D, p.TID, p.LOT, p.METHOD, p.NB, p.AWARD, p.W, p.L,
             a.ROLE W_ROLE, b.ROLE L_ROLE, a.PARTY_NORM W_PARTY, b.PARTY_NORM L_PARTY, a.IS_CORPORATE CORP,
             kn.NCO, LENGTH(a.K) KLEN, IFF(kn.NCO <= 10 AND LENGTH(a.K) >= 12, 'pass', 'fail') CAP
      FROM pairs p JOIN pkey a ON a.EDRPOU = p.W JOIN pkey b ON b.EDRPOU = p.L AND b.K = a.K JOIN kn ON kn.K = a.K
      WHERE a.K <> '' ORDER BY D, TID""")
    # 2. shared bid address (same tender and ever), every Oliivka pair
    q(cur, "Oliivka pairs sharing a bid address (any tender, uncapped)", BASE + f""",
      ca AS (SELECT DISTINCT TID, EDRPOU, STREET, LOCALITY,
             REGEXP_REPLACE(UPPER(COALESCE(LOCALITY,'') || '|' || STREET), '[^А-ЯІЇЄҐA-Z0-9|]', '') AK
             FROM {CON} WHERE STREET IS NOT NULL AND TRIM(STREET) <> '')
      SELECT p.TID, p.W, p.L, x.STREET, x.LOCALITY, (x.TID = p.TID AND y.TID = p.TID) SAME_TENDER
      FROM pairs p JOIN ca x ON x.EDRPOU = p.W JOIN ca y ON y.EDRPOU = p.L AND y.AK = x.AK
      LIMIT 200""")
    q(cur, "Oliivka pairs sharing phone or email (same tender) - context only", BASE + f""",
      cc AS (SELECT DISTINCT TID, EDRPOU, PHONE9, LOWER(EMAIL) EM FROM {CON} WHERE TID IN (SELECT TID FROM pairs))
      SELECT p.TID, p.W, p.L, IFF(x.PHONE9 = y.PHONE9, x.PHONE9, NULL) SAME_PHONE, IFF(x.EM = y.EM, x.EM, NULL) SAME_EMAIL
      FROM pairs p JOIN cc x ON x.TID = p.TID AND x.EDRPOU = p.W JOIN cc y ON y.TID = p.TID AND y.EDRPOU = p.L
      WHERE x.PHONE9 = y.PHONE9 OR x.EM = y.EM""")
    q(cur, "contact coverage of Oliivka bids", BASE + f"""
      SELECT COUNT(*) bid_rows, COUNT(DISTINCT b.TID||b.EDRPOU) bids,
             COUNT(DISTINCT IFF(c.STREET IS NOT NULL AND TRIM(c.STREET)<>'', b.TID||b.EDRPOU, NULL)) bids_with_street
      FROM bids b LEFT JOIN {CON} c ON c.TID = b.TID AND c.EDRPOU = b.EDRPOU""")
    # 3. alternative denominators
    q(cur, "Oliivka denominators by method / EDR coverage", BASE + f"""
      SELECT p.METHOD, YEAR(p.D) YR, COUNT(DISTINCT p.TID||p.LOT) LOTS, COUNT(*) PAIRS,
        COUNT(DISTINCT IFF(w.EDRPOU IS NOT NULL AND l.EDRPOU IS NOT NULL, p.TID||p.LOT, NULL)) LOTS_BOTH_EDR,
        COUNT_IF(w.EDRPOU IS NOT NULL AND l.EDRPOU IS NOT NULL) PAIRS_BOTH_EDR,
        COUNT_IF(p.NB = 2) PAIRS_NB2, COUNT_IF(p.NB = 2 AND w.EDRPOU IS NOT NULL AND l.EDRPOU IS NOT NULL) DUELS_BOTH_EDR
      FROM pairs p LEFT JOIN inedr w ON w.EDRPOU = p.W LEFT JOIN inedr l ON l.EDRPOU = p.L
      GROUP BY ROLLUP(1,2) ORDER BY 1,2""")
    q(cur, "Oliivka lot counts incl. lots without a winner, by method", f"""
      WITH l AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, ANY_VALUE(METHOD) M, COUNT(DISTINCT EDRPOU) NB, MAX(WINNER) W, MIN(EVENT_DATE) D
                 FROM {B} WHERE BUYER_ID='04348409' GROUP BY 1,2)
      SELECT M, COUNT(*) LOTS, COUNT_IF(NB>=2) GE2, COUNT_IF(NB>=2 AND W IS NOT NULL) GE2_W, COUNT_IF(NB=2) EQ2, COUNT_IF(NB=2 AND W IS NOT NULL) EQ2_W,
             COUNT(DISTINCT TID) TIDS, MIN(D)::DATE, MAX(D)::DATE
      FROM l GROUP BY ROLLUP(1) ORDER BY 1""")
    # 4. council as founder: any company whose founder/beneficiary name mentions Oliivka
    q(cur, "EDR companies whose owner text mentions ОЛІЇВСЬК", f"""
      SELECT o.EDRPOU, o.ROLE, o.PARTY_NORM, e.NAME
      FROM {OWN} o LEFT JOIN PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 e ON e.EDRPOU = o.EDRPOU
      WHERE o.PARTY_NORM ILIKE '%ОЛІЇВСЬК%' ORDER BY 1 LIMIT 100""")
    q(cur, "Oliivka bidders that are council-founded or council bodies", BASE + f"""
      SELECT f.E, o.ROLE, o.PARTY_NORM FROM firms f JOIN {OWN} o ON o.EDRPOU = f.E
      WHERE o.PARTY_NORM ILIKE '%ОЛІЇВСЬК%' OR o.PARTY_NORM ILIKE '%СІЛЬСЬКА РАДА%' OR o.PARTY_NORM ILIKE '%СЕЛИЩНА РАДА%'
         OR o.PARTY_NORM ILIKE '%МІСЬКА РАДА%' OR o.PARTY_NORM ILIKE '%РАЙОННА РАДА%' OR o.PARTY_NORM ILIKE '%ОБЛАСНА РАДА%'""")
    q(cur, "Oliivka bidder universe", BASE + """
      SELECT COUNT(*) N_FIRMS, COUNT_IF(LENGTH(E)=8) LEGAL_8DIGIT, COUNT_IF(LENGTH(E)=10) FOP_10DIGIT,
             COUNT_IF(E IN (SELECT EDRPOU FROM inedr)) IN_EDR_OWNERS FROM firms""")
finally:
    print("QLOG", QLOG)
    conn.close()
