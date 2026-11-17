import json
from chc import connect, q, run_noresult, dump_log
from sqlparts import fav_query
qids = json.load(open("fav_qids.json"))
conn, cur = connect()
try:
    qids["half"] = run_noresult(cur, "fav cells half (even tenders)", fav_query("half"))
    json.dump(qids, open("fav_qids.json", "w"))
    q(cur, "summary half", f"""SELECT COUNT(*) tested_cells, COUNT_IF(fav) fav_cells, COUNT(DISTINCT IFF(fav, buyer||'|'||supplier, NULL)) fav_rel
       FROM TABLE(RESULT_SCAN('{qids['half']}'))""")
finally:
    dump_log(); conn.close()
