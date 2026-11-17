"""Skeptic re-derivation, Case B (Oliivka). Read-only SELECTs; aggregates only."""
import time, snowflake.connector
conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
LOG = []


def q(label, sql, cap=200):
    t = time.time(); cur.execute(sql); rows = cur.fetchmany(cap + 1)
    cols = [d[0] for d in cur.description]; dt = time.time() - t
    LOG.append((label, cur.sfqid, round(dt, 1)))
    print(f"\n### {label}  qid={cur.sfqid}  {dt:.1f}s  rows={len(rows)}", flush=True)
    print(" | ".join(cols))
    for r in rows[:cap]: print(" | ".join(str(x) for x in r))
    return rows


LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"

q("owners view columns", "SELECT COLUMN_NAME, DATA_TYPE FROM PROZORRO.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='DEV' AND TABLE_NAME='MC_V_EDR_OWNERS_LATEST' ORDER BY ORDINAL_POSITION")
q("owners roles", f"SELECT ROLE, COUNT(*) n, COUNT(DISTINCT EDRPOU) firms FROM {OWN} GROUP BY 1 ORDER BY 2 DESC")

# 1. integrity at Oliivka
q("Oliivka 04348409 integrity in bid view", f"""
WITH b AS (SELECT * FROM {LB} WHERE BUYER_ID='04348409'),
l AS (SELECT TID, LOT_ID, MAX(N_BIDDERS) nbf, MIN(N_BIDDERS) nbf_min, COUNT(*) r, COUNT(DISTINCT EDRPOU) nba, COUNT(DISTINCT WINNER) nw,
             COUNT_IF(EDRPOU=WINNER) win_in, MAX(WINNER) w FROM b GROUP BY 1,2)
SELECT (SELECT COUNT(DISTINCT BUYER_NAME)||' / '||ANY_VALUE(BUYER_NAME)||' / '||ANY_VALUE(BUYER_REGION)||' / '||ANY_VALUE(BUYER_KIND) FROM b) who,
  (SELECT COUNT(*) FROM b) rows_, (SELECT COUNT(*) FROM (SELECT DISTINCT TID, LOT_ID, EDRPOU FROM b)) dist_bid_rows,
  COUNT(*) lots, COUNT(DISTINCT TID) tenders, COUNT_IF(nbf>=2) lots_nbfield2, COUNT_IF(nba>=2) lots_actual2,
  COUNT_IF(nbf<>nba) nb_mismatch, COUNT_IF(nbf<>nbf_min) nb_inconsistent, COUNT_IF(nw>1) multi_winner,
  COUNT_IF(nba>=2 AND w IS NOT NULL) lots2_with_winner, COUNT_IF(nba>=2 AND win_in>0) lots2_winner_among_bidders,
  COUNT(DISTINCT IFF(nba>=2, TID, NULL)) tenders_actual2
FROM l""")

# 2. national integrity
q("national integrity of bid view", f"""
SELECT COUNT(*) rows_, COUNT(DISTINCT TID, LOT_ID, EDRPOU) dist_bids, COUNT(DISTINCT TID, LOT_ID) lots, MIN(EVENT_DATE) d0, MAX(EVENT_DATE) d1 FROM {LB}""")

# 3. rates under two role definitions
BASE = f"""
WITH b AS (SELECT DISTINCT TID, LOT_ID, TID||'|'||LOT_ID LK, EDRPOU, WINNER, BUYER_ID, BUYER_NAME, BUYER_REGION, EVENT_DATE FROM {LB}),
lots AS (SELECT LK, ANY_VALUE(TID) TID, ANY_VALUE(BUYER_ID) BID, ANY_VALUE(BUYER_NAME) BN, ANY_VALUE(BUYER_REGION) BR,
                COUNT(DISTINCT EDRPOU) NB, MAX(WINNER) W, COUNT_IF(EDRPOU=WINNER) WIN_IN, MIN(EVENT_DATE) D
         FROM b GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) >= 2),
own AS (SELECT DISTINCT EDRPOU, ROLE, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN}),
kc AS (SELECT K, COUNT(DISTINCT EDRPOU) NF FROM own WHERE LENGTH(K)>=12 GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU)<=10),
ok AS (SELECT o.EDRPOU, o.K, MAX(IFF(o.ROLE<>'signer',1,0)) NONSIG FROM own o JOIN kc USING (K) GROUP BY 1,2),
bk AS (SELECT DISTINCT b.LK, b.EDRPOU, ok.K, ok.NONSIG FROM b JOIN ok USING (EDRPOU) JOIN lots USING (LK)),
pr AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB, MAX(IFF(a.NONSIG=1 AND c.NONSIG=1,1,0)) NS
       FROM bk a JOIN bk c ON a.LK=c.LK AND a.K=c.K AND a.EDRPOU<c.EDRPOU GROUP BY 1,2,3),
pl AS (SELECT p.LK, COUNT(*) NP, MAX(NS) NS_ANY,
              COUNT_IF(l.W IN (p.FA,p.FB) AND l.WIN_IN>0) WLP, COUNT_IF(l.W IN (p.FA,p.FB) AND l.WIN_IN>0 AND NS=1) WLP_NS
       FROM pr p JOIN lots l USING (LK) GROUP BY 1),
fl AS (SELECT l.*, COALESCE(pl.NP,0) NP, COALESCE(pl.NS_ANY,0) NS_ANY, COALESCE(pl.WLP,0) WLP, COALESCE(pl.WLP_NS,0) WLP_NS,
              (BR ILIKE '%Житомир%') ZH, (BN ILIKE '%СІЛЬСЬКА РАДА%') VC, (BID='04348409') O1, (BN ILIKE '%ОЛІЇВСЬК%') OALL
       FROM lots l LEFT JOIN pl USING (LK))
"""
AGG = """COUNT(*) lots2, COUNT_IF(NP>0) l_any, COUNT_IF(NS_ANY=1) l_nonsigner,
  COUNT_IF(WIN_IN>0) lots_w, COUNT_IF(WLP>0) lw_any, COUNT_IF(WLP_NS>0) lw_nonsigner,
  SUM(IFF(WIN_IN>0, NB-1, 0)) wl_dyads, SUM(WLP) wl_dyads_linked, SUM(WLP_NS) wl_dyads_linked_ns,
  COUNT_IF(NB=2) duels, COUNT_IF(NB=2 AND WLP>0) duels_linked, COUNT_IF(NB=2 AND WLP_NS>0) duels_linked_ns"""
