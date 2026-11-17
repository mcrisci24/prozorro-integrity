"""Skeptic re-run of the channel reproduction (A5 at Peter's 200k threshold, A3 EDR concentration,
DASU corruptionAwarded by method and buyer cluster). Read-only, aggregates only."""
import os, re, sys, time, json
import pandas as pd
import snowflake.connector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
GOLD = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
DA = "('reporting','negotiation','negotiation.quick')"

b = pd.read_csv("C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv",
                dtype={"buyer_id": str, "edrpou": str})
bu = b.groupby("buyer_id").favoured.max().reset_index()
fp = b[b.favoured][["buyer_id", "edrpou"]]
assert all(re.fullmatch(r"\d{8}", x) for x in bu.buyer_id) and all(re.fullmatch(r"\d{8,10}", x) for x in fp.edrpou)
TB = ",".join(f"('{r.buyer_id}',{int(r.favoured)})" for r in bu.itertuples())
FP = ",".join(f"('{r.buyer_id}','{r.edrpou}')" for r in fp.itertuples())

BASE = f"""tb (buyer_id, fav) AS (SELECT * FROM VALUES {TB}),
fp (buyer_id, edrpou) AS (SELECT * FROM VALUES {FP}),
lots AS (SELECT tid, lot_id, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(winner) AS winner,
                ANY_VALUE(method) AS method, MIN(event_date) AS ev
         FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL GROUP BY 1, 2),
blots AS (SELECT buyer_id, COUNT(*) AS nlots FROM lots GROUP BY 1)"""

GOLDG = f"""g AS (SELECT procurer_edrpou AS b, winning_supplier_edrpou AS s,
             IFF(procurement_method_type IN {DA}, 1, 0) AS da,
             IFF(value_amount >= 200000, 1, 0) AS big
      FROM {GOLD}
      WHERE status = 'complete' AND value_currency = 'UAH' AND winning_supplier_edrpou IS NOT NULL
        AND date_created >= '2020-01-01' AND date_created < '2026-04-18'),
gp AS (SELECT b, s, COUNT(*) AS n, SUM(da) AS nda, SUM(big) AS n2, SUM(da * big) AS nda2 FROM g GROUP BY 1, 2),
gs AS (SELECT s, SUM(n) AS n, SUM(nda) AS nda, SUM(n2) AS n2, SUM(nda2) AS nda2 FROM gp GROUP BY 1),
gb AS (SELECT b, SUM(n) AS n, SUM(nda) AS nda, SUM(n2) AS n2, SUM(nda2) AS nda2 FROM gp GROUP BY 1)"""

Q = {}
# 1. GOLD version check on the exact filtered set used for A5
Q["k1_gold_dupes"] = f"""SELECT COUNT(*) AS rows_, COUNT(DISTINCT tender_id) AS tenders, COUNT(DISTINCT tender_hash_id) AS hashes,
  COUNT_IF(procurement_method_type IN {DA}) AS da_rows, COUNT_IF(value_amount >= 200000) AS rows_200k,
  COUNT_IF(procurement_method_type IN {DA} AND value_amount >= 200000) AS da_200k
FROM {GOLD} WHERE status = 'complete' AND value_currency = 'UAH' AND winning_supplier_edrpou IS NOT NULL
  AND date_created >= '2020-01-01' AND date_created < '2026-04-18'"""

# 2a. A5 at Peter's >=200k threshold, buyer level, by fav x competitive-size band (per-buyer mean shares)
Q["k2a_a5_buyer200k"] = f"""WITH {BASE}, {GOLDG}
SELECT tb.fav, CASE WHEN bl.nlots < 100 THEN '1_30-99' WHEN bl.nlots < 300 THEN '2_100-299' ELSE '3_300+' END AS sizeb,
  COUNT(*) AS buyers, SUM(gb.n2) AS n2, SUM(gb.nda2) AS nda2,
  AVG(gb.nda2 / NULLIF(gb.n2, 0)) AS mean_sh2, STDDEV_SAMP(gb.nda2 / NULLIF(gb.n2, 0)) AS sd_sh2, COUNT(gb.nda2 / NULLIF(gb.n2, 0)) AS nb2,
  AVG(gb.nda / gb.n) AS mean_sh_all
FROM tb JOIN blots bl ON bl.buyer_id = tb.buyer_id AND bl.nlots >= 30 JOIN gb ON gb.b = tb.buyer_id
GROUP BY 1, 2"""

