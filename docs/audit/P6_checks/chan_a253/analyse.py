"""Tests on the aggregates written by fetch.py. No warehouse access."""
import json, os
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, chi2, norm, wilcoxon, binomtest, ttest_ind_from_stats

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
rd = lambda n: pd.read_csv(os.path.join(D, n + ".csv"), dtype={"pair_buyer": str, "pair_supplier": str, "buyer_id": str})
R = {}


def fx(k1, n1, k0, n0):
    o, p = fisher_exact([[k1, n1 - k1], [k0, n0 - k0]])
    return f"{k1:,}/{n1:,} = {k1/n1:.2%} vs {k0:,}/{n0:,} = {k0/n0:.2%}  (x{(k1/n1)/(k0/n0):.2f}, OR {o:.2f}, Fisher p={p:.2g})"


def cmh(tables):
    """tables: list of (k1, n1, k0, n0). Mantel-Haenszel OR and CMH chi2 (no continuity)."""
    num = den = a_sum = e_sum = v_sum = 0.0
    for k1, n1, k0, n0 in tables:
        N = n1 + n0
        if n1 == 0 or n0 == 0 or N < 2:
            continue
        a, b, c, d = k1, n1 - k1, k0, n0 - k0
        num += a * d / N; den += b * c / N
        m1 = a + c
        e = n1 * m1 / N
        v = n1 * n0 * m1 * (N - m1) / (N * N * (N - 1))
        a_sum += a; e_sum += e; v_sum += v
    stat = (a_sum - e_sum) ** 2 / v_sum if v_sum else float("nan")
    return (num / den if den else float("nan")), stat, chi2.sf(stat, 1)


