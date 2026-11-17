"""Independent national baseline for the person-key link rule (any EDR role), capped and uncapped,
at pair and lot level, plus confounder cuts (region, year, legal-entity share) and Oliivka's rank.
Then GOLD method mix for Oliivka (latest version per TENDER_ID), by status. Read-only, aggregated."""
import json
from scipy.stats import beta
from s_common import connect, q, QLOG
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
BUY = "04348409"
CTE = f"""
WITH bl AS (SELECT DISTINCT TID, COALESCE(LOT_ID,'~') LOT, EDRPOU, WINNER FROM {B} WHERE EDRPOU IS NOT NULL),
lm AS (SELECT TID, COALESCE(LOT_ID,'~') LOT, MIN(BUYER_ID) BUYER_ID, COUNT(DISTINCT BUYER_ID) NBUY,
              MIN(BUYER_REGION) REG, YEAR(MIN(EVENT_DATE)) YR FROM {B} GROUP BY 1,2),
lot AS (SELECT TID, LOT, COUNT(DISTINCT EDRPOU) NB, COUNT(DISTINCT WINNER) NW, MAX(WINNER) W,
               MAX(IFF(EDRPOU = WINNER, 1, 0)) WB FROM bl GROUP BY 1,2),
aw AS (SELECT lot.TID, lot.LOT, lot.NB, lot.W, lm.BUYER_ID, lm.NBUY, lm.REG, lm.YR
       FROM lot JOIN lm ON lm.TID = lot.TID AND lm.LOT = lot.LOT WHERE lot.NW = 1 AND lot.WB = 1 AND lot.NB >= 2),
wl AS (SELECT DISTINCT aw.TID, aw.LOT, aw.NB, aw.W, aw.BUYER_ID, aw.NBUY, aw.REG, aw.YR, bl.EDRPOU L
       FROM aw JOIN bl ON bl.TID = aw.TID AND bl.LOT = aw.LOT AND bl.EDRPOU <> aw.W),
keys AS (SELECT DISTINCT EDRPOU, K FROM (
           SELECT EDRPOU, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM,' КЕРІВНИК$',''),'[^А-ЯІЇЄҐA-Z]','') K
           FROM {OWN} WHERE PARTY_NORM IS NOT NULL) WHERE K <> ''),
kc AS (SELECT K, COUNT(DISTINCT EDRPOU) NCO FROM keys GROUP BY K),
kk AS (SELECT keys.EDRPOU, keys.K, IFF(kc.NCO <= 10 AND LENGTH(keys.K) >= 12, 1, 0) CAPOK FROM keys JOIN kc ON kc.K = keys.K),
fp AS (SELECT DISTINCT W, L FROM wl),
lk AS (SELECT fp.W, fp.L, 1 LU, MAX(x.CAPOK) LC FROM fp
         JOIN kk x ON x.EDRPOU = fp.W JOIN kk y ON y.EDRPOU = fp.L AND y.K = x.K GROUP BY 1,2),
pf AS (SELECT wl.*, COALESCE(lk.LU,0) LU, COALESCE(lk.LC,0) LC, IFF(LENGTH(wl.W) = 8 AND LENGTH(wl.L) = 8, 1, 0) LEGAL
       FROM wl LEFT JOIN lk ON lk.W = wl.W AND lk.L = wl.L),
lf AS (SELECT TID, LOT, BUYER_ID, REG, YR, NB, MAX(NBUY) NBUY, MAX(LU) LU, MAX(LC) LC, MAX(LEGAL) ANY_LEGAL FROM pf GROUP BY 1,2,3,4,5,6),
bb AS (SELECT BUYER_ID, COUNT(*) N, SUM(LC) KC, SUM(LU) KU FROM lf GROUP BY 1)
"""
SC = f"IFF(BUYER_ID = '{BUY}', 'oliivka', 'excl')"
parts = [
  f"SELECT 'pair' SEC, {SC} A, IFF(NB = 2, 'eq2', 'gt2') B, COUNT(*) N, SUM(LU) LU, SUM(LC) LC, SUM(LEGAL) X1, SUM(IFF(LEGAL = 1, LC, 0)) X2 FROM pf GROUP BY 1,2,3",
  f"SELECT 'lot', {SC}, IFF(NB = 2, 'eq2', 'gt2'), COUNT(*), SUM(LU), SUM(LC), SUM(ANY_LEGAL), SUM(IFF(NBUY > 1, 1, 0)) FROM lf GROUP BY 1,2,3",
  f"SELECT 'lot_region', REG, {SC}, COUNT(*), SUM(LU), SUM(LC), NULL, NULL FROM lf GROUP BY 1,2,3",
  f"SELECT 'lot_year', YR::STRING, {SC}, COUNT(*), SUM(LU), SUM(LC), NULL, NULL FROM lf GROUP BY 1,2,3",
  """SELECT 'rank', 'n>=20', NULL, COUNT_IF(N >= 20), COUNT_IF(N >= 20 AND KU / N > 5/73), COUNT_IF(N >= 20 AND KC / N > 3/73),
            COUNT_IF(N >= 20 AND KC >= 3), COUNT_IF(N >= 20 AND KC / N >= 3/73) FROM bb""",
  """SELECT 'rank', 'n>=20 kc>=1', NULL, COUNT_IF(N >= 20 AND KC >= 1), SUM(IFF(N >= 20, KC, 0)), SUM(IFF(N >= 20, N, 0)), NULL, NULL FROM bb""",
]
sql = CTE + "\nUNION ALL\n".join(parts)


