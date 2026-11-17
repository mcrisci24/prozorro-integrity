import pandas as pd, numpy as np
from chc import connect, q, dump_log
from sqlparts import UNIVERSE, rel_cte
UTIL = "('09','65','90','64')"
BASE = f"""WITH {rel_cte()},
defs AS (SELECT DISTINCT d FROM rel),
c AS (SELECT TENDER_ID, buyer, supplier, kind, div, direct, IFF(dc < '2022-02-24', 'prewar', 'war') AS period,
             IFF(div IN {UTIL}, 1, 0) AS util FROM ({UNIVERSE}) WHERE amt > 200000),
x AS (SELECT defs.d, c.*, CASE WHEN r.fav = 1 THEN 'fav' WHEN r.fav = 0 THEN 'ord_tested' ELSE 'untested' END AS grp
      FROM c CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = c.buyer AND r.supplier = c.supplier
      WHERE defs.d <> 'P5_half' OR MOD(ABS(HASH(c.TENDER_ID)), 2) = 1)"""
conn, cur = connect()
try:
    cells = q(cur, "A5 cells by group", BASE + """
      SELECT d, grp, util, period, kind, COUNT(*) n, SUM(direct) direct FROM x GROUP BY 1,2,3,4,5""", show=False)
    mh = q(cur, "A5 MH fav vs tested-ordinary", BASE + """,
      s AS (SELECT d, scheme, stratum, SUM(IFF(grp='fav',1,0)) n1, SUM(IFF(grp='ord_tested',1,0)) n0,
                   SUM(IFF(grp='fav',direct,0)) a, SUM(IFF(grp='ord_tested',direct,0)) c
            FROM (SELECT x.*, 'buyer' AS scheme, buyer AS stratum FROM x WHERE util = 0 AND grp <> 'untested'
                  UNION ALL SELECT x.*, 'buyer_div_period', buyer||'|'||div||'|'||period FROM x WHERE util = 0 AND grp <> 'untested') y
            GROUP BY 1,2,3)
      SELECT d, scheme, SUM(a * n0 / (n1 + n0)) num, SUM(c * n1 / (n1 + n0)) den,
             SUM(IFF(n1 > 0 AND n0 > 0, n1, 0)) n1_inf, SUM(IFF(n1 > 0 AND n0 > 0, n0, 0)) n0_inf, COUNT_IF(n1 > 0 AND n0 > 0) strata_inf
      FROM s GROUP BY 1,2 ORDER BY 1,2""", show=False)
finally:
    dump_log(); conn.close()
cells[["n", "direct"]] = cells[["n", "direct"]].apply(pd.to_numeric)
cells.to_csv("a5_cells_tested.csv", index=False)
def r(g, grp):
    t = g[g.grp.isin(grp)][["n", "direct"]].sum()
    return (t.direct / t.n if t.n else np.nan), int(t.n)
def line(lab, g):
    f, nf = r(g, ["fav"]); o, no = r(g, ["ord_tested"]); a, na = r(g, ["ord_tested", "untested"])
    print(f"  {lab:<30} fav {f:6.2%} (n={nf:>9,}) | tested-ord {o:6.2%} (n={no:>9,}) {f/o:5.2f}x | all-other {a:6.2%} (n={na:>9,}) {f/a:5.2f}x")
def mh_kind(g, strata, ref):
    num = den = 0
    for _, s in g.groupby(strata):
        f = s[s.grp == "fav"][["n", "direct"]].sum(); o = s[s.grp.isin(ref)][["n", "direct"]].sum()
        if f.n == 0 or o.n == 0: continue
        N = f.n + o.n; num += f.direct * o.n / N; den += o.direct * f.n / N
    return num / den
for d, g in cells.groupby("d"):
    print(f"\n=== {d}" + ("  (favoured defined on even tenders, outcome on odd tenders)" if d == "P5_half" else ""))
    line("all contracts >200k", g)
    line("excl. utility divisions", g[g.util == 0])
    for per in ("prewar", "war"):
        line(f"{per}, excl. utility", g[(g.period == per) & (g.util == 0)])
    for k in ("general", "authority", "special"):
        line(f"kind={k}, excl. utility", g[(g.kind == k) & (g.util == 0)])
    print(f"  MH RR within kind x period, excl util: vs tested-ord {mh_kind(g[g.util==0], ['kind','period'], ['ord_tested']):.2f}; vs all-other {mh_kind(g[g.util==0], ['kind','period'], ['ord_tested','untested']):.2f}")
mh[["num", "den", "n1_inf", "n0_inf", "strata_inf"]] = mh[["num", "den", "n1_inf", "n0_inf", "strata_inf"]].apply(pd.to_numeric)
mh["rr"] = (mh.num / mh.den).round(3)
print("\n=== MH RR fav vs tested-ordinary, excl. utility, within fine strata")
print(mh[["d", "scheme", "rr", "n1_inf", "n0_inf", "strata_inf"]].to_string(index=False))
