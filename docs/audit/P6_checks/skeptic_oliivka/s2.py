"""Skeptic check 2: role of the shared person; 'owner or head' definition; construction-only (CPV 45) baselines."""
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

q("EDR rows of the two firms", f"""SELECT EDRPOU, ROLE, PARTY_NORM, IS_CORPORATE FROM {OWN}
WHERE EDRPOU IN ('13577250','36427918') ORDER BY 1,2,3""")
q("all EDR rows carrying the Kovalchuk key", f"""SELECT EDRPOU, ROLE, PARTY_NORM FROM {OWN}
WHERE REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','')='КОВАЛЬЧУКРУСЛАНАМИКОЛАЇВНА' ORDER BY 1,2""")

BASE = f"""
WITH b AS (SELECT DISTINCT TID, LOT_ID, TID||'|'||LOT_ID LK, EDRPOU, WINNER, BUYER_ID, BUYER_NAME, BUYER_REGION, CPV FROM {LB}),
lots AS (SELECT LK, ANY_VALUE(BUYER_ID) BID, ANY_VALUE(BUYER_NAME) BN, ANY_VALUE(BUYER_REGION) BR, ANY_VALUE(CPV) CPV,
                COUNT(DISTINCT EDRPOU) NB, MAX(WINNER) W, COUNT_IF(EDRPOU=WINNER) WIN_IN
         FROM b GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU) >= 2),
own AS (SELECT DISTINCT EDRPOU, ROLE, (ROLE='signer' AND PARTY_NORM LIKE '% КЕРІВНИК') HEAD,
               REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K FROM {OWN}),
kc AS (SELECT K FROM own WHERE LENGTH(K)>=12 GROUP BY 1 HAVING COUNT(DISTINCT EDRPOU)<=10),
ok AS (SELECT o.EDRPOU, o.K, MAX(IFF(o.ROLE<>'signer' OR o.HEAD,1,0)) OH FROM own o JOIN kc USING (K) GROUP BY 1,2),
bk AS (SELECT DISTINCT b.LK, b.EDRPOU, ok.K, ok.OH FROM b JOIN ok USING (EDRPOU) JOIN lots USING (LK)),
pr AS (SELECT a.LK, a.EDRPOU FA, c.EDRPOU FB, MAX(IFF(a.OH=1 AND c.OH=1,1,0)) OH
       FROM bk a JOIN bk c ON a.LK=c.LK AND a.K=c.K AND a.EDRPOU<c.EDRPOU GROUP BY 1,2,3),
pl AS (SELECT p.LK, COUNT(*) NP, MAX(p.OH) OH_ANY, COUNT_IF(l.W IN (p.FA,p.FB) AND l.WIN_IN>0) WLP,
              COUNT_IF(l.W IN (p.FA,p.FB) AND l.WIN_IN>0 AND p.OH=1) WLP_OH
       FROM pr p JOIN lots l USING (LK) GROUP BY 1),
fl AS (SELECT l.*, COALESCE(pl.NP,0) NP, COALESCE(pl.OH_ANY,0) OH_ANY, COALESCE(pl.WLP,0) WLP, COALESCE(pl.WLP_OH,0) WLP_OH,
              (BR ILIKE '%Житомир%') ZH, (BN ILIKE '%СІЛЬСЬКА РАДА%') VC, (BID='04348409') O1, (CPV LIKE '45%') C45
       FROM lots l LEFT JOIN pl USING (LK))
"""
AGG = """COUNT(*) lots2, COUNT_IF(NP>0) l_any, COUNT_IF(OH_ANY=1) l_owner_or_head,
  COUNT_IF(WIN_IN>0) lots_w, COUNT_IF(WLP>0) lw_any, COUNT_IF(WLP_OH>0) lw_owner_or_head"""
GR = [("national", "TRUE"), ("national_cpv45", "C45"), ("zhytomyr_cpv45", "ZH AND C45"), ("vc_cpv45", "VC AND C45"),
      ("zhytomyr_vc", "ZH AND VC"), ("oliivka_04348409", "O1"), ("oliivka_cpv45", "O1 AND C45")]
q("rates: all roles vs founder/beneficiary/head only; construction baselines", BASE + "\n" + "\nUNION ALL ".join(
    f"SELECT '{g}' grp, {AGG} FROM fl WHERE {c}" for g, c in GR))
conn.close()
print("\n### query log")
for l in LOG: print(l)
