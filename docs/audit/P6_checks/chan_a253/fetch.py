"""Peter's channel claim (A2 / A3 / A5 + DASU). Read-only, aggregates only. Writes out/*.csv."""
import os, re, sys
import pandas as pd
from common import connect, q, LOG

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
SP = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
GOLD = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
DA = "('reporting','negotiation','negotiation.quick')"

b = pd.read_csv("C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv",
                dtype={"buyer_id": str, "edrpou": str})


def cls(name):
    n = str(name).lower()
    if re.search(r"(управлін|відділ|департамент|комітет|сектор).{0,40}освіт", n): return "edu_admin"
    if re.search(r"школ|ліце|гімназ|дошкільн|садок|ясла|навчально-вихов|загальної середньої|ззсо|здо|коледж|професійн|училищ", n): return "school"
    if re.search(r"лікарн|медичн|охорони здоров|поліклін|амбулатор|санатор|центр первинн|клінік|госпітал", n): return "health"
    if re.search(r"військов|в/ч|частина|збройних сил|національної гвардії|прикордонн|міністерство оборони", n): return "military"
    if (re.search(r"(сільськ|селищн|міськ)\w* рад|районн\w* (державн\w* )?адміністрац|обласн\w* (державн\w* )?адміністрац|військов\w* адміністрац", n)
            and not re.search(r"підприєм|управлін|відділ|департамент", n)): return "council"
    if re.search(r"підприєм|товариств|\bкп\b|\bтов\b|\bат\b|\bпат\b", n): return "enterprise"
    return "other"


bu = (b.groupby("buyer_id").agg(fav=("favoured", "max"), name=("buyer_name", "first")).reset_index())
bu["cls"] = bu["name"].map(cls)
bu.to_csv(os.path.join(OUT, "buyers_cls.csv"), index=False)
print("buyer classes:", bu.groupby(["cls", "fav"]).size().unstack(fill_value=0).to_dict())
TB = ",".join(f"('{r.buyer_id}',{int(r.fav)},'{r.cls}')" for r in bu.itertuples())
fp = b[b.favoured]
FP = ",".join(f"('{r.buyer_id}','{r.edrpou}')" for r in fp.itertuples())
assert all(re.fullmatch(r"\d{8,10}", x) for x in fp.edrpou) and all(re.fullmatch(r"\d{8}", x) for x in bu.buyer_id)

BASE = f"""
tb (buyer_id, fav, cls) AS (SELECT * FROM VALUES {TB}),
fp (buyer_id, edrpou) AS (SELECT * FROM VALUES {FP}),
fs AS (SELECT DISTINCT edrpou FROM fp),
lots AS (SELECT tid, lot_id, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(winner) AS winner,
                ANY_VALUE(method) AS method, MAX(n_bidders) AS nb, COUNT(*) AS nrows,
                COUNT(amount) AS npriced, MIN(amount) AS min_amt,
                MAX(IFF(edrpou = winner, amount, NULL)) AS win_amt,
                COUNT_IF(edrpou = winner) AS win_in, MIN(event_date) AS ev
         FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL
         GROUP BY 1, 2),
blots AS (SELECT buyer_id, COUNT(*) AS nlots FROM lots GROUP BY 1),
lc AS (SELECT l.*, bl.nlots,
              CASE WHEN tb.buyer_id IS NULL THEN 'untested' WHEN tb.fav = 1 THEN 'favbuyer' ELSE 'nonfav' END AS bclass,
              COALESCE(tb.cls, 'na') AS cls,
              CASE WHEN fp.edrpou IS NOT NULL THEN 'fav_here' WHEN fs.edrpou IS NOT NULL THEN 'favsupp_other'
                   ELSE 'other' END AS wclass,
              IFF(l.npriced = l.nb AND l.nrows = l.nb AND l.win_in = 1, 1, 0) AS priced,
              IFF(l.win_amt > l.min_amt + 0.01, 1, 0) AS cheap_lost,
              CASE WHEN l.method IN ('aboveThreshold','aboveThresholdUA','aboveThresholdEU') THEN 'open_above'
                   WHEN l.method = 'belowThreshold' THEN 'below' WHEN l.method = 'priceQuotation' THEN 'pq'
                   ELSE 'other' END AS mg,
              CASE WHEN l.ev < '2022-02-24' THEN '1_prewar' WHEN l.ev < '2022-10-19' THEN '2_war_pre1178'
                   ELSE '3_post1178' END AS period
       FROM lots l JOIN blots bl ON bl.buyer_id = l.buyer_id
       LEFT JOIN tb ON tb.buyer_id = l.buyer_id
       LEFT JOIN fp ON fp.buyer_id = l.buyer_id AND fp.edrpou = l.winner
       LEFT JOIN fs ON fs.edrpou = l.winner)"""