# 2b. A5 pair level >=200k: favoured vs comparable non-favoured pairs (same rule as q3b)
Q["k2b_a5_pair200k"] = f"""WITH {BASE}, {GOLDG},
bs AS (SELECT buyer_id, edrpou, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins FROM {LB}
       WHERE n_bidders >= 2 AND winner IS NOT NULL AND buyer_id IS NOT NULL GROUP BY 1, 2),
tot AS (SELECT edrpou, SUM(bids) AS bids_all FROM bs GROUP BY 1),
pr AS (SELECT bs.buyer_id, bs.edrpou, IFF(fp.edrpou IS NOT NULL, 1, 0) AS fav
       FROM bs JOIN tot ON tot.edrpou = bs.edrpou JOIN tb ON tb.buyer_id = bs.buyer_id
       JOIN blots bl ON bl.buyer_id = bs.buyer_id AND bl.nlots >= 30
       LEFT JOIN fp ON fp.buyer_id = bs.buyer_id AND fp.edrpou = bs.edrpou
       WHERE bs.bids >= 10 AND tot.bids_all - bs.bids >= 10 AND bs.wins >= 5),
x AS (SELECT pr.fav, COALESCE(gp.n2, 0) AS h2, COALESCE(gp.nda2, 0) AS hda2,
             COALESCE(gs.n2, 0) - COALESCE(gp.n2, 0) AS e2, COALESCE(gs.nda2, 0) - COALESCE(gp.nda2, 0) AS eda2,
             gb.nda2 AS bda2, gb.n2 - gb.nda2 AS bcomp2
      FROM pr LEFT JOIN gp ON gp.b = pr.buyer_id AND gp.s = pr.edrpou LEFT JOIN gs ON gs.s = pr.edrpou
      LEFT JOIN gb ON gb.b = pr.buyer_id)
SELECT fav, COUNT(*) AS pairs, COUNT_IF(h2 > 0 AND e2 > 0) AS both2,
  AVG(IFF(h2 > 0 AND e2 > 0, hda2 / h2, NULL)) AS sh_here, AVG(IFF(h2 > 0 AND e2 > 0, eda2 / e2, NULL)) AS sh_else,
  AVG(IFF(h2 > 0 AND e2 > 0, hda2 / h2 - eda2 / e2, NULL)) AS diff, STDDEV_SAMP(IFF(h2 > 0 AND e2 > 0, hda2 / h2 - eda2 / e2, NULL)) AS sd_diff,
  COUNT_IF(h2 > 0 AND e2 > 0 AND hda2 / h2 > eda2 / e2) AS here_higher, COUNT_IF(h2 > 0 AND e2 > 0 AND hda2 / h2 < eda2 / e2) AS here_lower,
  COUNT_IF(hda2 > 0) AS pairs_any_da200_here, COUNT_IF(h2 > 0) AS pairs_any200_here,
  AVG(IFF(bda2 > 0, hda2 / bda2, NULL)) AS mean_share_of_buyer_da200, STDDEV_SAMP(IFF(bda2 > 0, hda2 / bda2, NULL)) AS sd_share_da,
  COUNT(IFF(bda2 > 0, 1, NULL)) AS n_share_da,
  AVG(IFF(bcomp2 > 0, (h2 - hda2) / bcomp2, NULL)) AS mean_share_of_buyer_comp200,
  MEDIAN(IFF(bda2 > 0, hda2 / bda2, NULL)) AS med_share_da, MEDIAN(IFF(bcomp2 > 0, (h2 - hda2) / bcomp2, NULL)) AS med_share_comp
FROM x GROUP BY 1"""

# 3. A3 EDR-only on favoured wins: concentration by pair, tender, day
Q["k3_a3_edr_g1"] = f"""WITH {BASE},
own AS (SELECT DISTINCT edrpou, REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), '[^А-ЯІЇЄҐA-Z]', '') AS k
        FROM {OWN} WHERE party_norm IS NOT NULL),
own_ok AS (SELECT k, COUNT(DISTINCT edrpou) AS nf FROM own WHERE LENGTH(k) >= 12 GROUP BY k HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 10),
g1 AS (SELECT l.* FROM lots l JOIN fp ON fp.buyer_id = l.buyer_id AND fp.edrpou = l.winner
       JOIN blots bl ON bl.buyer_id = l.buyer_id AND bl.nlots >= 30),
lk AS (SELECT DISTINCT g1.tid, g1.lot_id, g1.buyer_id, g1.winner, r.edrpou AS rival, TO_DATE(g1.ev) AS d, a.k, ok.nf
       FROM g1 JOIN {LB} r ON r.tid = g1.tid AND r.lot_id = g1.lot_id AND r.edrpou <> g1.winner
       JOIN own a ON a.edrpou = g1.winner JOIN own_ok ok ON ok.k = a.k
       JOIN own c ON c.edrpou = r.edrpou AND c.k = a.k)
SELECT 'TOTAL' AS buyer_id, NULL AS winner, (SELECT COUNT(*) FROM g1) AS g1_lots, (SELECT COUNT(DISTINCT tid) FROM g1) AS g1_tenders,
       COUNT(DISTINCT tid || lot_id) AS linked_lots, COUNT(DISTINCT tid) AS linked_tenders, COUNT(DISTINCT d) AS days,
       COUNT(DISTINCT k) AS keys, MAX(nf) AS max_nf, MIN(LENGTH(k)) AS min_keylen
FROM lk
UNION ALL
SELECT buyer_id, winner, NULL, NULL, COUNT(DISTINCT tid || lot_id), COUNT(DISTINCT tid), COUNT(DISTINCT d),
       COUNT(DISTINCT k), MAX(nf), MIN(LENGTH(k))
FROM lk GROUP BY 1, 2"""

