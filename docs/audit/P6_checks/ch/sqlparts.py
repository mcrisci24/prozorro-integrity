G = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
DIRECT = "('reporting','negotiation','negotiation.quick')"
KINDS = "('general','authority','special','social','central')"
REGION_KEY = """CASE WHEN PROCURER_REGION IS NULL OR REGEXP_LIKE(PROCURER_REGION, '^[0 ]*$') THEN NULL
      WHEN UPPER(PROCURER_REGION) LIKE '%КИЇВСЬК%' THEN 'КИЇВСЬКА'
      WHEN UPPER(PROCURER_REGION) LIKE '%КИЇВ%' THEN 'М.КИЇВ'
      ELSE LEFT(REGEXP_SUBSTR(UPPER(PROCURER_REGION), '[А-ЯІЇЄҐ]{4,}'), 6) END"""
# contract universe shared by the favoured-list build and the A5 test (GOLD is one row per TENDER_ID:
# 28,753,062 rows = 28,753,062 distinct TENDER_IDs, so the latest-version dedup is a no-op but kept)
UNIVERSE = f"""
SELECT TENDER_ID, TENDER_HASH_ID AS tid, PROCURER_EDRPOU AS buyer, WINNING_SUPPLIER_EDRPOU AS supplier,
       PROCURER_KIND AS kind, {REGION_KEY} AS rk, LEFT(STAT_PRIMARY_CPV_4DIGIT, 2) AS div,
       WINNING_AWARD_AMOUNT AS amt, DATE_CREATED AS dc, PROCUREMENT_METHOD_TYPE AS pmt,
       IFF(PROCUREMENT_METHOD_TYPE IN {DIRECT}, 1, 0) AS direct
FROM {G}
WHERE WINNING_SUPPLIER_EDRPOU IS NOT NULL AND LENGTH(WINNING_SUPPLIER_EDRPOU) >= 8
  AND WINNING_SUPPLIER_EDRPOU <> '88888888' AND NOT REGEXP_LIKE(WINNING_SUPPLIER_EDRPOU, '^0+$')
  AND NOT REGEXP_LIKE(COALESCE(PROCURER_EDRPOU, '0'), '^0+$')
  AND VALUE_CURRENCY = 'UAH' AND WINNING_AWARD_AMOUNT > 0 AND WINNING_AWARD_AMOUNT < 5e9
  AND DATE_CREATED >= '2017-01-01' AND DATE_CREATED < '2026-01-01'
  AND PROCURER_KIND IN {KINDS}
  AND COALESCE(STATUS, '') NOT IN ('cancelled', 'unsuccessful')
QUALIFY ROW_NUMBER() OVER (PARTITION BY TENDER_ID ORDER BY DATE_MODIFIED DESC NULLS LAST) = 1
"""
def fav_cells_sql(scope_filter: str, scope: str) -> str:
    """Approximation of Peter's favoured vendor: supplier share of a buyer's spend in a CPV division
    >= 5x its share among the buyer's regional peers (other buyers, same region and division);
    volume: buyer >= 10 awards in the division, supplier >= 3 of them, peers >= 30 awards from >= 3 buyers;
    significance: one-sided G-test of award counts vs leave-one-out peer count share, BH q < 0.05."""
    return f"""
u AS (SELECT * FROM ({UNIVERSE}) WHERE rk IS NOT NULL AND div IS NOT NULL {scope_filter}),
bds AS (SELECT buyer, rk, div, supplier, COUNT(*) k, SUM(amt) v FROM u GROUP BY 1,2,3,4),
bd AS (SELECT buyer, rk, div, SUM(k) n, SUM(v) vb FROM bds GROUP BY 1,2,3),
rds AS (SELECT rk, div, supplier, SUM(k) k_r, SUM(v) v_r FROM bds GROUP BY 1,2,3),
rd AS (SELECT rk, div, SUM(n) n_r, SUM(vb) v_r, COUNT(*) buyers_r FROM bd GROUP BY 1,2),
c AS (
  SELECT '{scope}' AS scope, s.buyer, s.rk, s.div, s.supplier, s.k, b.n, s.v, b.vb,
         s.v / b.vb AS share_b,
         (r.v_r - s.v) / NULLIF(t.v_r - b.vb, 0) AS peer_share,
         (r.k_r - s.k + 0.5) / (t.n_r - b.n + 1) AS p0
  FROM bds s JOIN bd b USING (buyer, rk, div) JOIN rds r USING (rk, div, supplier) JOIN rd t USING (rk, div)
  WHERE b.n >= 10 AND s.k >= 3 AND t.n_r - b.n >= 30 AND t.buyers_r - 1 >= 3 AND t.v_r - b.vb > 0
),
g AS (
  SELECT c.*, IFF(k > n * p0,
           2 * (k * LN(k / (n * p0)) + IFF(n - k > 0, (n - k) * LN((n - k) / (n * (1 - p0))), 0)), 0) AS gstat
  FROM c
),
z AS (SELECT g.*, SQRT(gstat) / SQRT(2) AS x, 1 / (1 + 0.5 * SQRT(gstat) / SQRT(2)) AS t FROM g),
p AS (
  SELECT z.*, IFF(gstat > 0, LN(0.5) + LN(t) - x * x - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418
            + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))), 0) AS lnp
  FROM z
),
bh AS (
  SELECT p.*, LN(COUNT(*) OVER ()) - LN(ROW_NUMBER() OVER (ORDER BY lnp ASC, buyer, div, supplier)) + lnp AS lnq_raw FROM p
),
fc AS (
  SELECT bh.*, MIN(lnq_raw) OVER (ORDER BY lnp DESC, buyer DESC, div DESC, supplier DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS lnq
  FROM bh
)"""
def fav_query(scope: str) -> str:
    filt = {"all": "", "comp": f"AND pmt NOT IN {DIRECT}", "half": "AND MOD(ABS(HASH(TENDER_ID)), 2) = 0"}[scope]
    return ("WITH " + fav_cells_sql(filt, scope) +
            """
SELECT scope, buyer, rk, div, supplier, k, n, v, vb, share_b, peer_share, p0, lnp, lnq,
       (share_b >= 5 * COALESCE(peer_share, 0) AND lnq < LN(0.05)) AS fav
FROM fc""")

