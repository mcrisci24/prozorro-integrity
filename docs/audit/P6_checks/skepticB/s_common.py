import time, snowflake.connector
QLOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check2")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    cur.execute("ALTER SESSION SET QUERY_TAG = 'skeptic case B re-derivation (read-only)'")
    return conn, cur
def q(cur, label, sql, cap=2000):
    t = time.time()
    cur.execute(sql)
    rows = cur.fetchmany(cap + 1)
    cols = [d[0] for d in cur.description]
    dt = time.time() - t
    QLOG.append((label, cur.sfqid, round(dt, 1), len(rows)))
    print(f"[q] {label} qid={cur.sfqid} {dt:.1f}s rows={len(rows)}", flush=True)
    if len(rows) > cap:
        raise SystemExit(f"{label}: more than {cap} rows, refusing")
    return [dict(zip(cols, r)) for r in rows]