LINKS = f""",
own AS (SELECT DISTINCT edrpou, REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), '[^А-ЯІЇЄҐA-Z]', '') AS k
        FROM {OWN} WHERE party_norm IS NOT NULL),
own_ok AS (SELECT k FROM own WHERE LENGTH(k) >= 12 GROUP BY k HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 10),
l_own AS (SELECT DISTINCT a.edrpou AS f, b.edrpou AS s FROM own a JOIN own b ON b.k = a.k AND b.edrpou <> a.edrpou
          WHERE a.k IN (SELECT k FROM own_ok)),
con AS (SELECT DISTINCT edrpou, phone9 AS v FROM {CON} WHERE phone9 IS NOT NULL
        UNION SELECT DISTINCT edrpou, LOWER(email) FROM {CON} WHERE email IS NOT NULL),
con_ok AS (SELECT v FROM con GROUP BY 1 HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 5),
l_con AS (SELECT DISTINCT a.edrpou AS f, b.edrpou AS s FROM con a JOIN con b ON b.v = a.v AND b.edrpou <> a.edrpou
          WHERE a.v IN (SELECT v FROM con_ok)),
sp2 AS (SELECT firm_a AS f, firm_b AS s FROM {SP} UNION SELECT firm_b, firm_a FROM {SP}),
rv AS (SELECT r.tid, r.lot_id, MAX(IFF(o.f IS NOT NULL, 1, 0)) AS own_link,
              MAX(IFF(c.f IS NOT NULL, 1, 0)) AS con_link, MAX(IFF(p.f IS NOT NULL, 1, 0)) AS strict_link
       FROM {LB} r JOIN lots l ON l.tid = r.tid AND l.lot_id = r.lot_id AND r.edrpou <> l.winner
       LEFT JOIN l_own o ON o.f = l.winner AND o.s = r.edrpou
       LEFT JOIN l_con c ON c.f = l.winner AND c.s = r.edrpou
       LEFT JOIN sp2 p ON p.f = l.winner AND p.s = r.edrpou
       WHERE r.n_bidders >= 2
       GROUP BY 1, 2),
lcr AS (SELECT lc.*, COALESCE(rv.own_link, 0) AS own_link, COALESCE(rv.con_link, 0) AS con_link,
               COALESCE(rv.strict_link, 0) AS strict_link,
               GREATEST(COALESCE(rv.own_link, 0), COALESCE(rv.con_link, 0)) AS any_link
        FROM lc LEFT JOIN rv ON rv.tid = lc.tid AND rv.lot_id = lc.lot_id)"""

GOLDCTE = f""",
g AS (SELECT procurer_edrpou AS b, winning_supplier_edrpou AS s,
             IFF(procurement_method_type IN {DA}, 1, 0) AS da,
             COALESCE(NULLIF(total_contract_amount, 0), winning_award_amount, 0) AS m
      FROM {GOLD}
      WHERE status = 'complete' AND value_currency = 'UAH' AND winning_supplier_edrpou IS NOT NULL
        AND date_created >= '2020-01-01' AND date_created < '2026-04-18'),
gp AS (SELECT b, s, COUNT(*) AS n, SUM(da) AS nda, SUM(m) AS m, SUM(da * m) AS mda FROM g GROUP BY 1, 2),
gs AS (SELECT s, SUM(n) AS n, SUM(nda) AS nda, SUM(m) AS m, SUM(mda) AS mda FROM gp GROUP BY 1),
gb AS (SELECT b, SUM(n) AS n, SUM(nda) AS nda, SUM(m) AS m, SUM(mda) AS mda FROM gp GROUP BY 1)"""

