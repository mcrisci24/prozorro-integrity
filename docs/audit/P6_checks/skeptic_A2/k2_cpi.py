from k_common import connect, q, dump_log
conn, cur = connect()
try:
    for t in ["PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY", "PROZORRO.BUNCHING.CPI_UKRAINE_MONTHLY"]:
        r = q(cur, "describe " + t, f"DESCRIBE TABLE {t}", show=0)
        print([x["name"] + ":" + x["type"][:14] for x in r])
    q(cur, "cpi rows sample", "SELECT * FROM PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY ORDER BY 1 LIMIT 3")
    q(cur, "cpi rows around dec-2021/dec-2023", "SELECT * FROM PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY ORDER BY 1 DESC LIMIT 3")
    q(cur, "two tables identical?", """SELECT (SELECT COUNT(*) FROM (SELECT * FROM PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY MINUS SELECT * FROM PROZORRO.BUNCHING.CPI_UKRAINE_MONTHLY)) a_minus_b,
      (SELECT COUNT(*) FROM (SELECT * FROM PROZORRO.BUNCHING.CPI_UKRAINE_MONTHLY MINUS SELECT * FROM PROZORRO.DETECTION.CPI_UKRAINE_MONTHLY)) b_minus_a""")
finally:
    dump_log(); conn.close()
