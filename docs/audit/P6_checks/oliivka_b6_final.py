"""Case B check: bid contact persons/addresses of the pair; GOLD method mix of Oliivka council; ratio arithmetic."""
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


LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
A, B = '13577250', '36427918'
T7 = ("('5f0fb48560c2498c83ceae4717c86b3f','6a3f319bccd74a6c855ffa99157d2700','84a3f2cc933d42cf877ad86b6aedd581',"
      "'2b23e95a42c84f9e855003fe599f7972','972943ee35404d3c846fd93d85a8d77e','b4c9ed4556d349729c5b4417dd19bfbe',"
      "'60a2889768d0445bb718b3492593c2cc')")
q("bid contact name / locality / street of the pair (all tenders), counts", f"""
SELECT EDRPOU, CONTACT_NAME, LOCALITY, STREET, COUNT(DISTINCT TID) tenders, COUNT(DISTINCT IFF(TID IN {T7}, TID, NULL)) on_linked7
FROM {CON} WHERE EDRPOU IN ('{A}','{B}','41198416') GROUP BY 1,2,3,4 ORDER BY 1, tenders DESC""", maxrows=60)
q("shared street between pair members (any tender)", f"""
WITH s AS (SELECT DISTINCT EDRPOU, UPPER(REGEXP_REPLACE(COALESCE(LOCALITY,'')||'|'||COALESCE(STREET,''),'\\\\s+',' ')) V FROM {CON}
           WHERE EDRPOU IN ('{A}','{B}','41198416') AND STREET IS NOT NULL)
SELECT a.EDRPOU, b.EDRPOU, a.V FROM s a JOIN s b ON a.V=b.V AND a.EDRPOU<b.EDRPOU""")
q("Oliivka council 04348409 in GOLD: rows vs distinct tenders", f"""
SELECT COUNT(*) n_rows, COUNT(DISTINCT TENDER_ID) n_tid, COUNT(DISTINCT TENDER_HASH_ID) n_hash FROM {G} WHERE PROCURER_EDRPOU='04348409'""")
q("Oliivka council 04348409 GOLD method mix (latest version per tender, UAH)", f"""
WITH t AS (SELECT TENDER_ID, PROCUREMENT_METHOD, PROCUREMENT_METHOD_TYPE, STATUS, VALUE_CURRENCY, VALUE_AMOUNT, TOTAL_CONTRACT_AMOUNT
           FROM {G} WHERE PROCURER_EDRPOU='04348409' QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
SELECT PROCUREMENT_METHOD, PROCUREMENT_METHOD_TYPE, COUNT(*) tenders, COUNT_IF(STATUS='complete') complete,
  ROUND(SUM(IFF(STATUS='complete' AND VALUE_CURRENCY='UAH', TOTAL_CONTRACT_AMOUNT, 0))) contract_uah_complete, COUNT(DISTINCT VALUE_CURRENCY) ncur
FROM t GROUP BY ROLLUP(1,2) ORDER BY tenders DESC""", maxrows=30)
conn.close()

# ratio arithmetic from observed counts (qids in caller report)
R = {
 "lot_any_edr": [("oliivka_council", 7, 90), ("oliivka_3", 7, 252), ("oliivka_all", 7, 405), ("national", 4263, 1297247),
                 ("zhytomyr", 353, 49768), ("zhytomyr_excl_oliivka", 346, 49363), ("village_councils", 174, 21916),
                 ("village_councils_excl_oliivka", 167, 21826), ("zhytomyr_village_councils", 84, 1739),
                 ("zhytomyr_vc_excl_oliivka_council", 84 - 7, 1739 - 90)],
 "lot_strict_pair": [("oliivka_council", 7, 90), ("national", 1727, 1297247)],
 "lot_any_edr_all_lots_denominator": [("oliivka_council", 7, 117), ("national_excl", 4256, 2515848)],
 "lot_strict_all_lots_denominator": [("oliivka_council", 7, 117), ("national_excl", 1720, 2515848)],
 "winner_loser_dyad": [("oliivka_council", 3, 200), ("oliivka_3", 3, 638), ("national", 1726, 2666683), ("zhytomyr", 211, 114011),
                       ("village_councils", 88, 44304), ("zhytomyr_village_councils", 62, 3736)],
 "winner_linked_lot": [("oliivka_council", 3, 73), ("national", 1726, 1178112), ("zhytomyr", 211, 46464),
                       ("village_councils", 88, 19661), ("zhytomyr_village_councils", 62, 1545)],
 "contact_lot": [("oliivka_3", 2, 252), ("national", 5733, 1297247)],
}
print("\n### ratio arithmetic")
for k, rows in R.items():
    o = rows[0][1] / rows[0][2]
    for g, n, d in rows:
        print(f"{k:34s} {g:34s} {n:>6}/{d:<9} = {100*n/d:8.4f}%   oliivka/this = {o/(n/d):7.2f}x")
print("mixed units: oliivka winner-linked LOT rate / national DYAD rate =", round((3/73)/(1726/2666683), 1), "x")
print("Peter as reported: 5.77/0.0635 =", round(5.77/0.0635, 1), "x ; 3/52 =", round(100*3/52, 3), "%")