GR = [("national", "TRUE"), ("national_excl_oliivka", "NOT OALL"), ("zhytomyr", "ZH"), ("village_councils", "VC"),
      ("zhytomyr_vc", "ZH AND VC"), ("zhytomyr_vc_excl_O1", "ZH AND VC AND NOT O1"), ("oliivka_04348409", "O1")]
q("rates by group, all roles vs non-signer roles", BASE + "\n" + "\nUNION ALL ".join(
    f"SELECT '{g}' grp, {AGG} FROM fl WHERE {c}" for g, c in GR))

# 4. linked lots at Oliivka with roles of the shared key
q("Oliivka linked lots detail", BASE + """
, kr AS (SELECT o.EDRPOU, o.K, LISTAGG(DISTINCT o.ROLE, ',') ROLES FROM own o GROUP BY 1,2),
lt AS (SELECT TID, COUNT(DISTINCT LOT_ID) NL FROM b WHERE BUYER_ID='04348409' GROUP BY 1)
SELECT l.TID, l.LK, l.D, l.NB, l.W, p.FA, p.FB, p.NS, a.K, kc.NF, k1.ROLES roles_a, k2.ROLES roles_b, lt.NL lots_in_tender
FROM fl l JOIN pr p USING (LK)
JOIN bk a ON a.LK=p.LK AND a.EDRPOU=p.FA JOIN bk c ON c.LK=p.LK AND c.EDRPOU=p.FB AND c.K=a.K
JOIN kr k1 ON k1.EDRPOU=p.FA AND k1.K=a.K JOIN kr k2 ON k2.EDRPOU=p.FB AND k2.K=a.K JOIN kc ON kc.K=a.K
JOIN lt ON lt.TID=l.TID
WHERE l.O1 ORDER BY l.D""")

# 5. Oliivka by year x method
q("Oliivka lots by year x method (actual >=2 bidders)", BASE + f"""
, m AS (SELECT DISTINCT TID||'|'||LOT_ID LK, METHOD FROM {LB} WHERE BUYER_ID='04348409')
SELECT YEAR(D) yr, m.METHOD, COUNT(*) lots2, COUNT_IF(WIN_IN>0) lots_w, COUNT(DISTINCT IFF(WIN_IN>0,TID,NULL)) tenders_w,
       COUNT_IF(NB=2) duels, COUNT_IF(NP>0) linked, COUNT_IF(WLP>0) wl_linked
FROM fl JOIN m USING (LK) WHERE O1 GROUP BY ROLLUP(1,2) ORDER BY 1,2""")

# 6. GOLD for 04348409
q("GOLD 04348409 versions", f"""SELECT COUNT(*) rows_, COUNT(DISTINCT TENDER_ID) tid, COUNT(DISTINCT TENDER_HASH_ID) hid,
  COUNT(DISTINCT PROCURER_NAME) names, ANY_VALUE(PROCURER_NAME) nm, ANY_VALUE(PROCURER_REGION) rg FROM {G} WHERE PROCURER_EDRPOU='04348409'""")
q("GOLD 04348409 method mix, latest version per tender", f"""
WITH t AS (SELECT TENDER_ID, PROCUREMENT_METHOD, STATUS, VALUE_CURRENCY, VALUE_AMOUNT, TOTAL_CONTRACT_AMOUNT,
                  SIGNAL_UNIQUE_BIDDER_COUNT SUBC, DATE_CREATED
           FROM {G} WHERE PROCURER_EDRPOU='04348409' QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC)=1)
SELECT PROCUREMENT_METHOD, STATUS, VALUE_CURRENCY, COUNT(*) n, ROUND(SUM(VALUE_AMOUNT)) val, ROUND(SUM(TOTAL_CONTRACT_AMOUNT)) contract,
       COUNT(TOTAL_CONTRACT_AMOUNT) n_contract_nonnull, COUNT(SUBC) n_subc, COUNT_IF(SUBC>=2) subc2,
       COUNT_IF(SUBC>=2 AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025) subc2_1825
FROM t GROUP BY ROLLUP(1,2,3) ORDER BY 1,2,3""", cap=60)
conn.close()
print("\n### query log")
for l in LOG: print(l)
