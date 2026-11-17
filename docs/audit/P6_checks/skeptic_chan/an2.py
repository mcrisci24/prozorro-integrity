import pandas as pd, numpy as np
from scipy import stats
m=pd.read_csv("out/k4a_dasu_method.csv").fillna(0)
for other in ["G2","G3"]:
    num=den=O=E=V=0
    for k,s in m[m.grp.isin(["G1",other])].groupby(["mg","period"]):
        x=s.set_index("grp")
        if "G1" not in x.index or other not in x.index: continue
        a1,n1=x.loc["G1","ca"],x.loc["G1","coded"]; a0,n0=x.loc[other,"ca"],x.loc[other,"coded"]
        N=n1+n0
        if n1==0 or n0==0: continue
        num+=a1*(n0-a0)/N; den+=(n1-a1)*a0/N; M1=a1+a0
        O+=a1; E+=n1*M1/N; V+=n1*n0*M1*(N-M1)/(N**2*(N-1))
    print(f"CA|coded G1 vs {other} strat mg x period: MH OR {num/den:.2f} O {O:.0f} E {E:.1f} p {stats.chi2.sf((abs(O-E)-0.5)**2/V,1):.3g}")
print(m[(m.grp=="G1")].groupby("period")[["tenders","audited","coded","ca"]].sum())
print(m[(m.grp=="G2")].groupby("period")[["tenders","audited","coded","ca"]].sum())
