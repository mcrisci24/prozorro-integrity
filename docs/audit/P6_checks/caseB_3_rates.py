"""Case B: share of competitive lots at Oliivka (04348409) where the winner and a losing rival
share an EDR person key or a bid address; same rule nationally. Read-only, aggregated."""
import json
from caseB_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
FAM = "('04348409','43019690','43952184','45024428','44037548','42515118','44786315','42427933','45280577','43930030','44869129','44700160')"

CTE = f"""
WITH bids AS (
  SELECT TID, COALESCE(LOT_ID,'~') LOT, BUYER_ID, EDRPOU, WINNER, EVENT_DATE
  FROM {B} WHERE EDRPOU IS NOT NULL),
lots AS (
  SELECT TID, LOT, ANY_VALUE(BUYER_ID) BUYER_ID, MIN(EVENT_DATE) D, COUNT(DISTINCT EDRPOU) NB,
         COUNT(DISTINCT WINNER) NW, MAX(WINNER) W, COUNT_IF(EDRPOU = WINNER) W_ROWS
  FROM bids GROUP BY 1,2),
duel_lots AS (SELECT * FROM lots WHERE NW = 1 AND W_ROWS >= 1 AND NB >= 2),
pairs AS (
  SELECT DISTINCT l.TID, l.LOT, l.BUYER_ID, l.NB, l.W, b.EDRPOU L
  FROM duel_lots l JOIN bids b ON b.TID = l.TID AND b.LOT = l.LOT AND b.EDRPOU <> l.W),
pkey AS (
  SELECT DISTINCT EDRPOU, ROLE,
         REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K
  FROM {OWN} WHERE PARTY_NORM IS NOT NULL),
kn AS (SELECT K, COUNT(DISTINCT EDRPOU) NCO FROM pkey WHERE K <> '' GROUP BY K),
fp AS (SELECT DISTINCT W, L FROM pairs),
plink AS (
  SELECT fp.W, fp.L,
    MAX(IFF(a.ROLE IN ('founder','signer') AND b.ROLE IN ('founder','signer'), 1, 0)) P_FS,
    MAX(IFF(a.ROLE IN ('founder','signer') AND b.ROLE IN ('founder','signer') AND kn.NCO <= 10 AND LENGTH(a.K) >= 12, 1, 0)) P_FS_CAP,
    1 P_ANY,
    MAX(IFF(kn.NCO <= 10 AND LENGTH(a.K) >= 12, 1, 0)) P_ANY_CAP
  FROM fp JOIN pkey a ON a.EDRPOU = fp.W
          JOIN pkey b ON b.EDRPOU = fp.L AND b.K = a.K
          JOIN kn ON kn.K = a.K
  WHERE a.K <> ''
  GROUP BY 1,2),
ca AS (
  SELECT DISTINCT TID, EDRPOU,
         REGEXP_REPLACE(UPPER(COALESCE(LOCALITY,'') || '|' || STREET), '[^А-ЯІЇЄҐA-Z0-9|]', '') AK,
         IFF(REGEXP_LIKE(STREET, '.*[0-9].*'), 1, 0) HASNUM
  FROM {CON} WHERE STREET IS NOT NULL AND TRIM(STREET) <> ''),
an AS (SELECT AK, COUNT(DISTINCT EDRPOU) NBID FROM ca GROUP BY AK),
tp AS (SELECT DISTINCT TID, W, L FROM pairs),
alink AS (
  SELECT tp.TID, tp.W, tp.L, 1 A_ALL,
         MAX(IFF(an.NBID <= 5, 1, 0)) A_CAP,
         MAX(IFF(an.NBID <= 5 AND x.HASNUM = 1, 1, 0)) A_CAP_NUM
  FROM tp JOIN ca x ON x.TID = tp.TID AND x.EDRPOU = tp.W
          JOIN ca y ON y.TID = tp.TID AND y.EDRPOU = tp.L AND y.AK = x.AK
          JOIN an ON an.AK = x.AK
  GROUP BY 1,2,3),
fa AS (SELECT DISTINCT EDRPOU, AK, HASNUM FROM ca),
aflink AS (
  SELECT fp.W, fp.L, 1 AF_ALL, MAX(IFF(an.NBID <= 5, 1, 0)) AF_CAP
  FROM fp JOIN fa x ON x.EDRPOU = fp.W JOIN fa y ON y.EDRPOU = fp.L AND y.AK = x.AK JOIN an ON an.AK = x.AK
  GROUP BY 1,2),
pf AS (
  SELECT p.TID, p.LOT, p.BUYER_ID, p.NB, p.W, p.L,
    COALESCE(pl.P_FS,0) P_FS, COALESCE(pl.P_FS_CAP,0) P_FS_CAP, COALESCE(pl.P_ANY,0) P_ANY, COALESCE(pl.P_ANY_CAP,0) P_ANY_CAP,
    COALESCE(al.A_ALL,0) A_ALL, COALESCE(al.A_CAP,0) A_CAP, COALESCE(al.A_CAP_NUM,0) A_CAP_NUM,
    COALESCE(af.AF_ALL,0) AF_ALL, COALESCE(af.AF_CAP,0) AF_CAP
  FROM pairs p
  LEFT JOIN plink pl ON pl.W = p.W AND pl.L = p.L
  LEFT JOIN alink al ON al.TID = p.TID AND al.W = p.W AND al.L = p.L
  LEFT JOIN aflink af ON af.W = p.W AND af.L = p.L),
pf2 AS (
  SELECT pf.*,
    GREATEST(P_FS, A_ALL) U_FS_A, GREATEST(P_FS_CAP, A_CAP) U_FS_A_CAP,
    GREATEST(P_ANY, A_ALL) U_ANY_A, GREATEST(P_ANY_CAP, A_CAP) U_ANY_A_CAP,
    GREATEST(P_ANY, AF_ALL) U_ANY_AF, GREATEST(P_ANY_CAP, AF_CAP) U_ANY_AF_CAP
  FROM pf),
lf AS (
  SELECT TID, LOT, BUYER_ID, NB,
    MAX(P_FS) P_FS, MAX(P_FS_CAP) P_FS_CAP, MAX(P_ANY) P_ANY, MAX(P_ANY_CAP) P_ANY_CAP,
    MAX(A_ALL) A_ALL, MAX(A_CAP) A_CAP, MAX(A_CAP_NUM) A_CAP_NUM, MAX(AF_ALL) AF_ALL, MAX(AF_CAP) AF_CAP,
    MAX(U_FS_A) U_FS_A, MAX(U_FS_A_CAP) U_FS_A_CAP, MAX(U_ANY_A) U_ANY_A, MAX(U_ANY_A_CAP) U_ANY_A_CAP,
    MAX(U_ANY_AF) U_ANY_AF, MAX(U_ANY_AF_CAP) U_ANY_AF_CAP
  FROM pf2 GROUP BY 1,2,3,4)
"""
FLAGS = ["P_FS","P_FS_CAP","P_ANY","P_ANY_CAP","A_ALL","A_CAP","A_CAP_NUM","AF_ALL","AF_CAP",
         "U_FS_A","U_FS_A_CAP","U_ANY_A","U_ANY_A_CAP","U_ANY_AF","U_ANY_AF_CAP"]
