import json
from scipy.stats import beta
R = {(r["UNIT"], r["VER"], r["SCOPE"]): r for r in json.load(open("caseB_rates.json", encoding="utf-8"))}
def cp(k, n):
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return lo, hi
rules = [("U_FS_A", "director/founder key OR same-tender bid address, uncapped"),
         ("U_FS_A_CAP", "same, capped (key <=10 cos & >=12 letters; address <=5 bidders)"),
         ("P_ANY", "any EDR role key, uncapped (Peter A3-style 'common owner')"),
         ("P_ANY_CAP", "any EDR role key, capped")]
for unit, ver in [("lot", "eq2"), ("lot", "ge2"), ("pair", "ge2")]:
    o = R[(unit, ver, "oliivka")]; nat = R[(unit, ver, "national_excl_oliivka")]
    for f, d in rules:
        k, n = int(o[f]), int(o["N"]); K, N = int(nat[f]), int(nat["N"])
        lo, hi = cp(k, n); Lo, Hi = cp(K, N)
        ratio = (k / n) / (K / N) if K else float("nan")
        print(f"{unit:4} {ver} {f:11} Oliivka {k}/{n} = {100*k/n:.2f}% [{100*lo:.2f}, {100*hi:.2f}]  "
              f"national {K}/{N} = {100*K/N:.4f}% [{100*Lo:.4f}, {100*Hi:.4f}]  ratio {ratio:.1f}x  ratio CI [{(lo)/(K/N):.1f}, {hi/(K/N):.1f}]")
print("Peter-style mixed units: Oliivka lot ge2 capped 3/73 vs national pair ge2 P_ANY_CAP:",
      round((3/73) / (int(R[('pair','ge2','national_excl_oliivka')]['P_ANY_CAP'])/int(R[('pair','ge2','national_excl_oliivka')]['N'])), 1))
for k, n in [(3, 52), (6, 104), (9, 156)]:
    print(k, n, round(100 * k / n, 3))
