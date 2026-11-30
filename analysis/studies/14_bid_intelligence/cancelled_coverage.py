# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Coverage of cancelled tenders after the 2026-11-30 backfill, against the source, by deadline month and procedure.

Source: data/bronze/prozorro_feed/cancelled_census.jsonl, every in-scope tender the public feed listed as cancelled
between 17 April 2026 and the nightly run's position (written by refresh_live --backfill-cancelled; deduplicated by
id, latest listing kept). Warehouse: PROZORRO.DEV.MC_FEED_TENDERS, the latest stored version of each tender.
Also counts how many restored tenders had been stored earlier in another status (feed or the BRONZE-built GOLD table)
and were cancelled later. Read-only; the census ids go into a session-temporary table.

    py -3.12 analysis/run.py cancelled_coverage
Writes docs/bid/B4_cancelled_backfill_coverage.json (once per run date) and prints the table.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from lib.paths import BRONZE  # noqa: E402

CENSUS = BRONZE / "prozorro_feed" / "cancelled_census.jsonl"
LOG = BRONZE / "prozorro_feed" / "refresh_log.jsonl"
FEED = "PROZORRO.DEV.MC_FEED_TENDERS"
GOLD_T = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
OUT = HERE.parents[2] / "docs" / "bid" / "B4_cancelled_backfill_coverage.json"


def main():
    import snowflake.connector
    c = pd.read_json(CENSUS, lines=True, dtype={"id": str})
    c = c.sort_values("dateModified").drop_duplicates("id", keep="last")
    c["month"] = pd.to_datetime(c["deadline"].str[:10], errors="coerce").dt.strftime("%Y-%m").fillna("no deadline")
    run = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if '"backfill_cancelled"' in x]
    bf = run[-1].get("backfill", {}) if run else {}
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    log = []

    def q(name, sql, params=None):
        t0 = time.time()
        cur.execute(sql, params)
        log.append({"step": name, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1)})
        return cur

    q("timeout", "ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
    q("temp table", "CREATE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_CANCELLED_CENSUS (ID STRING)")
    cur.executemany("INSERT INTO PROZORRO.DEV.MC_TMP_CANCELLED_CENSUS (ID) VALUES (%s)", [(i,) for i in c["id"]])
    rows = q("feed versions", f"""
        WITH f AS (SELECT ID, DATA:status::STRING AS st, DATE_MODIFIED, FETCHED_AT,
                          ROW_NUMBER() OVER (PARTITION BY ID ORDER BY DATE_MODIFIED DESC, FETCHED_AT DESC) AS rn
                   FROM {FEED} WHERE ID IN (SELECT ID FROM PROZORRO.DEV.MC_TMP_CANCELLED_CENSUS))
        SELECT ID, MAX(IFF(rn = 1, st, NULL)) AS latest, COUNT_IF(st = 'cancelled') AS n_cancelled,
               COUNT_IF(st <> 'cancelled') AS n_other
        FROM f GROUP BY 1""").fetchall()
    gold = q("earlier BRONZE copies", f"""SELECT DISTINCT TENDER_HASH_ID FROM {GOLD_T}
        WHERE TENDER_HASH_ID IN (SELECT ID FROM PROZORRO.DEV.MC_TMP_CANCELLED_CENSUS)""").fetchall()
    con.close()
    f = pd.DataFrame(rows, columns=["id", "latest", "n_cancelled", "n_other"])
    c = c.merge(f, on="id", how="left")
    c["present"] = c["latest"].eq("cancelled")
    c["stored_earlier_other_status"] = c["n_other"].fillna(0).gt(0) | c["id"].isin({r[0] for r in gold})
    by = (c.groupby(["month", "method"]).agg(source=("id", "size"), in_warehouse=("present", "sum"),
                                             stored_earlier_other=("stored_earlier_other_status", "sum")).reset_index())
    by["gap"] = by["source"] - by["in_warehouse"]
    out = {"checked": time.strftime("%Y-%m-%dT%H:%M:%S"), "census_rows": int(len(c)),
           "backfill_run": bf, "missing_before_backfill": bf.get("cancelled_listed", 0) - bf.get("already_stored", 0),
           "restored": bf.get("loaded"), "in_warehouse_now": int(c["present"].sum()), "gaps": int((~c["present"]).sum()),
           "gap_ids": c.loc[~c["present"], "id"].head(50).tolist(),
           "restored_that_were_stored_earlier_in_another_status": int(c["stored_earlier_other_status"].sum()),
           "by_month_procedure": by.to_dict("records"), "queries": log}
    OUT.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    pd.set_option("display.width", 200)
    print(by.pivot_table(index="month", columns="method", values=["source", "gap"], aggfunc="sum", fill_value=0).to_string())
    print(json.dumps({k: v for k, v in out.items() if k not in ("by_month_procedure", "gap_ids", "queries")}, indent=1, default=str))


if __name__ == "__main__":
    main()