S = ", ".join(f"SUM({f}) {f}" for f in FLAGS)
SCOPES = [("oliivka", "BUYER_ID = '04348409'"), ("oliivka_family", f"BUYER_ID IN {FAM}"),
          ("national", "TRUE"), ("national_excl_oliivka", "BUYER_ID <> '04348409'")]
parts = []
for unit, src in [("lot", "lf"), ("pair", "pf2")]:
    for ver, cond in [("eq2", "NB = 2"), ("ge2", "NB >= 2")]:
        for sc, sw in SCOPES:
            parts.append(f"SELECT '{unit}' UNIT, '{ver}' VER, '{sc}' SCOPE, COUNT(*) N, "
                         f"COUNT(DISTINCT W||'-'||L) N_FIRM_PAIRS, {S} FROM {src} WHERE {cond} AND {sw}"
                         if unit == "pair" else
                         f"SELECT '{unit}' UNIT, '{ver}' VER, '{sc}' SCOPE, COUNT(*) N, NULL N_FIRM_PAIRS, {S} FROM {src} WHERE {cond} AND {sw}")
sql = CTE + "\n UNION ALL \n".join(parts)
conn, cur = connect()
try:
    # denominators context: all lots at Oliivka incl. no-winner lots
    q(cur, "oliivka lot structure", f"""
      WITH bids AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, BUYER_ID, EDRPOU, WINNER FROM {B} WHERE BUYER_ID='04348409'),
      lots AS (SELECT TID, LOT, COUNT(DISTINCT EDRPOU) NB, COUNT(DISTINCT WINNER) NW, COUNT_IF(EDRPOU=WINNER) WR FROM bids GROUP BY 1,2)
      SELECT LEAST(NB,3) NB3, NW, (WR>=1) W_IN_BIDS, COUNT(*) LOTS FROM lots GROUP BY 1,2,3 ORDER BY 1,2,3""")
    q(cur, "national lot structure", f"""
      WITH bids AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, EDRPOU, WINNER FROM {B} WHERE EDRPOU IS NOT NULL),
      lots AS (SELECT TID, LOT, COUNT(DISTINCT EDRPOU) NB, COUNT(DISTINCT WINNER) NW, COUNT_IF(EDRPOU=WINNER) WR FROM bids GROUP BY 1,2)
      SELECT LEAST(NB,3) NB3, LEAST(NW,2) NW, (WR>=1) W_IN_BIDS, COUNT(*) LOTS FROM lots GROUP BY 1,2,3 ORDER BY 1,2,3""")
    cols, rows = q(cur, "case B rates (all units/versions/scopes)", sql, maxshow=0)
    out = [dict(zip(cols, r)) for r in rows]
    with open("caseB_rates.json", "w", encoding="utf-8") as f:
        json.dump(out, f, default=str, ensure_ascii=False, indent=1)
    for r in out:
        print(r["UNIT"], r["VER"], r["SCOPE"], "N=", r["N"], "firm_pairs=", r["N_FIRM_PAIRS"],
              {k: r[k] for k in FLAGS})
finally:
    print("QLOG", QLOG)
    conn.close()
