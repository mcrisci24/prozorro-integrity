import json
from chc import connect, q, run_noresult, dump_log
from sqlparts import fav_query
conn, cur = connect()
qids = {}
try:
    for scope in ("all", "comp"):
        qids[scope] = run_noresult(cur, f"fav cells {scope}", fav_query(scope))
    json.dump(qids, open("fav_qids.json", "w"))
    for scope, qid in qids.items():
        q(cur, f"summary {scope}", f"""SELECT scope, COUNT(*) tested_cells, COUNT_IF(fav) fav_cells,
            COUNT(DISTINCT IFF(fav, buyer||'|'||supplier, NULL)) fav_rel, COUNT(DISTINCT buyer||'|'||supplier) tested_rel,
            COUNT(DISTINCT IFF(fav, supplier, NULL)) fav_suppliers, COUNT(DISTINCT IFF(fav, buyer, NULL)) fav_buyers,
            COUNT(DISTINCT buyer) tested_buyers,
            COUNT_IF(share_b >= 5*COALESCE(peer_share,0)) ratio5_only, COUNT_IF(lnq < LN(0.05)) sig_only,
            COUNT_IF(fav AND COALESCE(peer_share,0) = 0) fav_peer_zero,
            MEDIAN(IFF(fav, share_b, NULL)) med_share_fav, MEDIAN(IFF(fav, k, NULL)) med_k_fav
            FROM TABLE(RESULT_SCAN('{qid}')) GROUP BY 1""")
        q(cur, f"fav by division {scope}", f"""SELECT div, COUNT_IF(fav) fav_cells, COUNT(*) tested,
            ROUND(COUNT_IF(fav)/COUNT(*),4) rate FROM TABLE(RESULT_SCAN('{qid}')) GROUP BY 1 ORDER BY 2 DESC LIMIT 12""")
finally:
    dump_log(); conn.close()
