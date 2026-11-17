from caseB_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
KEY = "REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','')"
conn, cur = connect()
try:
    cols, _ = q(cur, "desc officers", f"DESCRIBE TABLE {OFF}")
    _, rows = q(cur, "officer cols", f"SELECT COLUMN_NAME FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='DEV' AND TABLE_NAME='MC_TENDER_OFFICERS_V20261107'", show=False)
    oc = [r[0] for r in rows]; print(oc)
    namecol = next(c for c in oc if 'NAME' in c)
    tidcol = next(c for c in oc if c in ('TID','TENDER_ID'))
    q(cur, "Oliivka contact officers (distinct names)", f"""
      SELECT {namecol}, COUNT(DISTINCT o.{tidcol}) TIDS FROM {OFF} o
      WHERE o.{tidcol} IN (SELECT DISTINCT TID FROM {B} WHERE BUYER_ID='04348409') GROUP BY 1 ORDER BY 2 DESC LIMIT 30""")
    q(cur, "Oliivka officers who are EDR owners/signers of any Oliivka bidder", f"""
      WITH off AS (SELECT DISTINCT REGEXP_REPLACE(UPPER({namecol}),'[^А-ЯІЇЄҐA-Z]','') K, {namecol} NM FROM {OFF}
                   WHERE {tidcol} IN (SELECT DISTINCT TID FROM {B} WHERE BUYER_ID='04348409')),
      bidders AS (SELECT DISTINCT EDRPOU FROM {B} WHERE BUYER_ID='04348409'),
      own AS (SELECT EDRPOU, ROLE, PARTY_NORM, {KEY} K FROM {OWN} WHERE EDRPOU IN (SELECT EDRPOU FROM bidders))
      SELECT off.NM, own.EDRPOU, own.ROLE, own.PARTY_NORM FROM off JOIN own ON own.K = off.K WHERE LENGTH(off.K) >= 12""")
finally:
    print("QLOG", QLOG)
    conn.close()