QUERIES = {}
QUERIES["q0_lots_diag"] = f"""WITH {BASE}
SELECT COUNT(*) AS lots, COUNT_IF(nrows = nb) AS rows_eq_nb, COUNT_IF(npriced = nb) AS priced_eq_nb,
       COUNT_IF(win_in = 1) AS winner_in_bids, SUM(priced) AS priced_ok,
       COUNT_IF(wclass = 'fav_here') AS fav_here_lots,
       COUNT(DISTINCT IFF(wclass = 'fav_here', buyer_id || '|' || winner, NULL)) AS fav_pairs_seen,
       COUNT(DISTINCT IFF(bclass = 'favbuyer', buyer_id, NULL)) AS favbuyers_seen,
       COUNT(DISTINCT IFF(bclass = 'nonfav', buyer_id, NULL)) AS nonfav_seen,
       COUNT(DISTINCT IFF(bclass = 'favbuyer' AND nlots >= 30, buyer_id, NULL)) AS favbuyers_30,
       COUNT(DISTINCT IFF(bclass = 'nonfav' AND nlots >= 30, buyer_id, NULL)) AS nonfav_30,
       MIN(ev) AS first_ev, MAX(ev) AS last_ev
FROM lc"""

QUERIES["q1_lot_crosstab"] = f"""WITH {BASE}{LINKS}
SELECT bclass, wclass, IFF(nlots >= 30, 1, 0) AS big, mg, period, COUNT(*) AS lots,
       SUM(priced) AS priced, SUM(priced * cheap_lost) AS cheap_lost,
       SUM(own_link) AS own_link, SUM(con_link) AS con_link, SUM(any_link) AS any_link,
       SUM(strict_link) AS strict_link
FROM lcr GROUP BY 1, 2, 3, 4, 5"""

QUERIES["q2_pairs"] = f"""WITH {BASE}{LINKS}{GOLDCTE},
w AS (SELECT fp.buyer_id, fp.edrpou,
             COUNT_IF(l.buyer_id = fp.buyer_id) AS w_here,
             SUM(IFF(l.buyer_id = fp.buyer_id, l.priced, 0)) AS p_here,
             SUM(IFF(l.buyer_id = fp.buyer_id, l.priced * l.cheap_lost, 0)) AS cl_here,
             SUM(IFF(l.buyer_id = fp.buyer_id, l.any_link, 0)) AS lk_here,
             SUM(IFF(l.buyer_id = fp.buyer_id, l.own_link, 0)) AS own_here,
             SUM(IFF(l.buyer_id = fp.buyer_id, l.con_link, 0)) AS con_here,
             COUNT_IF(l.buyer_id <> fp.buyer_id) AS w_else,
             SUM(IFF(l.buyer_id <> fp.buyer_id, l.priced, 0)) AS p_else,
             SUM(IFF(l.buyer_id <> fp.buyer_id, l.priced * l.cheap_lost, 0)) AS cl_else,
             SUM(IFF(l.buyer_id <> fp.buyer_id, l.any_link, 0)) AS lk_else
      FROM fp JOIN lcr l ON l.winner = fp.edrpou GROUP BY 1, 2),
bo AS (SELECT fp.buyer_id, fp.edrpou, COUNT(*) AS bo_lots, SUM(l.priced) AS bo_p,
              SUM(l.priced * l.cheap_lost) AS bo_cl, SUM(l.any_link) AS bo_lk
       FROM fp JOIN lcr l ON l.buyer_id = fp.buyer_id AND l.wclass <> 'fav_here' GROUP BY 1, 2),
sn AS (SELECT edrpou, ANY_VALUE(bidder_name) AS supplier_name FROM {LB}
       WHERE edrpou IN (SELECT edrpou FROM fs) GROUP BY 1)
SELECT fp.buyer_id AS pair_buyer, fp.edrpou AS pair_supplier, sn.supplier_name,
       w.w_here, w.p_here, w.cl_here, w.lk_here, w.own_here, w.con_here,
       w.w_else, w.p_else, w.cl_else, w.lk_else,
       bo.bo_lots, bo.bo_p, bo.bo_cl, bo.bo_lk,
       COALESCE(gp.n, 0) AS g_n_here, COALESCE(gp.nda, 0) AS g_nda_here, COALESCE(gp.m, 0) AS g_m_here,
       COALESCE(gp.mda, 0) AS g_mda_here,
       COALESCE(gs.n, 0) - COALESCE(gp.n, 0) AS g_n_else, COALESCE(gs.nda, 0) - COALESCE(gp.nda, 0) AS g_nda_else,
       COALESCE(gs.m, 0) - COALESCE(gp.m, 0) AS g_m_else, COALESCE(gs.mda, 0) - COALESCE(gp.mda, 0) AS g_mda_else
FROM fp LEFT JOIN w ON w.buyer_id = fp.buyer_id AND w.edrpou = fp.edrpou
LEFT JOIN bo ON bo.buyer_id = fp.buyer_id AND bo.edrpou = fp.edrpou
LEFT JOIN sn ON sn.edrpou = fp.edrpou
LEFT JOIN gp ON gp.b = fp.buyer_id AND gp.s = fp.edrpou
LEFT JOIN gs ON gs.s = fp.edrpou"""

