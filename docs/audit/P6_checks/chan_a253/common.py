import time, snowflake.connector
LOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark peter channel check (read-only)'")
    return conn, cur
def q(cur, name, sql, cap=2000):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchmany(cap + 1)
    cols = [c[0].lower() for c in cur.description]
    dt = time.perf_counter() - t0
    LOG.append((name, cur.sfqid, round(dt, 1), len(rows)))
    print(f"[{name}] qid={cur.sfqid} {dt:.1f}s rows={len(rows)}", flush=True)
    if len(rows) > cap:
        raise SystemExit(f"{name}: more than {cap} rows, refusing")
    import pandas as pd
    return pd.DataFrame(rows, columns=cols)