def cluster_rate(k, n):
    """ratio estimate sum k / sum n with cluster (pair) robust SE."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    m = (n > 0)
    k, n = k[m], n[m]
    r = k.sum() / n.sum()
    g = len(n)
    se = np.sqrt(((k - r * n) ** 2).sum() * g / (g - 1)) / n.sum()
    return r, se, g


q1 = rd("q1_lot_crosstab")
q2 = rd("q2_pairs").fillna(0)
q3 = rd("q3_buyer_da")
q3b = rd("q3b_pair_da")
q4 = rd("q4_dasu")
q4b = rd("q4b_codes")
q5 = rd("q5_favbuyer_totals")
fav = pd.read_csv("C:/Users/markc/Downloads/ukraine/data/gold/buyer_supplier_favouritism.csv",
                  dtype={"buyer_id": str, "edrpou": str})
fav = fav[fav.favoured]

G1 = (q1.bclass == "favbuyer") & (q1.wclass == "fav_here") & (q1.big == 1)
G2 = (q1.bclass == "favbuyer") & (q1.wclass != "fav_here") & (q1.big == 1)
G3 = (q1.bclass == "nonfav") & (q1.big == 1)
ALL = q1.index == q1.index
s = lambda m, c: int(q1.loc[m, c].sum())

print("=" * 100, "\nA2  winner was not the cheapest bid (lots with every bid priced, 2+ bidders)")
print(f"  lots: G1 fav-supplier wins at its favouring buyer {s(G1,'lots'):,} of which priced {s(G1,'priced'):,}; "
      f"G2 other lots at favouring buyers {s(G2,'lots'):,} / priced {s(G2,'priced'):,}; "
      f"G3 non-favouring buyers {s(G3,'lots'):,} / priced {s(G3,'priced'):,}; national {s(ALL,'lots'):,} / {s(ALL,'priced'):,}")
for mg in ["pq", "below", "open_above", "other"]:
    m = q1.mg == mg
    print(f"    method {mg:10s}: G1 lots {s(G1&m,'lots'):,} priced {s(G1&m,'priced'):,} | G3 lots {s(G3&m,'lots'):,} priced {s(G3&m,'priced'):,}")
print("  G1 vs G2:", fx(s(G1, "cheap_lost"), s(G1, "priced"), s(G2, "cheap_lost"), s(G2, "priced")))
print("  G1 vs G3:", fx(s(G1, "cheap_lost"), s(G1, "priced"), s(G3, "cheap_lost"), s(G3, "priced")))
print("  G2 vs G3:", fx(s(G2, "cheap_lost"), s(G2, "priced"), s(G3, "cheap_lost"), s(G3, "priced")))
print("  national :", f"{s(ALL,'cheap_lost'):,}/{s(ALL,'priced'):,} = {s(ALL,'cheap_lost')/s(ALL,'priced'):.2%}")
# stratified by method x period
for lab, Gb in [("G1 vs G2", G2), ("G1 vs G3", G3)]:
    tabs = []
    for (mg, per), _ in q1.groupby(["mg", "period"]):
        mm = (q1.mg == mg) & (q1.period == per)
        tabs.append((s(G1 & mm, "cheap_lost"), s(G1 & mm, "priced"), s(Gb & mm, "cheap_lost"), s(Gb & mm, "priced")))
    o, st, p = cmh(tabs)
    print(f"  {lab} stratified by method x period: MH OR {o:.2f}, CMH chi2 {st:.2f}, p={p:.2g}")
for mg in ["open_above", "below"]:
    m = q1.mg == mg
    print(f"  {mg}: G1 vs G3:", fx(s(G1&m, "cheap_lost"), s(G1&m, "priced"), s(G3&m, "cheap_lost"), s(G3&m, "priced")))
for per in sorted(q1.period.unique()):
    m = q1.period == per
    if s(G1&m, "priced"):
        print(f"  {per}: G1 vs G3:", fx(s(G1&m, "cheap_lost"), s(G1&m, "priced"), s(G3&m, "cheap_lost"), s(G3&m, "priced")))
# same supplier elsewhere (pair level, q2)
print("  G1 (q2 pooled) vs same supplier elsewhere:", fx(int(q2.cl_here.sum()), int(q2.p_here.sum()), int(q2.cl_else.sum()), int(q2.p_else.sum())))
r1, se1, g1 = cluster_rate(q2.cl_here, q2.p_here)
p3 = s(G3, "cheap_lost") / s(G3, "priced")
print(f"  G1 cluster-robust: rate {r1:.2%} SE {se1:.2%} over {g1} pairs with priced wins; 95% CI {r1-1.96*se1:.2%}..{r1+1.96*se1:.2%}; "
      f"MDE (80% power, vs G3 {p3:.2%}) ~ +/-{2.8*se1:.2%} absolute = x{(p3+2.8*se1)/p3:.2f} upward")
pp = q2[(q2.p_here >= 5) & (q2.p_else >= 5)]
d = pp.cl_here / pp.p_here - pp.cl_else / pp.p_else
print(f"  per pair (>=5 priced wins here & elsewhere, n={len(pp)}): mean diff here-elsewhere {d.mean():+.3f}, median {d.median():+.3f}, "
      f"higher {int((d>0).sum())} lower {int((d<0).sum())} tie {int((d==0).sum())}, Wilcoxon p={wilcoxon(d[d!=0]).pvalue:.2g}" if len(pp) > 5 else "  too few pairs")
pb = q2[(q2.p_here >= 5) & (q2.bo_p >= 5)]
d2 = pb.cl_here / pb.p_here - pb.bo_cl / pb.bo_p
print(f"  per pair vs buyer's other lots (n={len(pb)}): mean diff {d2.mean():+.3f}, median {d2.median():+.3f}, higher {int((d2>0).sum())} "
      f"lower {int((d2<0).sum())}, Wilcoxon p={wilcoxon(d2[d2!=0]).pvalue:.2g}")
print(f"  fav pairs with any priced win at buyer: {int((q2.p_here>0).sum())} of {len(q2)}; share of G1 wins as cheapest bid: "
      f"{1 - q2.cl_here.sum()/q2.p_here.sum():.2%}")

print("=" * 100, "\nA3  a rival on the won lot is linked to the winner")
for col, lab in [("any_link", "EDR person-key OR shared phone/email"), ("own_link", "EDR person key"),
                 ("con_link", "shared phone/email"), ("strict_link", "188 strict pairs")]:
    print(f"  [{lab}]")
    print("    G1 vs G2:", fx(s(G1, col), s(G1, "lots"), s(G2, col), s(G2, "lots")))
    print("    G1 vs G3:", fx(s(G1, col), s(G1, "lots"), s(G3, col), s(G3, "lots")))
    print("    national:", f"{s(ALL,col):,}/{s(ALL,'lots'):,} = {s(ALL,col)/s(ALL,'lots'):.2%}")
tabs = []
for (mg, per), _ in q1.groupby(["mg", "period"]):
    mm = (q1.mg == mg) & (q1.period == per)
    tabs.append((s(G1 & mm, "any_link"), s(G1 & mm, "lots"), s(G3 & mm, "any_link"), s(G3 & mm, "lots")))
o, st, p = cmh(tabs)
print(f"  any_link G1 vs G3 stratified method x period: MH OR {o:.2f}, CMH chi2 {st:.1f}, p={p:.2g}")
print("  G1 (q2 pooled) vs same supplier elsewhere:", fx(int(q2.lk_here.sum()), int(q2.w_here.sum()), int(q2.lk_else.sum()), int(q2.w_else.sum())))
r1, se1, g1 = cluster_rate(q2.lk_here, q2.w_here)
print(f"  G1 cluster-robust linked rate {r1:.2%} SE {se1:.2%} over {g1} pairs, 95% CI {r1-1.96*se1:.2%}..{r1+1.96*se1:.2%}")
print(f"  pairs with >=1 linked-rival win at buyer: {int((q2.lk_here>0).sum())}/{len(q2)}; with >=50% of wins linked: "
      f"{int((q2.lk_here >= 0.5*q2.w_here).sum() - (q2.w_here==0).sum())}; top 5 pairs share of all G1 linked lots: "
      f"{q2.lk_here.nlargest(5).sum()/q2.lk_here.sum():.1%}; top 10: {q2.lk_here.nlargest(10).sum()/q2.lk_here.sum():.1%}")
pp = q2[(q2.w_here >= 5) & (q2.w_else >= 5)]
d = pp.lk_here / pp.w_here - pp.lk_else / pp.w_else
print(f"  per pair vs same supplier elsewhere (n={len(pp)}): mean diff {d.mean():+.3f}, median {d.median():+.3f}, higher {int((d>0).sum())} "
      f"lower {int((d<0).sum())} tie {int((d==0).sum())}, Wilcoxon p={wilcoxon(d[d!=0]).pvalue:.2g}")
pb = q2[(q2.w_here >= 5) & (q2.bo_lots >= 5)]
d2 = pb.lk_here / pb.w_here - pb.bo_lk / pb.bo_lots
print(f"  per pair vs buyer's other lots (n={len(pb)}): mean diff {d2.mean():+.3f}, higher {int((d2>0).sum())} lower {int((d2<0).sum())} "
      f"tie {int((d2==0).sum())}, Wilcoxon p={wilcoxon(d2[d2!=0]).pvalue:.2g}")
top = q2.assign(r=q2.lk_here / q2.w_here).sort_values("lk_here", ascending=False).head(8)
top = top.merge(fav[["buyer_id", "edrpou", "buyer_name", "region"]], left_on=["pair_buyer", "pair_supplier"],
                right_on=["buyer_id", "edrpou"], how="left")
print(top[["pair_buyer", "buyer_name", "region", "pair_supplier", "supplier_name", "w_here", "lk_here", "own_here", "con_here", "w_else", "lk_else"]].to_string(index=False))

print("=" * 100, "\nA5  direct award (reporting / negotiation / negotiation.quick), GOLD complete UAH contracts 2020-01-01..2026-04-17")
g = q3.groupby("fav")[["buyers", "n", "nda", "m", "mda"]].sum()
for f_ in (1, 0):
    r = g.loc[f_]
    print(f"  {'favouring' if f_ else 'non-favouring'} buyers (>=30 comp lots): {int(r.buyers):,} buyers, DA contracts {int(r.nda):,}/{int(r.n):,} = {r.nda/r.n:.1%}, "
          f"DA money {r.mda/1e9:,.1f}/{r.m/1e9:,.1f} bn UAH = {r.mda/r.m:.1%}")


def combine(df, mcol, scol, ncol):
    N = df[ncol].sum(); M = (df[ncol] * df[mcol]).sum() / N
    V = (((df[ncol] - 1) * df[scol].fillna(0) ** 2).sum() + (df[ncol] * (df[mcol] - M) ** 2).sum()) / (N - 1)
    return M, np.sqrt(V), N


for mcol, scol, ncol, lab in [("mean_sh_n", "sd_sh_n", "buyers", "per-buyer DA share of contracts"),
                              ("mean_sh_m", "sd_sh_m", "n_m", "per-buyer DA share of money")]:
    a = combine(q3[q3.fav == 1], mcol, scol, ncol); b0 = combine(q3[q3.fav == 0], mcol, scol, ncol)
    t = ttest_ind_from_stats(a[0], a[1], a[2], b0[0], b0[1], b0[2], equal_var=False)
    # stratified by buyer class x size: weight = favouring buyers in stratum
    st = q3.pivot_table(index=["cls", "sizeb"], columns="fav", values=[mcol, scol, ncol])
    st = st.dropna()
    st = st[(st[(ncol, 1)] >= 1) & (st[(ncol, 0)] >= 2)]
    w = st[(ncol, 1)]
    diff = st[(mcol, 1)] - st[(mcol, 0)]
    var = (st[(scol, 1)].fillna(0) ** 2 / st[(ncol, 1)] + st[(scol, 0)] ** 2 / st[(ncol, 0)])
    sd_ = (w * diff).sum() / w.sum(); se_ = np.sqrt((w ** 2 * var).sum()) / w.sum()
    print(f"  {lab}: favouring mean {a[0]:.1%} (n={int(a[2])}) vs non-favouring {b0[0]:.1%} (n={int(b0[2])}), Welch t={t.statistic:.2f} p={t.pvalue:.2g}; "
          f"within buyer class x size strata ({len(st)} strata, {int(w.sum())} fav buyers): diff {sd_:+.1%} (SE {se_:.1%}, z={sd_/se_:.2f})")
print("  favouring buyers by class:")
cl = q3.groupby(["cls", "fav"])[["buyers", "n", "nda"]].sum().unstack()
for c in cl.index:
    b1, b0_ = cl.loc[c, ("buyers", 1)], cl.loc[c, ("buyers", 0)]
    print(f"    {c:10s} fav {int(b1) if b1==b1 else 0:4d} buyers DA contracts {cl.loc[c,('nda',1)]/cl.loc[c,('n',1)]:.1%} | "
          f"non-fav {int(b0_):5d} buyers {cl.loc[c,('nda',0)]/cl.loc[c,('n',0)]:.1%}")
# pair level: favoured supplier's DA share at the favouring buyer vs elsewhere
print("  pair level (q3b, pairs with >=10 bids here & elsewhere, >=5 wins here, buyer >=30 lots):")
for _, r in q3b.sort_values("fav", ascending=False).iterrows():
    print(f"    {'favoured' if r.fav else 'non-favoured'} pairs {int(r.pairs):,} (both sides {int(r.pairs_both):,}): DA contracts here {int(r.ndah):,}/{int(r.nh):,} = {r.ndah/r.nh:.1%}, "
          f"elsewhere {r['ndae']/r['ne']:.1%}; DA money here {r.mdah/r.mh:.1%}, elsewhere {r['mdae']/r['me']:.1%}; per-pair mean DA share here {r.mean_sh_here:.1%} "
          f"vs elsewhere {r.mean_sh_else:.1%} (diff {r.mean_diff:+.3f}, sd {r.sd_diff:.3f}); here higher {int(r.n_here_higher):,} lower {int(r.n_here_lower):,}")
f1, f0 = q3b[q3b.fav == 1].iloc[0], q3b[q3b.fav == 0].iloc[0]
t = ttest_ind_from_stats(f1.mean_diff, f1.sd_diff, f1.pairs_both, f0.mean_diff, f0.sd_diff, f0.pairs_both, equal_var=False)
tm = ttest_ind_from_stats(f1.mean_diff_m, f1.sd_diff_m, f1.pairs_both_m, f0.mean_diff_m, f0.sd_diff_m, f0.pairs_both_m, equal_var=False)
print(f"    favoured vs non-favoured, diff-in-diff (contracts) {f1.mean_diff - f0.mean_diff:+.3f}, Welch p={t.pvalue:.2g}; (money) {f1.mean_diff_m - f0.mean_diff_m:+.3f}, p={tm.pvalue:.2g}")
pp = q2[(q2.g_n_here > 0) & (q2.g_n_else > 0)]
dd = pp.g_nda_here / pp.g_n_here - pp.g_nda_else / pp.g_n_else
bt = binomtest(int((dd > 0).sum()), int((dd != 0).sum()))
print(f"    q2 favoured pairs with contracts both sides n={len(pp)}: DA share here higher {int((dd>0).sum())}, lower {int((dd<0).sum())}, sign test p={bt.pvalue:.2g}")
# favoured suppliers' share of the buyer's DA money vs competitive money
agg = q2.groupby("pair_buyer")[["g_m_here", "g_mda_here", "g_n_here", "g_nda_here"]].sum().reset_index()
agg = agg.merge(q5, left_on="pair_buyer", right_on="buyer_id")
agg["sh_da"] = agg.g_mda_here / agg.mda.replace(0, np.nan)
agg["sh_comp"] = (agg.g_m_here - agg.g_mda_here) / (agg.m - agg.mda).replace(0, np.nan)
ok = agg.dropna(subset=["sh_da", "sh_comp"])
dd = ok.sh_da - ok.sh_comp
print(f"  favoured suppliers' share of their buyer's money: of DA money pooled {agg.g_mda_here.sum()/agg.mda.sum():.1%} vs of competitive money "
      f"{(agg.g_m_here.sum()-agg.g_mda_here.sum())/(agg.m.sum()-agg.mda.sum()):.1%}; per buyer (n={len(ok)}) median DA {ok.sh_da.median():.1%} vs comp "
      f"{ok.sh_comp.median():.1%}; DA share higher at {int((dd>0).sum())}, lower at {int((dd<0).sum())}, Wilcoxon p={wilcoxon(dd[dd!=0]).pvalue:.2g}")
print(f"  favouring buyers' own DA share of money: median {(q5.mda/q5.m).median():.1%}; buyers with DA money share >= 80%: {int(((q5.mda/q5.m)>=0.8).sum())} of {len(q5)}")

print("=" * 100, "\nDASU  monitorings joined to competitive tenders (tender-level)")
q4 = q4.set_index("grp")
for gname in q4.index:
    r = q4.loc[gname]
    print(f"  {gname:24s} tenders {int(r.tenders):,} audited {int(r.audited):,} ({r.audited/r.tenders:.1%}), violation {int(r.viol):,}; "
          f"among violation-coded: corruptionAwarded {int(r.ca)}/{int(r.coded)} = {r.ca/r.coded:.1%}, rejectionOfBidsNotByLaw {int(r.rj)} = {r.rj/r.coded:.1%}, "
          f"other-only {int(r.other_only)} = {r.other_only/r.coded:.1%}; rj on priced tenders where cheapest lost {int(r.rj_priced_cl)}/{int(r.rj_priced)}")
a, b2, c3 = q4.loc["1_favwin_at_favbuyer"], q4.loc["2_other_at_favbuyer"], q4.loc["3_nonfav_buyer_30plus"]
print("  audit rate fav-win vs other at fav buyer:", fx(int(a.audited), int(a.tenders), int(b2.audited), int(b2.tenders)))
for col, lab in [("ca", "corruptionAwarded"), ("rj", "rejectionOfBidsNotByLaw"), ("other_only", "other codes only")]:
    print(f"  {lab} | coded: fav-win vs other@favbuyer:", fx(int(a[col]), int(a.coded), int(b2[col]), int(b2.coded)))
    print(f"  {lab} | coded: fav-win vs non-fav buyers:", fx(int(a[col]), int(a.coded), int(c3[col]), int(c3.coded)))
    print(f"  {lab} | audited: fav-win vs other@favbuyer:", fx(int(a[col]), int(a.audited), int(b2[col]), int(b2.audited)))
print("  violation | audited: fav-win vs other@favbuyer:", fx(int(a.viol), int(a.audited), int(b2.viol), int(b2.audited)))
pv = q4b.pivot_table(index="code", columns="grp", values="tenders", fill_value=0)
for gname in ["1_favwin_at_favbuyer", "2_other_at_favbuyer", "3_nonfav_buyer_30plus"]:
    pv[gname + "_rate"] = pv[gname] / q4.loc[gname, "coded"]
print(pv.sort_values("1_favwin_at_favbuyer", ascending=False).head(10)[["1_favwin_at_favbuyer", "1_favwin_at_favbuyer_rate",
      "2_other_at_favbuyer_rate", "3_nonfav_buyer_30plus_rate"]].round(3).to_string())

print("=" * 100, "\nSTRATUM-ADJUSTED O/E (expected from non-favouring buyers >=30 lots: cheapest-lost by method x period; linked by method x period x region), cluster-robust")


def oe(df, o, e, lab):
    df = df[df[e] > 0]
    O, E = df[o].sum(), df[e].sum()
    r = O / E
    g = len(df)
    se = np.sqrt(((df[o] - r * df[e]) ** 2).sum() * g / (g - 1)) / E
    z = (r - 1) / se
    print(f"  {lab:60s} O {O:,.0f} / E {E:,.1f} = O/E {r:.2f} (cluster SE {se:.2f}, 95% CI {r-1.96*se:.2f}-{r+1.96*se:.2f}, z={z:.2f}, p={2*norm.sf(abs(z)):.2g}, clusters {g})")
    return r, se, g


q6, q6b, q6c = rd("q6_oe_pairs"), rd("q6b_oe_favbuyer_other"), rd("q6c_oe_supplier_else")
for o, e, lab in [("cl", "e_cl", "A2 cheapest lost, all priced"), ("cl_b", "e_b", "A2 cheapest lost, belowThreshold"),
                  ("cl_o", "e_o", "A2 cheapest lost, open aboveThreshold*"),
                  ("lk", "e_lk", "A3 linked rival (EDR key or phone/email)"), ("ow", "e_ow", "A3 linked rival (EDR key only)")]:
    oe(q6, o, e, "G1 fav supplier at favouring buyer (pairs): " + lab)
    oe(q6b, o, e, "G2 other lots at favouring buyers (buyers): " + lab)
    oe(q6c, o, e, "same fav supplier at other buyers (pairs): " + lab)
# paired: O/E here vs O/E elsewhere for the same supplier
m = q6.merge(q6c, on=["pair_buyer", "pair_supplier"], suffixes=("_h", "_e"))
for o, e, lab in [("cl", "e_cl", "A2"), ("lk", "e_lk", "A3")]:
    mm = m[(m[e + "_h"] >= 1) & (m[e + "_e"] >= 1)]
    d = (mm[o + "_h"] - mm[e + "_h"]) / mm[e + "_h"].clip(lower=1e-9) - (mm[o + "_e"] - mm[e + "_e"]) / mm[e + "_e"]
    d = mm[o + "_h"] / mm[e + "_h"] - mm[o + "_e"] / mm[e + "_e"]
    print(f"  paired {lab} O/E here minus elsewhere (pairs with E>=1 both sides n={len(mm)}): median {d.median():+.2f}, higher {int((d>0).sum())} lower {int((d<0).sum())} "
          f"tie {int((d==0).sum())}, Wilcoxon p={wilcoxon(d[d!=0]).pvalue:.2g}")
# how concentrated is the below-threshold excess
x = q6.assign(ex=q6.cl_b - q6.e_b).sort_values("ex", ascending=False)
print(f"  below-threshold excess cheapest-lost lots: total {x.ex.sum():.1f}; top 5 pairs {x.ex.head(5).sum():.1f}; pairs with any below priced win {int((q6.p_b>0).sum())}")
print(x.head(5)[["pair_buyer", "pair_supplier", "p_b", "cl_b", "e_b"]].merge(fav[["buyer_id", "edrpou", "buyer_name"]],
      left_on=["pair_buyer", "pair_supplier"], right_on=["buyer_id", "edrpou"])[["pair_buyer", "buyer_name", "pair_supplier", "p_b", "cl_b", "e_b"]].to_string(index=False))
