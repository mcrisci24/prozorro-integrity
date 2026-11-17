from caseB_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
conn, cur = connect()
try:
    q(cur, "Oliivka officers (first last) matching surname+first name of an owner/signer of any Oliivka bidder", f"""
      WITH off AS (SELECT DISTINCT OFFICER_NAME NM, SPLIT_PART(UPPER(OFFICER_NAME),' ',2) || ' ' || SPLIT_PART(UPPER(OFFICER_NAME),' ',1) || ' ' LF
                   FROM {OFF} WHERE BUYER_ID = '04348409' AND IS_PERSON),
      bidders AS (SELECT DISTINCT EDRPOU FROM {B} WHERE BUYER_ID='04348409'),
      own AS (SELECT DISTINCT EDRPOU, ROLE, PARTY_NORM FROM {OWN} WHERE EDRPOU IN (SELECT EDRPOU FROM bidders))
      SELECT off.NM, own.EDRPOU, own.ROLE, own.PARTY_NORM FROM off JOIN own ON STARTSWITH(own.PARTY_NORM || ' ', off.LF)""")
finally:
    print("QLOG", QLOG)
    conn.close()
