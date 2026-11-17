from caseB_common import connect, q
conn, cur = connect()
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
try:
    q(cur, "desc entities", "DESCRIBE TABLE PROZORRO.DEV.MC_EDR_ENTITIES_V20260929")
    q(cur, "desc owners", "DESCRIBE VIEW PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST")
    q(cur, "desc contacts", "DESCRIBE TABLE PROZORRO.DEV.MC_BID_CONTACTS_V20261106")
    q(cur, "desc lot bids", f"DESCRIBE VIEW {B}")
    q(cur, "entities sample", "SELECT * FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929 SAMPLE (5 ROWS)")
    q(cur, "entities count", "SELECT COUNT(*), COUNT(DISTINCT EDRPOU) FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929")
    q(cur, "owner roles", "SELECT ROLE, COUNT(*), COUNT(DISTINCT EDRPOU) FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST GROUP BY 1 ORDER BY 2 DESC")
    q(cur, "owners sample", "SELECT * FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST SAMPLE (8 ROWS)")
    q(cur, "oliivka in lot bids", f"""
      SELECT BUYER_ID, ANY_VALUE(BUYER_NAME), ANY_VALUE(BUYER_REGION), ANY_VALUE(BUYER_KIND), COUNT(*) n_rows,
       COUNT(DISTINCT TID) n_tid, COUNT(DISTINCT TID||'|'||COALESCE(LOT_ID,'')) n_lots,
       COUNT(DISTINCT IFF(N_BIDDERS=2, TID||'|'||COALESCE(LOT_ID,''), NULL)) n_lots_eq2,
       COUNT(DISTINCT IFF(N_BIDDERS>=2, TID||'|'||COALESCE(LOT_ID,''), NULL)) n_lots_ge2,
       COUNT(DISTINCT EDRPOU) n_bidders, MIN(EVENT_DATE), MAX(EVENT_DATE)
      FROM {B} WHERE BUYER_ID = '04348409' OR BUYER_NAME ILIKE '%ОЛІЇВСЬК%' GROUP BY 1""")
    q(cur, "oliivka methods / winners", f"""
      SELECT METHOD, N_BIDDERS, COUNT(DISTINCT TID||'|'||COALESCE(LOT_ID,'')) lots, COUNT(*) rows_,
        COUNT_IF(WINNER) winners_rows, COUNT(DISTINCT IFF(WINNER, TID||'|'||COALESCE(LOT_ID,''), NULL)) lots_with_winner
      FROM {B} WHERE BUYER_ID='04348409' GROUP BY 1,2 ORDER BY 1,2""")
    q(cur, "national winner structure", f"""
      WITH l AS (SELECT TID, LOT_ID, MAX(N_BIDDERS) nb, COUNT(*) nr, COUNT(DISTINCT EDRPOU) ne, COUNT_IF(WINNER) nw,
                 COUNT(DISTINCT IFF(WINNER, EDRPOU, NULL)) nwe FROM {B} GROUP BY 1,2)
      SELECT LEAST(nb,3) nb3, (nb=ne) nb_eq_ne, (nr=ne) no_dup, LEAST(nwe,2) nwinners, COUNT(*) lots FROM l GROUP BY 1,2,3,4 ORDER BY 5 DESC""")
finally:
    conn.close()
