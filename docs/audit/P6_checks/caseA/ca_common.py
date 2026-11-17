import time, snowflake.connector
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 80)
LOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check2")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark peter case A check (read-only)'")
    return conn, cur
def q(cur, name, sql, params=None, cap=2000):
    s = sql.lstrip().upper()
    assert s.startswith(("SELECT", "WITH", "DESCRIBE", "SHOW")), "read-only only"
    t0 = time.perf_counter()
    cur.execute(sql, params or {})
    rows = cur.fetchmany(cap + 1)
    cols = [c[0].lower() for c in cur.description]
    dt = time.perf_counter() - t0
    LOG.append((name, cur.sfqid, round(dt, 1), len(rows)))
    print(f"\n[{name}] qid={cur.sfqid} {dt:.1f}s rows={len(rows)}", flush=True)
    if len(rows) > cap:
        raise SystemExit(f"{name}: more than {cap} rows, refusing")
    return pd.DataFrame(rows, columns=cols)