def ci(k, n):
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return lo, hi


conn, cur = connect()
try:
    rows = q(cur, "national person-key link rates + cuts + rank", sql)
    gold = q(cur, "GOLD Oliivka method class x status (latest version)", f"""
      WITH g AS (SELECT TENDER_ID, DATE_CREATED, PROCUREMENT_METHOD_TYPE M, STATUS, VALUE_AMOUNT V, PROCURER_NAME
                 FROM {G} WHERE PROCURER_EDRPOU = '{BUY}'
                 QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC) = 1)
      SELECT IFF(M IN ('reporting','negotiation','negotiation.quick'), 'noncomp', 'comp') CLS, M, STATUS,
             COUNT(*) N, SUM(V) V, MIN(PROCURER_NAME) NM
      FROM g WHERE YEAR(TRY_TO_TIMESTAMP(DATE_CREATED::STRING)) BETWEEN 2018 AND 2025 GROUP BY 1,2,3 ORDER BY 1,2,3""")
    raw = q(cur, "GOLD Oliivka raw vs distinct tenders", f"""
      SELECT COUNT(*) ROWS_, COUNT(DISTINCT TENDER_ID) TIDS FROM {G} WHERE PROCURER_EDRPOU = '{BUY}'
        AND YEAR(TRY_TO_TIMESTAMP(DATE_CREATED::STRING)) BETWEEN 2018 AND 2025""")
finally:
    print("QLOG", QLOG)
    conn.close()

json.dump({"rates": rows, "gold": gold, "raw": raw}, open("s2_out.json", "w", encoding="utf-8"), default=str, ensure_ascii=False, indent=1)
agg = {}
for r in rows:
    if r["SEC"] in ("pair", "lot"):
        agg[(r["SEC"], r["A"], r["B"])] = r
print("\nsec  scope   ver  N  LU  LC  X1  X2")
for k in sorted(agg):
    r = agg[k]
    print(k, r["N"], r["LU"], r["LC"], r["X1"], r["X2"])
