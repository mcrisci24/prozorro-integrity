import pandas as pd, numpy as np
from chc import connect, q, dump_log
from sqlparts import UNIVERSE, favrel_cte
UTIL = "('09','65','90','64')"
BASE = f"""WITH {favrel_cte()},
c AS (SELECT buyer, supplier, kind, div, direct, IFF(dc < '2022-02-24', 'prewar', 'war') AS period,
             IFF(div IN {UTIL}, 1, 0) AS util FROM ({UNIVERSE}) WHERE amt > 200000),
x AS (SELECT defs.d, c.*, IFF(f.buyer IS NOT NULL, 1, 0) AS fav,
             MAX(IFF(f.buyer IS NOT NULL, 1, 0)) OVER (PARTITION BY defs.d, c.supplier) AS fav_vendor
      FROM c CROSS JOIN defs LEFT JOIN favrel f ON f.d = defs.d AND f.buyer = c.buyer AND f.supplier = c.supplier)"""
conn, cur = connect()
try:
    cells = q(cur, "A5 cells", BASE + """
      SELECT d, fav, util, period, kind, COUNT(*) n, SUM(direct) direct, COUNT(DISTINCT supplier) suppliers
      FROM x GROUP BY 1,2,3,4,5""", show=False)
    vend = q(cur, "A5 vendor-level", BASE + """
      SELECT d, fav_vendor, util, COUNT(*) n, SUM(direct) direct FROM x GROUP BY 1,2,3 ORDER BY 1,2,3""", show=False)
    mh = q(cur, "A5 MH within strata", BASE + """,
      s AS (SELECT d, scheme, subset, stratum, SUM(fav) n1, SUM(1 - fav) n0, SUM(fav * direct) a, SUM((1 - fav) * direct) c
            FROM (SELECT x.*, 'buyer' AS scheme, buyer AS stratum FROM x
                  UNION ALL SELECT x.*, 'buyer_div_period', buyer||'|'||div||'|'||period FROM x
                  UNION ALL SELECT x.*, 'kind_div_period', kind||'|'||div||'|'||period FROM x) y,
                 LATERAL (SELECT 'all' AS subset UNION ALL SELECT 'nonutil') z
            WHERE z.subset = 'all' OR y.util = 0
            GROUP BY 1,2,3,4)
      SELECT d, scheme, subset, SUM(a * n0 / (n1 + n0)) num, SUM(c * n1 / (n1 + n0)) den,
             SUM(IFF(n1 > 0 AND n0 > 0, n1, 0)) n1_informative, SUM(IFF(n1 > 0 AND n0 > 0, n0, 0)) n0_informative,
             COUNT_IF(n1 > 0 AND n0 > 0) strata_informative
      FROM s GROUP BY 1,2,3 ORDER BY 1,2,3""", show=False)
finally:
    dump_log(); conn.close()
for col in ("n", "direct", "suppliers"):
    cells[col] = pd.to_numeric(cells[col])
cells.to_csv("a5_cells.csv", index=False)
vend.to_csv("a5_vendor.csv", index=False); mh.to_csv("a5_mh.csv", index=False)
def rate(g):
    t = g.groupby("fav")[["n", "direct"]].sum()
    out = {}
    for k in (1, 0):
        if k in t.index: out[k] = (t.loc[k, "direct"] / t.loc[k, "n"], int(t.loc[k, "n"]))
    return out
def line(lab, g):
    r = rate(g)
    if 1 in r and 0 in r:
        print(f"  {lab:<34} fav {r[1][0]:6.2%} (n={r[1][1]:>9,})  ord {r[0][0]:6.2%} (n={r[0][1]:>9,})  ratio {r[1][0]/r[0][0]:.2f}x")
    else:
        print(f"  {lab:<34} {r}")
def mh_kind(g, strata):
    num = den = 0
    for _, s in g.groupby(strata):
        t = s.groupby("fav")[["n", "direct"]].sum()
        if 1 not in t.index or 0 not in t.index: continue
        n1, a = t.loc[1]; n0, c = t.loc[0]; N = n1 + n0
        num += a * n0 / N; den += c * n1 / N
    return num / den if den else np.nan
for d, g in cells.groupby("d"):
    print(f"\n=== {d}")
    line("all contracts >200k", g)
    line("excl. utility divisions 09/65/90/64", g[g.util == 0])
    line("utility divisions only", g[g.util == 1])
    for per in ("prewar", "war"):
        line(f"{per}, all", g[g.period == per])
        line(f"{per}, excl. utility", g[(g.period == per) & (g.util == 0)])
    for k in ("general", "authority", "special", "social", "central"):
        line(f"kind={k}, excl. utility", g[(g.kind == k) & (g.util == 0)])
    print(f"  MH RR within kind (all)              {mh_kind(g, ['kind']):.2f}")
    print(f"  MH RR within kind x period x util    {mh_kind(g, ['kind','period','util']):.2f}")
    print(f"  MH RR within kind x period, excl util {mh_kind(g[g.util==0], ['kind','period']):.2f}")
print("\n=== vendor-level (supplier favoured at any buyer), contracts >200k")
vend["n"] = pd.to_numeric(vend["n"]); vend["direct"] = pd.to_numeric(vend["direct"])
for (d, u), g in vend.groupby(["d", "util"]):
    t = g.set_index("fav_vendor")
    if 1 in t.index and 0 in t.index:
        r1 = t.loc[1, "direct"] / t.loc[1, "n"]; r0 = t.loc[0, "direct"] / t.loc[0, "n"]
        print(f"  {d:<16} util={u}  fav vendors {r1:6.2%} (n={int(t.loc[1,'n']):,})  others {r0:6.2%} (n={int(t.loc[0,'n']):,})  {r1/r0:.2f}x")
print("\n=== Mantel-Haenszel RR within fine strata (computed in SQL)")
for col in ("num", "den", "n1_informative", "n0_informative", "strata_informative"):
    mh[col] = pd.to_numeric(mh[col])
mh["rr"] = mh["num"] / mh["den"]
print(mh[["d", "scheme", "subset", "rr", "n1_informative", "n0_informative", "strata_informative"]].round(3).to_string(index=False))