# 4. DASU corruptionAwarded by tender group x method group, and per-buyer clusters for G1/G2
MCTE = f"""tl AS (SELECT l.tid, ANY_VALUE(l.buyer_id) AS buyer_id, MAX(IFF(fp.edrpou IS NOT NULL, 1, 0)) AS fav_win,
              ANY_VALUE(tb.fav) AS fav, MAX(bl.nlots) AS nlots, ANY_VALUE(l.method) AS method, MIN(l.ev) AS ev
       FROM lots l JOIN blots bl ON bl.buyer_id = l.buyer_id LEFT JOIN tb ON tb.buyer_id = l.buyer_id
       LEFT JOIN fp ON fp.buyer_id = l.buyer_id AND fp.edrpou = l.winner GROUP BY 1),
tg AS (SELECT tid, buyer_id,
              CASE WHEN fav = 1 AND fav_win = 1 THEN 'G1' WHEN fav = 1 THEN 'G2'
                   WHEN fav = 0 AND nlots >= 30 THEN 'G3' ELSE 'X' END AS grp,
              CASE WHEN method IN ('aboveThreshold','aboveThresholdUA','aboveThresholdEU') THEN 'open_above'
                   WHEN method = 'belowThreshold' THEN 'below' WHEN method = 'priceQuotation' THEN 'pq' ELSE 'other' END AS mg,
              CASE WHEN ev < '2022-02-24' THEN 'p1' WHEN ev < '2022-10-19' THEN 'p2' ELSE 'p3' END AS period
       FROM tl),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS ca,
             MAX(IFF(ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS rj
      FROM {MON} GROUP BY 1)"""
Q["k4a_dasu_method"] = f"""WITH {BASE}, {MCTE}
SELECT grp, mg, period, COUNT(*) AS tenders, COUNT(m.tid) AS audited, SUM(m.coded) AS coded,
       SUM(m.coded * m.ca) AS ca, SUM(m.coded * m.rj) AS rj
FROM tg LEFT JOIN m ON m.tid = tg.tid WHERE grp <> 'X' GROUP BY 1, 2, 3"""
Q["k4b_dasu_buyer"] = f"""WITH {BASE}, {MCTE}
SELECT grp, buyer_id, COUNT(*) AS tenders, COUNT(m.tid) AS audited, SUM(m.coded) AS coded, SUM(m.coded * m.ca) AS ca
FROM tg JOIN m ON m.tid = tg.tid WHERE grp IN ('G1', 'G2') GROUP BY 1, 2 HAVING SUM(m.coded) > 0"""

LOG = []
if __name__ == "__main__":
    only = sys.argv[1:] or list(Q)
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    try:
        for name in only:
            t0 = time.perf_counter()
            cur.execute(Q[name])
            rows = cur.fetchmany(2001)
            dt = time.perf_counter() - t0
            cols = [c[0].lower() for c in cur.description]
            LOG.append({"query": name, "qid": cur.sfqid, "sec": round(dt, 1), "rows": len(rows)})
            print(f"[{name}] qid={cur.sfqid} {dt:.1f}s rows={len(rows)}", flush=True)
            if len(rows) > 2000:
                raise SystemExit(f"{name}: over cap")
            pd.DataFrame(rows, columns=cols).to_csv(os.path.join(OUT, f"{name}.csv"), index=False)
    finally:
        conn.close()
        with open(os.path.join(OUT, "querylog.jsonl"), "a", encoding="utf-8") as f:
            for r in LOG:
                f.write(json.dumps(r) + "\n")
