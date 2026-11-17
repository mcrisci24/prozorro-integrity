import pandas as pd, numpy as np
from scipy import stats
o="out/"
a=pd.read_csv(o+"k2a_a5_buyer200k.csv")
p=a.pivot(index="sizeb",columns="fav")
w=p[("nb2",1)]; d=p[("mean_sh2",1)]-p[("mean_sh2",0)]
se=np.sqrt((p[("sd_sh2",1)]**2/p[("nb2",1)]+p[("sd_sh2",0)]**2/p[("nb2",0)]))
D=(w*d).sum()/w.sum(); SE=np.sqrt(((w/w.sum())**2*se**2).sum())
print(f"A5>=200k buyer strata diff {D*100:.2f} pts SE {SE*100:.2f} z {D/SE:.2f} p {2*stats.norm.sf(abs(D/SE)):.3g}")
pooled=a.groupby("fav")[["n2","nda2"]].sum(); print("pooled >=200k DA share", (pooled.nda2/pooled.n2).round(4).to_dict(), pooled.to_dict())
b=pd.read_csv(o+"k2b_a5_pair200k.csv").set_index("fav")
f,n=b.loc[1],b.loc[0]
dd=f["diff"]-n["diff"]; s=np.sqrt(f.sd_diff**2/f.both2+n.sd_diff**2/n.both2)
print(f"pair DiD >=200k {dd*100:.2f} pts SE {s*100:.2f} z {dd/s:.2f}")
t=np.array([[f.pairs_any_da200_here,f.pairs-f.pairs_any_da200_here],[n.pairs_any_da200_here,n.pairs-n.pairs_any_da200_here]])
print("any >=200k DA from this buyer:", f"{int(f.pairs_any_da200_here)}/{int(f.pairs)}={f.pairs_any_da200_here/f.pairs:.3f}", f"{int(n.pairs_any_da200_here)}/{int(n.pairs)}={n.pairs_any_da200_here/n.pairs:.3f}", "Fisher p=%.3g"%stats.fisher_exact(t)[1])
ds=f.mean_share_of_buyer_da200-n.mean_share_of_buyer_da200; ss=np.sqrt(f.sd_share_da**2/f.n_share_da+n.sd_share_da**2/n.n_share_da)
print(f"share of buyer's >=200k DA: fav {f.mean_share_of_buyer_da200:.4f} vs non {n.mean_share_of_buyer_da200:.4f} z {ds/ss:.2f}; comp share fav {f.mean_share_of_buyer_comp200:.4f} vs {n.mean_share_of_buyer_comp200:.4f}; ratio DA/comp {f.mean_share_of_buyer_da200/f.mean_share_of_buyer_comp200:.2f} vs {n.mean_share_of_buyer_da200/n.mean_share_of_buyer_comp200:.2f}")
# original reproduction sign test vs baseline
print("reproduction q3b non-fav pairs: lower share 17971/(17971+2934)=%.3f ; fav q2 287/(287+53)=%.3f"%(17971/(17971+2934),287/340))
# DASU
m=pd.read_csv(o+"k4a_dasu_method.csv")
g=m.groupby("grp")[["tenders","audited","coded","ca","rj"]].sum(); g["ca_rate"]=g.ca/g.coded; print(g)
mg=m.groupby(["grp","mg"])[["tenders","audited","coded","ca"]].sum().reset_index()
mg["ca_rate"]=(mg.ca/mg.coded).round(3); mg["coded_share"]=mg.coded/mg.groupby("grp").coded.transform("sum")
print(mg.to_string())
# MH G1 vs G2 and G1 vs G3 stratified by mg x period
for other in ["G2","G3"]:
    num=den=0; O=E=V=0
    for (mgv,per),s in m[m.grp.isin(["G1",other])].groupby(["mg","period"]):
        x=s.set_index("grp")
        if "G1" not in x.index or other not in x.index: continue
        a1,n1=x.loc["G1","ca"],x.loc["G1","coded"]; a0,n0=x.loc[other,"ca"],x.loc[other,"coded"]
        N=n1+n0
        if n1==0 or n0==0: continue
        b1=n1-a1; b0=n0-a0
        num+=a1*b0/N; den+=b1*a0/N
        M1=a1+a0; O+=a1; E+=n1*M1/N; V+=n1*n0*M1*(N-M1)/(N**2*(N-1)) if N>1 else 0
    chi=(abs(O-E)-0.5)**2/V
    print(f"CA|coded G1 vs {other} stratified mg x period: MH OR {num/den:.2f} O {O} E {E:.1f} p {stats.chi2.sf(chi,1):.3g}")
# cluster-robust by buyer
kb=pd.read_csv(o+"k4b_dasu_buyer.csv",dtype={"buyer_id":str})
for gname in ["G1","G2"]:
    s=kb[kb.grp==gname]; r=s.ca.sum()/s.coded.sum(); k=len(s)
    se=np.sqrt(k/(k-1)*(((s.ca-r*s.coded)**2).sum())/s.coded.sum()**2)
    top=s.sort_values("ca",ascending=False).head(5)
    print(f"{gname}: buyers with coded {k}, rate {r:.3f} cluster SE {se:.3f}; top5 buyers ca {top.ca.sum()} of {s.ca.sum()}; top buyer {top.buyer_id.iloc[0]} ca {top.ca.iloc[0]}/{top.coded.iloc[0]}")
    if gname=="G1": r1,se1=r,se; s1=s
    else: r2,se2=r,se
z=(r1-r2)/np.sqrt(se1**2+se2**2); print(f"G1-G2 cluster z {z:.2f} p {2*stats.norm.sf(abs(z)):.3g}")
# drop top buyer
s=s1.sort_values("ca",ascending=False).iloc[1:]; print("G1 excl top buyer", s.ca.sum(), "/", s.coded.sum(), round(s.ca.sum()/s.coded.sum(),3))
s=s1.sort_values("ca",ascending=False).iloc[3:]; print("G1 excl top3 buyers", s.ca.sum(), "/", s.coded.sum(), round(s.ca.sum()/s.coded.sum(),3))
