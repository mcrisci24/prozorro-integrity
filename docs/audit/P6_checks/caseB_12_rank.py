"""Case B: how unusual is Oliivka among buyers under the same lot-level ge2 rule (selection check)."""
import re
from caseB_common import connect, q, QLOG
src = open("caseB_3_rates.py", encoding="utf-8").read()
CTE = re.search(r'CTE = f"""(.*?)"""', src, re.S).group(1)
B = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"; OWN = "PROZORRO.DEV.MC_V_EDR_OWNERS_LATEST"; CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
CTE = CTE.replace("{B}", B).replace("{OWN}", OWN).replace("{CON}", CON)
sql = CTE + """,
bb AS (SELECT BUYER_ID, COUNT(*) N, SUM(U_FS_A) K_ALL, SUM(U_FS_A_CAP) K_CAP FROM lf WHERE NB >= 2 GROUP BY 1)
SELECT COUNT(*) BUYERS, COUNT_IF(N >= 20) BUYERS_N20,
  COUNT_IF(N >= 20 AND K_CAP >= 1) N20_ANYCAP,
  COUNT_IF(N >= 20 AND K_CAP / N >= 3/73) N20_CAP_GE_OLIIVKA,
  COUNT_IF(N >= 20 AND K_CAP >= 3 AND K_CAP / N >= 3/73) N20_CAP_GE_OLIIVKA_K3,
  COUNT_IF(N >= 20 AND K_ALL / N >= 5/73) N20_ALL_GE_OLIIVKA,
  COUNT_IF(N >= 20 AND K_ALL / N > 5/73) N20_ALL_GT_OLIIVKA,
  COUNT_IF(N >= 20 AND K_CAP / N > 3/73) N20_CAP_GT_OLIIVKA,
  MAX(IFF(BUYER_ID='04348409', N, NULL)) OLI_N, MAX(IFF(BUYER_ID='04348409', K_CAP, NULL)) OLI_KCAP
FROM bb"""
conn, cur = connect()
try:
    q(cur, "buyer-level distribution, lot ge2", sql)
finally:
    print("QLOG", QLOG)
    conn.close()