QUERIES["q3_buyer_da"] = f"""WITH {BASE}{GOLDCTE}
SELECT tb.fav, tb.cls,
       CASE WHEN bl.nlots < 100 THEN '1_30-99' WHEN bl.nlots < 300 THEN '2_100-299' ELSE '3_300+' END AS sizeb,
       COUNT(*) AS buyers, SUM(gb.n) AS n, SUM(gb.nda) AS nda, SUM(gb.m) AS m, SUM(gb.mda) AS mda,
       AVG(gb.nda / gb.n) AS mean_sh_n, STDDEV_SAMP(gb.nda / gb.n) AS sd_sh_n, MEDIAN(gb.nda / gb.n) AS med_sh_n,
       AVG(gb.mda / NULLIF(gb.m, 0)) AS mean_sh_m, STDDEV_SAMP(gb.mda / NULLIF(gb.m, 0)) AS sd_sh_m,
       MEDIAN(gb.mda / NULLIF(gb.m, 0)) AS med_sh_m, COUNT(gb.mda / NULLIF(gb.m, 0)) AS n_m
FROM tb JOIN blots bl ON bl.buyer_id = tb.buyer_id AND bl.nlots >= 30
JOIN gb ON gb.b = tb.buyer_id
GROUP BY 1, 2, 3"""

QUERIES["q3b_pair_da"] = f"""WITH {BASE}{GOLDCTE},
bs AS (SELECT buyer_id, edrpou, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins FROM {LB}
       WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL GROUP BY 1, 2),
tot AS (SELECT edrpou, SUM(bids) AS bids_all FROM bs GROUP BY 1),
pr AS (SELECT bs.buyer_id, bs.edrpou, IFF(fp.edrpou IS NOT NULL, 1, 0) AS fav
       FROM bs JOIN tot ON tot.edrpou = bs.edrpou
       JOIN tb ON tb.buyer_id = bs.buyer_id JOIN blots bl ON bl.buyer_id = bs.buyer_id AND bl.nlots >= 30
       LEFT JOIN fp ON fp.buyer_id = bs.buyer_id AND fp.edrpou = bs.edrpou
       WHERE bs.bids >= 10 AND tot.bids_all - bs.bids >= 10 AND bs.wins >= 5),
x AS (SELECT pr.fav, COALESCE(gp.n, 0) AS nh, COALESCE(gp.nda, 0) AS ndah, COALESCE(gp.m, 0) AS mh,
             COALESCE(gp.mda, 0) AS mdah, COALESCE(gs.n, 0) - COALESCE(gp.n, 0) AS ne,
             COALESCE(gs.nda, 0) - COALESCE(gp.nda, 0) AS ndae, COALESCE(gs.m, 0) - COALESCE(gp.m, 0) AS me,
             COALESCE(gs.mda, 0) - COALESCE(gp.mda, 0) AS mdae
      FROM pr LEFT JOIN gp ON gp.b = pr.buyer_id AND gp.s = pr.edrpou LEFT JOIN gs ON gs.s = pr.edrpou)
SELECT fav, COUNT(*) AS pairs, COUNT_IF(nh > 0 AND ne > 0) AS pairs_both,
       SUM(nh) AS nh, SUM(ndah) AS ndah, SUM(mh) AS mh, SUM(mdah) AS mdah,
       SUM(ne) AS ne, SUM(ndae) AS ndae, SUM(me) AS me, SUM(mdae) AS mdae,
       AVG(IFF(nh > 0 AND ne > 0, ndah / nh, NULL)) AS mean_sh_here,
       AVG(IFF(nh > 0 AND ne > 0, ndae / ne, NULL)) AS mean_sh_else,
       AVG(IFF(nh > 0 AND ne > 0, ndah / nh - ndae / ne, NULL)) AS mean_diff,
       STDDEV_SAMP(IFF(nh > 0 AND ne > 0, ndah / nh - ndae / ne, NULL)) AS sd_diff,
       COUNT_IF(nh > 0 AND ne > 0 AND ndah / nh > ndae / ne) AS n_here_higher,
       COUNT_IF(nh > 0 AND ne > 0 AND ndah / nh < ndae / ne) AS n_here_lower,
       AVG(IFF(mh > 0 AND me > 0, mdah / mh - mdae / me, NULL)) AS mean_diff_m,
       STDDEV_SAMP(IFF(mh > 0 AND me > 0, mdah / mh - mdae / me, NULL)) AS sd_diff_m,
       COUNT_IF(mh > 0 AND me > 0) AS pairs_both_m
FROM x GROUP BY 1"""