import json as _json, pandas as _pd
CSV = "C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv"
def csv_values() -> str:
    b = _pd.read_csv(CSV, dtype={"buyer_id": str, "edrpou": str})
    f = b[(b.favoured == True) & b.buyer_id.str.fullmatch(r"\d{8,10}") & b.edrpou.str.fullmatch(r"\d{8,10}")]
    return ", ".join(f"('{x}', '{y}')" for x, y in zip(f.buyer_id, f.edrpou))
def favrel_cte() -> str:
    """(def, buyer, supplier) favoured relationships under five definitions."""
    qid = _json.load(open("fav_qids.json"))
    return f"""favrel AS (
  SELECT DISTINCT 'P5_all' AS d, buyer, supplier FROM TABLE(RESULT_SCAN('{qid['all']}')) WHERE fav
  UNION ALL SELECT DISTINCT 'P5_all_strict', buyer, supplier FROM TABLE(RESULT_SCAN('{qid['all']}')) WHERE fav AND share_b >= 0.25
  UNION ALL SELECT DISTINCT 'P5_comp', buyer, supplier FROM TABLE(RESULT_SCAN('{qid['comp']}')) WHERE fav
  UNION ALL SELECT DISTINCT 'P5_comp_strict', buyer, supplier FROM TABLE(RESULT_SCAN('{qid['comp']}')) WHERE fav AND share_b >= 0.25
  UNION ALL SELECT 'ours_2x', column1, column2 FROM VALUES {csv_values()}
),
defs AS (SELECT column1 AS d FROM VALUES ('P5_all'), ('P5_all_strict'), ('P5_comp'), ('P5_comp_strict'), ('ours_2x'))"""

def rel_cte() -> str:
    """(d, buyer, supplier, fav) for every TESTED relationship under each definition; fav=1 favoured, 0 tested-not-favoured."""
    qid = _json.load(open("fav_qids.json"))
    b = _pd.read_csv(CSV, dtype={"buyer_id": str, "edrpou": str})
    b = b[b.buyer_id.str.fullmatch(r"\d{8,10}") & b.edrpou.str.fullmatch(r"\d{8,10}")]
    vals = ", ".join(f"('{x}', '{y}', {int(f)})" for x, y, f in zip(b.buyer_id, b.edrpou, b.favoured))
    parts = []
    for d, sc, extra in (("P5_all", "all", ""), ("P5_all_strict", "all", " AND share_b >= 0.25"),
                         ("P5_comp", "comp", ""), ("P5_half", "half", "")):
        if sc in qid:
            parts.append(f"SELECT '{d}' AS d, buyer, supplier, MAX(IFF(fav{extra}, 1, 0)) AS fav FROM TABLE(RESULT_SCAN('{qid[sc]}')) GROUP BY 2, 3")
    parts.append(f"SELECT 'ours_2x', column1, column2, column3 FROM VALUES {vals}")
    return "rel AS (\n  " + "\n  UNION ALL ".join(parts) + "\n)"
