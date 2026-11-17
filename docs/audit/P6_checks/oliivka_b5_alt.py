"""Case B check: Peter's winner-loser definition, alternative denominators, prices, DASU by hash id,
other Zhytomyr pairs, contact pair, local market size, favouritism CSV."""
import time, csv, snowflake.connector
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
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"; SP = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"; DZ = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
A, B = '13577250', '36427918'
T7 = ("('5f0fb48560c2498c83ceae4717c86b3f','6a3f319bccd74a6c855ffa99157d2700','84a3f2cc933d42cf877ad86b6aedd581',"
      "'2b23e95a42c84f9e855003fe599f7972','972943ee35404d3c846fd93d85a8d77e','b4c9ed4556d349729c5b4417dd19bfbe',"
      "'60a2889768d0445bb718b3492593c2cc')")
EDR = f"""
own AS (SELECT DISTINCT EDRPOU, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN}),
kok AS (SELECT K FROM own WHERE LENGTH(K)>=12 GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU)<=10),
bk AS (SELECT DISTINCT b.LK, b.EDRPOU, o.K FROM bids b JOIN own o ON o.EDRPOU=b.EDRPOU JOIN kok USING (K)),
ep AS (SELECT DISTINCT a.LK, a.EDRPOU FA, c.EDRPOU FB FROM bk a JOIN bk c ON c.LK=a.LK AND c.K=a.K AND a.EDRPOU<c.EDRPOU),
spn AS (SELECT DISTINCT LEAST(FIRM_A,FIRM_B) A, GREATEST(FIRM_A,FIRM_B) B FROM {SP}),
spp AS (SELECT DISTINCT a.LK, a.EDRPOU FA, c.EDRPOU FB FROM bids a JOIN spn ON spn.A=a.EDRPOU JOIN bids c ON c.LK=a.LK AND c.EDRPOU=spn.B)"""

# queries 1-4 already run: qids 01c878bc-0104-11cc-001b-805b01f1d1ca, 01c878bc-0104-14ca-001b-805b01f1f166, 01c878bc-0104-130f-001b-805b01efb382, 01c878bc-0104-13b1-001b-805b01f0b262, 01c878bc-0104-14cd-001b-805b01f1e202
# 5. DASU by hash id
q("DASU on tenders of Oliivka entities (GOLD hash ids + competitive-view TIDs), by buyer", f"""
WITH t AS (SELECT DISTINCT TENDER_HASH_ID H, PROCURER_EDRPOU P FROM {G} WHERE PROCURER_NAME ILIKE '%ОЛІЇВСЬК%'
           UNION SELECT DISTINCT TID, BUYER_ID FROM {LB} WHERE BUYER_NAME ILIKE '%ОЛІЇВСЬК%'),
c AS (SELECT DISTINCT TID FROM {LB} WHERE BUYER_NAME ILIKE '%ОЛІЇВСЬК%'),
dz AS (SELECT RAW_DATA:tender_id::STRING H, ARRAY_TO_STRING(RAW_DATA:conclusion:violationType::ARRAY, ',') vt,
             RAW_DATA:conclusion:violationOccurred::BOOLEAN vo FROM {DZ}),
d AS (SELECT dz.* FROM dz JOIN (SELECT DISTINCT H FROM t) tt ON tt.H=dz.H),
tc AS (SELECT t.*, IFF(c.TID IS NOT NULL,1,0) comp FROM t LEFT JOIN c ON c.TID=t.H)
SELECT tc.P, COUNT(DISTINCT tc.H) tenders, COUNT(DISTINCT IFF(comp=1, tc.H, NULL)) competitive_tenders,
  COUNT(DISTINCT d.H) monitored, COUNT(DISTINCT IFF(comp=1, d.H, NULL)) monitored_competitive, COUNT(DISTINCT IFF(d.vo, d.H, NULL)) violation,
  COUNT(DISTINCT IFF(d.vt ILIKE '%corruptionAwarded%', d.H, NULL)) corruption_awarded,
  COUNT(DISTINCT IFF(d.vt ILIKE '%rejectionOfBidsNotByLaw%', d.H, NULL)) unlawful_rejection,
  COUNT(DISTINCT IFF(d.H IN {T7}, d.H, NULL)) monitored_linked7
FROM tc LEFT JOIN d ON d.H=tc.H GROUP BY ROLLUP(tc.P) ORDER BY tenders DESC""", maxrows=40)
q("DASU monitorings of the pair's 61 national co-bid tenders", f"""
WITH a AS (SELECT DISTINCT TID, LOT_ID FROM {LB} WHERE EDRPOU='{A}'), b AS (SELECT DISTINCT TID, LOT_ID FROM {LB} WHERE EDRPOU='{B}'),
t AS (SELECT DISTINCT TID FROM a JOIN b USING (TID, LOT_ID))
SELECT (SELECT COUNT(*) FROM t) pair_tenders, COUNT(DISTINCT RAW_DATA:tender_id::STRING) monitored,
  COUNT(DISTINCT IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, RAW_DATA:tender_id::STRING, NULL)) violation,
  LISTAGG(DISTINCT ARRAY_TO_STRING(RAW_DATA:conclusion:violationType::ARRAY, ','), ' | ') types
FROM {DZ} dz JOIN t ON t.TID=dz.RAW_DATA:tender_id::STRING""")