MCTE = f""",
tl AS (SELECT tid, MAX(IFF(wclass = 'fav_here', 1, 0)) AS fav_win, ANY_VALUE(bclass) AS bclass,
              MAX(IFF(nlots >= 30, 1, 0)) AS big, MAX(priced * cheap_lost) AS any_cl, MAX(priced) AS any_priced
       FROM lc GROUP BY 1),
tg AS (SELECT tid, any_cl, any_priced,
              CASE WHEN bclass = 'favbuyer' AND fav_win = 1 THEN '1_favwin_at_favbuyer'
                   WHEN bclass = 'favbuyer' THEN '2_other_at_favbuyer'
                   WHEN bclass = 'nonfav' AND big = 1 THEN '3_nonfav_buyer_30plus'
                   WHEN bclass = 'nonfav' THEN '4_nonfav_buyer_lt30' ELSE '5_untested_buyer' END AS grp
       FROM tl),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(RAW_DATA:conclusion IS NOT NULL, 1, 0)) AS concl,
             MAX(IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS viol,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS ca,
             MAX(IFF(ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS rj
      FROM {MON} GROUP BY 1)"""

QUERIES["q4_dasu"] = f"""WITH {BASE}{MCTE}
SELECT tg.grp, COUNT(*) AS tenders, COUNT(m.tid) AS audited, SUM(m.concl) AS concl, SUM(m.viol) AS viol,
       SUM(m.coded) AS coded, SUM(m.coded * m.ca) AS ca, SUM(m.coded * m.rj) AS rj,
       SUM(m.coded * m.ca * m.rj) AS ca_and_rj, SUM(IFF(m.coded = 1 AND m.ca = 0 AND m.rj = 0, 1, 0)) AS other_only,
       SUM(IFF(m.coded = 1 AND tg.any_priced = 1, 1, 0)) AS coded_priced,
       SUM(IFF(m.coded = 1 AND tg.any_priced = 1 AND m.rj = 1, 1, 0)) AS rj_priced,
       SUM(IFF(m.coded = 1 AND tg.any_priced = 1 AND m.rj = 1 AND tg.any_cl = 1, 1, 0)) AS rj_priced_cl
FROM tg LEFT JOIN m ON m.tid = tg.tid GROUP BY 1"""

QUERIES["q4b_codes"] = f"""WITH {BASE}{MCTE},
codes AS (SELECT DISTINCT RAW_DATA:tender_id::STRING AS tid, f.value::STRING AS code
          FROM {MON}, LATERAL FLATTEN(input => RAW_DATA:conclusion:violationType) f)
SELECT tg.grp, c.code, COUNT(DISTINCT tg.tid) AS tenders
FROM tg JOIN codes c ON c.tid = tg.tid GROUP BY 1, 2"""

OE = f""",
reg AS (SELECT tid, lot_id, ANY_VALUE(buyer_region) AS region FROM {LB} WHERE n_bidders >= 2 GROUP BY 1, 2),
lr AS (SELECT lcr.*, reg.region FROM lcr JOIN reg ON reg.tid = lcr.tid AND reg.lot_id = lcr.lot_id),
base2 AS (SELECT mg, period, SUM(priced) AS p, SUM(priced * cheap_lost) AS cl FROM lr
          WHERE bclass = 'nonfav' AND nlots >= 30 GROUP BY 1, 2),
base3 AS (SELECT mg, period, region, COUNT(*) AS n, SUM(any_link) AS lk, SUM(own_link) AS ow FROM lr
          WHERE bclass = 'nonfav' AND nlots >= 30 GROUP BY 1, 2, 3),
lx AS (SELECT lr.*, b2.cl / NULLIF(b2.p, 0) AS r_cl, b3.lk / NULLIF(b3.n, 0) AS r_lk, b3.ow / NULLIF(b3.n, 0) AS r_ow
       FROM lr LEFT JOIN base2 b2 ON b2.mg = lr.mg AND b2.period = lr.period
       LEFT JOIN base3 b3 ON b3.mg = lr.mg AND b3.period = lr.period AND b3.region IS NOT DISTINCT FROM lr.region)"""
