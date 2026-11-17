import sys, time
sys.stdout.reconfigure(encoding="utf-8")
import snowflake.connector
QLOG = []
def connect():
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_peter_check2")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    return conn, cur
def q(cur, label, sql, params=None, cap=2000, show=40):
    s = sql.lstrip().upper()
    assert s.startswith(("SELECT", "WITH", "DESCRIBE", "SHOW")), "read-only"
    t = time.perf_counter(); cur.execute(sql, params or {}); rows = cur.fetchmany(cap + 1)
    dt = time.perf_counter() - t
    if len(rows) > cap: raise SystemExit(f"{label}: over cap")
    cols = [d[0].lower() for d in cur.description]
    QLOG.append((label, cur.sfqid, round(dt, 1)))
    print(f"\n### {label} qid={cur.sfqid} {dt:.1f}s rows={len(rows)}")
    print(" | ".join(cols))
    for r in rows[:show]: print(" | ".join("" if x is None else str(x) for x in r))
    return [dict(zip(cols, r)) for r in rows]
def dump_log():
    print("\nQUERY LOG")
    for l, qid, dt in QLOG: print(f"{qid}  {dt:>5}s  {l}")
