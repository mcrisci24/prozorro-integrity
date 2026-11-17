import time, snowflake.connector, pandas as pd
LOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check2")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    cur.execute("ALTER SESSION SET QUERY_TAG = 'mark peter channel check 2 (read-only)'")
    return conn, cur
def q(cur, name, sql, cap=2000, show=True):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchmany(cap + 1)
    cols = [c[0].lower() for c in cur.description]
    dt = time.perf_counter() - t0
    LOG.append((name, cur.sfqid, round(dt, 1), len(rows)))
    print(f"\n### [{name}] qid={cur.sfqid} {dt:.1f}s rows={len(rows)}", flush=True)
    if len(rows) > cap:
        raise SystemExit(f"{name}: more than {cap} rows, refusing")
    df = pd.DataFrame(rows, columns=cols)
    if show:
        with pd.option_context("display.width", 250, "display.max_columns", 50, "display.max_rows", 300):
            print(df.to_string(index=False))
    return df
def run_noresult(cur, name, sql):
    """Execute a query whose result stays in the warehouse result cache (fetch nothing)."""
    t0 = time.perf_counter()
    cur.execute(sql)
    dt = time.perf_counter() - t0
    LOG.append((name, cur.sfqid, round(dt, 1), cur.rowcount))
    print(f"\n### [{name}] qid={cur.sfqid} {dt:.1f}s rowcount={cur.rowcount} (not fetched)", flush=True)
    return cur.sfqid
def dump_log():
    print("\nQUERY LOG")
    for r in LOG: print("  ", r)