OESEL = """SUM(priced) AS p, SUM(priced * cheap_lost) AS cl, SUM(priced * COALESCE(r_cl, 0)) AS e_cl,
       SUM(IFF(mg = 'below', priced, 0)) AS p_b, SUM(IFF(mg = 'below', priced * cheap_lost, 0)) AS cl_b,
       SUM(IFF(mg = 'below', priced * COALESCE(r_cl, 0), 0)) AS e_b,
       SUM(IFF(mg = 'open_above', priced, 0)) AS p_o, SUM(IFF(mg = 'open_above', priced * cheap_lost, 0)) AS cl_o,
       SUM(IFF(mg = 'open_above', priced * COALESCE(r_cl, 0), 0)) AS e_o,
       COUNT(*) AS n, SUM(any_link) AS lk, SUM(COALESCE(r_lk, 0)) AS e_lk, SUM(own_link) AS ow, SUM(COALESCE(r_ow, 0)) AS e_ow"""
QUERIES["q6_oe_pairs"] = f"""WITH {BASE}{LINKS}{OE}
SELECT fp.buyer_id AS pair_buyer, fp.edrpou AS pair_supplier, {OESEL}
FROM fp JOIN lx ON lx.buyer_id = fp.buyer_id AND lx.winner = fp.edrpou GROUP BY 1, 2"""
QUERIES["q6b_oe_favbuyer_other"] = f"""WITH {BASE}{LINKS}{OE}
SELECT buyer_id, {OESEL}
FROM lx WHERE bclass = 'favbuyer' AND nlots >= 30 AND wclass <> 'fav_here' GROUP BY 1"""
QUERIES["q6c_oe_supplier_else"] = f"""WITH {BASE}{LINKS}{OE}
SELECT fp.buyer_id AS pair_buyer, fp.edrpou AS pair_supplier, {OESEL}
FROM fp JOIN lx ON lx.winner = fp.edrpou AND lx.buyer_id <> fp.buyer_id GROUP BY 1, 2"""

QUERIES["q7_tender_level"] = f"""WITH {BASE}{LINKS}
SELECT CASE WHEN bclass = 'favbuyer' AND wclass = 'fav_here' THEN 'G1' WHEN bclass = 'favbuyer' THEN 'G2'
            WHEN bclass = 'nonfav' THEN 'G3' ELSE 'untested' END AS grp,
       COUNT(DISTINCT tid) AS tenders, COUNT(DISTINCT IFF(any_link = 1, tid, NULL)) AS tenders_linked,
       COUNT(DISTINCT IFF(own_link = 1, tid, NULL)) AS tenders_own_linked,
       COUNT(DISTINCT IFF(priced = 1, tid, NULL)) AS tenders_priced,
       COUNT(DISTINCT IFF(priced = 1 AND cheap_lost = 1, tid, NULL)) AS tenders_cheap_lost
FROM lcr WHERE nlots >= 30 GROUP BY 1"""

QUERIES["q5_favbuyer_totals"] = f"""WITH {BASE}{GOLDCTE}
SELECT tb.buyer_id, bl.nlots, gb.n, gb.nda, gb.m, gb.mda
FROM tb JOIN blots bl ON bl.buyer_id = tb.buyer_id JOIN gb ON gb.b = tb.buyer_id
WHERE tb.fav = 1"""

if __name__ == "__main__":
    only = sys.argv[1:] or list(QUERIES)
    conn, cur = connect()
    try:
        for name in only:
            df = q(cur, name, QUERIES[name])
            df.to_csv(os.path.join(OUT, f"{name}.csv"), index=False)
            if len(df) <= 12:
                print(df.T.to_string() if len(df) == 1 else df.to_string())
    finally:
        conn.close()
        log = pd.DataFrame(LOG, columns=["query", "query_id", "seconds", "rows"])
        log.to_csv(os.path.join(OUT, f"querylog_{'_'.join(only)[:60]}.csv"), index=False)
        print(log.to_string(index=False))
