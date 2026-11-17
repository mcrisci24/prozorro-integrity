import pandas as pd, numpy as np
from scipy.stats import fisher_exact
from chc import connect, q, dump_log
from sqlparts import rel_cte, LB
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
DASU = f"""WITH {rel_cte()},
defs AS (SELECT DISTINCT d FROM rel WHERE d IN ('ours_2x', 'P5_all_strict', 'P5_half')),
favb AS (SELECT DISTINCT d, buyer FROM rel WHERE fav = 1),
wins AS (SELECT DISTINCT TID, BUYER_ID, WINNER FROM {LB} WHERE WINNER = EDRPOU AND N_BIDDERS >= 2),
t AS (SELECT fb.d, w.TID, MAX(IFF(r.fav = 1, 1, 0)) AS favoured
      FROM wins w JOIN favb fb ON fb.buyer = w.BUYER_ID
      LEFT JOIN rel r ON r.d = fb.d AND r.buyer = w.BUYER_ID AND r.supplier = w.WINNER
      GROUP BY 1, 2),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS violation,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS ca,
             MAX(IFF(ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS rej
      FROM {MON} GROUP BY 1)
SELECT t.d, t.favoured, COUNT(*) tenders, COUNT(m.tid) audited, COALESCE(SUM(m.violation), 0) violation,
       COALESCE(SUM(m.coded), 0) coded, COALESCE(SUM(m.ca), 0) corruption_awarded, COALESCE(SUM(m.rej), 0) rejection_not_by_law
FROM t LEFT JOIN m ON m.tid = t.TID GROUP BY 1, 2 ORDER BY 1, 2 DESC"""
A3P = f"""WITH {rel_cte()},
bids AS (SELECT TID, LOT_ID, EVENT_DATE, BUYER_ID, EDRPOU, WINNER FROM {LB}
         WHERE N_BIDDERS >= 2 AND WINNER IS NOT NULL AND BUYER_ID IS NOT NULL
         QUALIFY MAX(IFF(EDRPOU = WINNER, 1, 0)) OVER (PARTITION BY TID, LOT_ID) = 1),
lots AS (SELECT TID, LOT_ID, ANY_VALUE(BUYER_ID) buyer, ANY_VALUE(WINNER) winner, IFF(MIN(EVENT_DATE) < '2022-02-24', 'prewar', 'war') period
         FROM bids GROUP BY 1, 2),
losers AS (SELECT TID, LOT_ID, WINNER, EDRPOU AS loser FROM bids WHERE EDRPOU <> WINNER),
keys AS (SELECT DISTINCT EDRPOU, REGEXP_REPLACE(REGEXP_REPLACE(PARTY_NORM, ' КЕРІВНИК$', ''), '[^А-ЯІЇЄҐA-Z]', '') AS pkey FROM PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST),
kf AS (SELECT pkey, COUNT(DISTINCT EDRPOU) nf FROM keys GROUP BY 1),
ok AS (SELECT k.* FROM keys k JOIN kf USING (pkey) WHERE kf.nf <= 10 AND LENGTH(pkey) >= 12),
plink AS (SELECT DISTINCT l.TID, l.LOT_ID FROM losers l JOIN ok kw ON kw.EDRPOU = l.WINNER JOIN ok kl ON kl.EDRPOU = l.loser AND kl.pkey = kw.pkey),
f AS (SELECT lots.*, IFF(plink.TID IS NOT NULL, 1, 0) person FROM lots LEFT JOIN plink USING (TID, LOT_ID)),
defs AS (SELECT DISTINCT d FROM rel WHERE d IN ('P5_all', 'P5_all_strict', 'P5_half', 'ours_2x'))
SELECT defs.d, f.period, IFF(r.fav = 1, 'fav', 'other') grp, COUNT(*) lots, SUM(person) linked
FROM f CROSS JOIN defs LEFT JOIN rel r ON r.d = defs.d AND r.buyer = f.buyer AND r.supplier = f.winner
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""
conn, cur = connect()
try:
    d = q(cur, "DASU check by definition", DASU, show=False)
    a = q(cur, "A3 person link by period", A3P, show=False)
finally:
    dump_log(); conn.close()
d.iloc[:, 1:] = d.iloc[:, 1:].apply(pd.to_numeric)
d.to_csv("dasu.csv", index=False)
print("\n=== DASU, tenders (competitive, N>=2) at buyers with >= 1 favoured supplier; favoured = won by a favoured supplier")
for dd, g in d.groupby("d"):
    g = g.set_index("favoured")
    for k, lab in ((1, "won by favoured"), (0, "won by others at same buyers")):
        r = g.loc[k]
        print(f"  {dd:<14}{lab:<30} tenders {int(r.tenders):>8,} audited {r.audited/r.tenders:6.2%} ({int(r.audited):,}) coded {int(r.coded):,}"
              f" | corruptionAwarded {r.corruption_awarded/r.coded:6.1%} ({int(r.corruption_awarded)}/{int(r.coded)})"
              f" | rejectionOfBidsNotByLaw {r.rejection_not_by_law/r.coded:6.2%} ({int(r.rejection_not_by_law)}/{int(r.coded)})")
    r1, r0 = g.loc[1], g.loc[0]
    for col in ("audited", "corruption_awarded", "rejection_not_by_law"):
        den = "tenders" if col == "audited" else "coded"
        _, p = fisher_exact([[r1[col], r1[den] - r1[col]], [r0[col], r0[den] - r0[col]]])
        print(f"      {col}: ratio {(r1[col]/r1[den])/(r0[col]/r0[den]):.2f}x, Fisher p = {p:.2g}")
a[["lots", "linked"]] = a[["lots", "linked"]].apply(pd.to_numeric)
a.to_csv("a3_period.csv", index=False)
print("\n=== A3 person-key link (any role, rarity-capped) by period; MH rate ratio fav vs other within period, 95% CI (Greenland-Robins)")
for dd, g in a.groupby("d"):
    parts = []
    R = S = 0; P = Q = 0  # MH rate-ratio (cumulative incidence) with Greenland-Robins variance
    num = den = 0; var_num = 0
    for per, s in g.groupby("period"):
        f = s[s.grp == "fav"].iloc[0]; o = s[s.grp == "other"].iloc[0]
        parts.append(f"{per}: fav {f.linked/f.lots:.4%} ({int(f.linked)}/{int(f.lots):,}) other {o.linked/o.lots:.4%} ({int(o.linked)}/{int(o.lots):,}) {f.linked/f.lots/(o.linked/o.lots):.2f}x")
        N = f.lots + o.lots
        num += f.linked * o.lots / N; den += o.linked * f.lots / N
        var_num += (f.lots * o.lots * (f.linked + o.linked) - f.linked * o.linked * N) / N**2
    rr = num / den; se = np.sqrt(var_num / (num * den))
    print(f"  {dd:<14} " + " | ".join(parts) + f" | MH RR {rr:.2f} [{rr*np.exp(-1.96*se):.2f}, {rr*np.exp(1.96*se):.2f}]")