# combine eq2+gt2 into ge2
for sec in ("pair", "lot"):
    for sc in ("oliivka", "excl"):
        n = sum(agg[(sec, sc, v)]["N"] for v in ("eq2", "gt2") if (sec, sc, v) in agg)
        lu = sum(agg[(sec, sc, v)]["LU"] for v in ("eq2", "gt2") if (sec, sc, v) in agg)
        lc = sum(agg[(sec, sc, v)]["LC"] for v in ("eq2", "gt2") if (sec, sc, v) in agg)
        x1 = sum(agg[(sec, sc, v)]["X1"] for v in ("eq2", "gt2") if (sec, sc, v) in agg)
        x2 = sum(agg[(sec, sc, v)]["X2"] for v in ("eq2", "gt2") if (sec, sc, v) in agg)
        print(f"{sec} ge2 {sc}: N={n} uncapped {lu} ({100*lu/n:.4f}%) capped {lc} ({100*lc/n:.4f}%) | legal={x1} ({100*x1/n:.1f}%) capped-among-legal {x2}/{x1} ({100*x2/max(x1,1):.4f}%)")
        agg[(sec, sc, "ge2")] = {"N": n, "LU": lu, "LC": lc, "X1": x1, "X2": x2}
        if sec == "pair" and sc == "excl":
            pass
for sec in ("pair", "lot"):
    for ver in ("eq2", "ge2"):
        o = agg.get((sec, "oliivka", ver)); e = agg.get((sec, "excl", ver))
        if not o or not e:
            continue
        for f in ("LU", "LC"):
            ro = o[f] / o["N"]; re_ = e[f] / e["N"]; lo, hi = ci(o[f], o["N"])
            print(f"ratio {sec} {ver} {f}: oliivka {o[f]}/{o['N']} vs national {e[f]}/{e['N']} ({100*re_:.4f}%) -> {ro/re_ if re_ else float('nan'):.1f}x (CI {lo/re_:.1f}-{hi/re_:.1f}x)")
print("\nregion rows (lot ge2):")
for r in rows:
    if r["SEC"] == "lot_region" and r["A"] and ("ЖИТОМИР" in str(r["A"]).upper() or "ZHYT" in str(r["A"]).upper()):
        print("  ", r["A"], r["B"], r["N"], r["LU"], r["LC"], f"capped {100*r['LC']/r['N']:.3f}% uncapped {100*r['LU']/r['N']:.3f}%")
print("year rows (lot ge2, excl oliivka):")
for r in sorted((r for r in rows if r["SEC"] == "lot_year" and r["B"] == "excl"), key=lambda r: str(r["A"])):
    print("  ", r["A"], r["N"], r["LU"], r["LC"], f"capped {100*r['LC']/r['N']:.3f}%")
for r in rows:
    if r["SEC"] == "rank":
        print("rank:", r)
print("\nGOLD Oliivka 2018-2025 (latest version per TENDER_ID):", raw)
tot = {"comp": [0, 0.0], "noncomp": [0, 0.0]}; tot_nc = {"comp": [0, 0.0], "noncomp": [0, 0.0]}
for r in gold:
    tot[r["CLS"]][0] += r["N"]; tot[r["CLS"]][1] += float(r["V"] or 0)
    if r["STATUS"] not in ("cancelled", "unsuccessful"):
        tot_nc[r["CLS"]][0] += r["N"]; tot_nc[r["CLS"]][1] += float(r["V"] or 0)
    print("  ", r["CLS"], r["M"], r["STATUS"], r["N"], round(float(r["V"] or 0)))
for lab, t in (("all statuses", tot), ("excl cancelled/unsuccessful", tot_nc)):
    n = t["comp"][0] + t["noncomp"][0]; v = t["comp"][1] + t["noncomp"][1]
    print(f"{lab}: noncomp {t['noncomp'][0]}/{n} = {100*t['noncomp'][0]/n:.1f}% of procedures; value noncomp {t['noncomp'][1]/1e6:.1f}M / comp {t['comp'][1]/1e6:.1f}M = {100*t['noncomp'][1]/v:.1f}% of declared value")
print("procurer names:", {r["NM"] for r in gold})
