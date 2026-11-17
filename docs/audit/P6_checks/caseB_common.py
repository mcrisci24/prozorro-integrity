import time, snowflake.connector
QLOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check2")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark peter case B check (read-only)'")
    return conn, cur
def q(cur, label, sql, params=None, cap=2000, show=True, maxshow=60):
    t = time.time()
    cur.execute(sql, params or {})
    rows = cur.fetchmany(cap + 1)
    cols = [d[0] for d in cur.description]
    dt = time.time() - t
    QLOG.append((label, cur.sfqid, round(dt, 1), len(rows)))
    print(f"\n### {label}  qid={cur.sfqid}  {dt:.1f}s  rows={len(rows)}", flush=True)
    if len(rows) > cap:
        raise SystemExit(f"{label}: more than {cap} rows, refusing")
    if show:
        print(" | ".join(cols))
        for r in rows[:maxshow]:
            print(" | ".join(str(x) for x in r))
    return cols, rows
