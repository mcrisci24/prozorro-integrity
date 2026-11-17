"""Vendor names, EDR parties, AMCU, favouritism CSV, DASU for Mykolaiv education top vendors."""
import time, csv, snowflake.connector

conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")

def q(label, sql, params=None, maxrows=300):
    t = time.time()
    cur.execute(sql, params or {})
    rows = cur.fetchmany(maxrows)
    cols = [d[0] for d in cur.description]
    print(f"\n### {label}  qid={cur.sfqid}  {time.time()-t:.1f}s")
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(str(x) for x in r))
    return rows

V = ['05475854', '31319242', '30083966', '24789699', '23399393', '31448144', '44571750', '42129888']
inlist = ",".join(f"'{v}'" for v in V)

q("columns holding supplier/party names in SILVER/DEV", """
SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA IN ('SILVER','DEV','GOLD') AND (COLUMN_NAME ILIKE '%SUPPLIER%NAME%' OR COLUMN_NAME ILIKE '%TENDERER%NAME%'
   OR COLUMN_NAME ILIKE '%SUPPLIER_LEGAL%' OR COLUMN_NAME ILIKE 'COMPANY_NAME' OR COLUMN_NAME ILIKE 'FIRM_NAME' OR COLUMN_NAME ILIKE 'ENTITY_NAME')
ORDER BY 1,2 LIMIT 60
""")

q("bidder names in lot bids", f"""
SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) nm, COUNT(*) n_bids, COUNT(DISTINCT TID) n_tids,
  SUM(IFF(WINNER=EDRPOU,1,0)) n_wins, COUNT(DISTINCT BUYER_ID) n_buyers
FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED WHERE EDRPOU IN ({inlist}) GROUP BY 1
""")

q("EDR parties", f"""
SELECT EDRPOU, ROLE, PARTY_NORM FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST WHERE EDRPOU IN ({inlist}) ORDER BY 1,2 LIMIT 100
""")

q("AMCU firms", f"SELECT EDRPOU FROM PROZORRO.DEV.MC_V_AMCU_FIRMS WHERE EDRPOU IN ({inlist})")
q("AMCU decisions", f"""
SELECT CODE, COUNT(*) n, MIN(DECISION_DATE) d0, MAX(DECISION_DATE) d1
FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE CODE IN ({inlist}) GROUP BY 1
""")
q("strict pairs touching these vendors", f"""
SELECT FIRM_A, FIRM_B FROM PROZORRO.DEV.MC_V_STRICT_PAIRS WHERE FIRM_A IN ({inlist}) OR FIRM_B IN ({inlist})
""")

# competitive lots at this buyer: who bids against 05475854 (catering) and how often alone
q("05475854 lots at 02145010: n_bidders distribution", """
SELECT N_BIDDERS, COUNT(DISTINCT TID||LOT_ID) n_lots, SUM(IFF(WINNER='05475854',1,0)) wins_rows,
  ROUND(SUM(IFF(WINNER='05475854',AWARD_AMOUNT,0))/1e6,1) award_m
FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED WHERE BUYER_ID='02145010' AND EDRPOU='05475854' GROUP BY 1 ORDER BY 1
""")
q("rivals of 05475854 at 02145010", """
SELECT b2.EDRPOU, ANY_VALUE(b2.BIDDER_NAME) nm, COUNT(DISTINCT b2.TID||b2.LOT_ID) n_lots, SUM(IFF(b2.WINNER=b2.EDRPOU,1,0)) wins
FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED b1
JOIN PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED b2 ON b1.TID=b2.TID AND b1.LOT_ID=b2.LOT_ID AND b2.EDRPOU<>b1.EDRPOU
WHERE b1.BUYER_ID='02145010' AND b1.EDRPOU='05475854' GROUP BY 1 ORDER BY n_lots DESC LIMIT 15
""")

q("DASU monitorings on 02145010 tenders", """
WITH t AS (SELECT DISTINCT TENDER_HASH_ID h, PROCUREMENT_METHOD_TYPE pmt, WINNING_SUPPLIER_EDRPOU sup
           FROM PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS WHERE PROCURER_EDRPOU='02145010'),
m AS (SELECT RAW_DATA:tender_id::STRING h, RAW_DATA:conclusion:violationOccurred::STRING occ,
             ARRAY_TO_STRING(RAW_DATA:conclusion:violationType, ',') vt
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS)
SELECT t.pmt, COUNT(*) n_mon, COUNT(DISTINCT t.h) n_tenders, SUM(IFF(occ='true',1,0)) n_violation,
  SUM(IFF(vt ILIKE '%corruptionAwarded%',1,0)) n_corrAwarded, SUM(IFF(t.sup IN ('31319242','30083966','05475854'),1,0)) n_top3
FROM m JOIN t ON m.h = t.h GROUP BY 1 ORDER BY 2 DESC
""")
conn.close()

# local favouritism CSV
path = "C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv"
with open(path, encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["buyer_id"] == "02145010"]
print(f"\n### favouritism csv rows for 02145010: {len(rows)}")
for r in sorted(rows, key=lambda r: -float(r["ratio"] or 0))[:10]:
    print({k: r[k] for k in ("edrpou", "bids", "wins", "expected", "ratio", "q", "favoured", "amcu", "pair_firm")})