# 6. other pairs at Zhytomyr village councils
q("EDR-linked pairs at Zhytomyr village councils (СІЛЬСЬКА РАДА)", f"""
WITH bids AS (SELECT TID, TID||'|'||LOT_ID LK, EDRPOU, BUYER_ID, BUYER_NAME FROM {LB}
              WHERE N_BIDDERS>=2 AND BUYER_REGION ILIKE '%Житомир%' AND BUYER_NAME ILIKE '%СІЛЬСЬКА РАДА%'), {EDR},
nm AS (SELECT EDRPOU, ANY_VALUE(BIDDER_NAME) N FROM {LB} GROUP BY 1)
SELECT FA, na.N na, FB, nb.N nb, COUNT(DISTINCT ep.LK) lots, COUNT(DISTINCT b.BUYER_ID) buyers, LISTAGG(DISTINCT b.BUYER_NAME, ' ; ') bn
FROM ep JOIN (SELECT DISTINCT LK, BUYER_ID, BUYER_NAME FROM bids) b USING (LK) JOIN nm na ON na.EDRPOU=FA JOIN nm nb ON nb.EDRPOU=FB
GROUP BY 1,2,3,4 ORDER BY lots DESC""")

# 7. contact-linked FOP pair
q("contact-linked FOP pair: national co-bidding and shared-phone breadth", f"""
WITH a AS (SELECT TID, LOT_ID, BUYER_ID, WINNER FROM {LB} WHERE EDRPOU='2056212608'),
     b AS (SELECT TID, LOT_ID FROM {LB} WHERE EDRPOU='3052805999')
SELECT COUNT(*) lots_together, COUNT(DISTINCT BUYER_ID) buyers, COUNT_IF(WINNER='2056212608') win_matv, COUNT_IF(WINNER='3052805999') win_nakon,
  (SELECT COUNT(DISTINCT EDRPOU) FROM {CON} WHERE PHONE9='980427760') phone_users,
  (SELECT COUNT(DISTINCT TID) FROM {CON} WHERE PHONE9='980427760') phone_tenders
FROM a JOIN b USING (TID, LOT_ID)""")

# 8. local market
q("local market: distinct bidders on Oliivka-council CPV45 lots and Zhytomyr-region road-type CPVs 2020-2021", f"""
SELECT 'oliivka_council_cpv45' g, COUNT(DISTINCT EDRPOU) bidders, COUNT(DISTINCT TID||LOT_ID) lots FROM {LB} WHERE BUYER_ID='04348409' AND CPV LIKE '45%'
UNION ALL SELECT 'oliivka_council_cpv45_2020_21', COUNT(DISTINCT EDRPOU), COUNT(DISTINCT TID||LOT_ID) FROM {LB}
  WHERE BUYER_ID='04348409' AND CPV LIKE '45%' AND EVENT_DATE BETWEEN '2020-01-01' AND '2021-12-31'
UNION ALL SELECT 'zhytomyr_cpv4523_45453_2020_21', COUNT(DISTINCT EDRPOU), COUNT(DISTINCT TID||LOT_ID) FROM {LB}
  WHERE BUYER_REGION ILIKE '%Житомир%' AND (CPV LIKE '4523%' OR CPV LIKE '45453%') AND EVENT_DATE BETWEEN '2020-01-01' AND '2021-12-31'""")
q("pair overlap at Oliivka council", f"""
SELECT COUNT(DISTINCT IFF(EDRPOU='{A}',TID||LOT_ID,NULL)) urartu_lots, COUNT(DISTINCT IFF(EDRPOU='{B}',TID||LOT_ID,NULL)) yevrobud_lots,
  MIN(EVENT_DATE)::DATE first_d, MAX(EVENT_DATE)::DATE last_d
FROM {LB} WHERE BUYER_ID='04348409' AND EDRPOU IN ('{A}','{B}')""")
q("Kovalchuk's other firms co-bidding with Urartu/Yevrobud-9", f"""
SELECT x.EDRPOU, ANY_VALUE(x.BIDDER_NAME) nm, COUNT(*) lots_with_pair_member FROM {LB} x
JOIN {LB} y ON y.TID=x.TID AND y.LOT_ID=x.LOT_ID AND y.EDRPOU IN ('{A}','{B}')
WHERE x.EDRPOU IN ('37572918','41498909') GROUP BY 1""")
q("contact links between the three Armenian-owned road firms (Urartu, Yevrobud-9, Asfalt Plus) any tender", f"""
WITH c AS (SELECT DISTINCT EDRPOU, PHONE9 V FROM {CON} WHERE EDRPOU IN ('{A}','{B}','41198416') AND PHONE9 IS NOT NULL
           UNION SELECT DISTINCT EDRPOU, LOWER(TRIM(EMAIL)) FROM {CON} WHERE EDRPOU IN ('{A}','{B}','41198416') AND EMAIL LIKE '%@%')
SELECT a.EDRPOU, b.EDRPOU, COUNT(*) shared_values FROM c a JOIN c b ON a.V=b.V AND a.EDRPOU<b.EDRPOU GROUP BY 1,2""")
conn.close()

rows = list(csv.DictReader(open(r"C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv", encoding="utf-8")))
oli = [r for r in rows if "ОЛІЇВСЬК" in r["buyer_name"].upper()]
print("\n### favouritism CSV: Oliivka-entity rows", len(oli), "favoured:", sum(r["favoured"] == "True" for r in oli))
for r in oli:
    if r["edrpou"] in (A, B, "41198416") or r["favoured"] == "True":
        print(r["buyer_id"], r["edrpou"], "bids", r["bids"], "wins", r["wins"], "exp", round(float(r["expected"]), 2),
              "ratio", round(float(r["ratio"]), 2), "q", round(float(r["q"]), 3), "pair_firm", r["pair_firm"], "fav", r["favoured"])
