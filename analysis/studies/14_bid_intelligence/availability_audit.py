# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Availability audit before the B1 v3 development comparison (dataset V20261130C, snapshot 2026-12-01).

1. Labels: training-window lots whose outcome (award, disqualification, cancellation) first became public on or after
   a training cutoff. A model fitted at that cutoff could not have known those labels, so they are excluded from that
   fit. Written to data/gold/bid/v3/late_labels_<cutoff>.parquet (tid, lot_id, available).
2. Features: for 300 random development targets (deadlines 2026-07-01 to 2026-10-31), history counts recomputed
   directly from the bids table using only outcomes public before the target's deadline, compared with the PIT table.
3. Unresolved lots at the snapshot, by deadline month.
Read-only except the local output. Writes docs/bid/B6_availability_audit.json.

    py -3.12 analysis/run.py availability_audit
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from lib.paths import GOLD  # noqa: E402

V = "V20261130C"
BIDS = f"PROZORRO.DEV.MC_BIDV2_BIDS_{V}"
PIT = f"PROZORRO.DEV.MC_BIDV2_PIT_ACTUAL_{V}"
AV = "GREATEST(avail, DATEADD(second, 1, deadline))"
DECIDED = "NOT (lot_awarded = 0 AND tender_status LIKE 'active%' AND COALESCE(lot_status, 'active') = 'active')"
DEC_P = DECIDED.replace("%", "%%")      # in statements with bound parameters a literal % must be doubled
CUTOFFS = {"dev_final_and_initial": "2026-07-01", "recalibration_fit_end": "2026-07-01"}
OUT = GOLD / "bid" / "v3"
DOC = HERE.parents[2] / "docs" / "bid" / "B6_availability_audit.json"


def main():
    import snowflake.connector
    OUT.mkdir(parents=True, exist_ok=True)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    log, res = [], {}

    def q(name, sql, params=None):
        t0 = time.time()
        cur.execute(sql, params)
        rows = cur.fetchall()
        log.append({"step": name, "qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(rows)})
        return rows, [c[0].lower() for c in cur.description]

    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
    # 1. late labels at each training cutoff (development: 2026-07-01; production, so November stays unseen: 2026-11-01)
    res["late_labels"] = {}
    for cut in ("2026-07-01", "2026-11-01"):
        rows, cols = q(f"late labels {cut}", f"""
            SELECT tid, lot_id, MIN({AV}) AS available, ANY_VALUE(lot_awarded) AS awarded
            FROM {BIDS}
            WHERE deadline >= '2022-01-01' AND deadline < %(c)s AND {DEC_P}
            GROUP BY 1, 2 HAVING MIN({AV}) >= %(c)s""", {"c": cut})
        late = pd.DataFrame(rows, columns=cols)
        late[["tid", "lot_id"]].assign(available=late["available"].astype(str)).to_parquet(OUT / f"late_labels_{cut}.parquet", index=False)
        tot, _ = q(f"lots before {cut}", f"""SELECT COUNT(DISTINCT tid, lot_id) FROM {BIDS}
            WHERE deadline >= '2022-01-01' AND deadline < %(c)s AND {DEC_P}""", {"c": cut})
        res["late_labels"][cut] = {"decided_lots_with_deadline_before_cutoff": int(tot[0][0]), "late_lots": int(len(late)),
                                   "share": len(late) / max(int(tot[0][0]), 1), "late_awarded": int((late["awarded"] == 1).sum()),
                                   "late_without_award": int((late["awarded"] != 1).sum()),
                                   "late_by_availability_month": late.assign(m=pd.to_datetime(late["available"]).dt.strftime("%Y-%m"))
                                                                    .groupby("m").size().to_dict()}
    # 2. feature recount for 300 development targets
    rows, cols = q("feature recount", f"""
        WITH t AS (SELECT tid, lot_id, bid_id, edrpou, buyer_id, cpv2, deadline, f_bids, f_wins, fb_bids, fc_bids, b_lots
                   FROM {PIT} WHERE deadline >= '2026-07-01' AND deadline < '2026-11-01'
                   ORDER BY HASH(tid, lot_id, bid_id) LIMIT 300),
        h AS (SELECT edrpou, buyer_id, cpv2, tid, lot_id, won, {AV} AS av FROM {BIDS} WHERE deadline IS NOT NULL AND {DECIDED})
        SELECT t.tid, t.bid_id, t.f_bids, t.f_wins, t.fb_bids, t.fc_bids, t.b_lots,
               (SELECT COUNT(*) FROM h WHERE h.edrpou = t.edrpou AND h.av < t.deadline) AS f_bids_re,
               (SELECT COALESCE(SUM(won), 0) FROM h WHERE h.edrpou = t.edrpou AND h.av < t.deadline) AS f_wins_re,
               (SELECT COUNT(*) FROM h WHERE h.edrpou = t.edrpou AND h.buyer_id = t.buyer_id AND h.av < t.deadline) AS fb_bids_re,
               (SELECT COUNT(*) FROM h WHERE h.edrpou = t.edrpou AND h.cpv2 = t.cpv2 AND h.av < t.deadline) AS fc_bids_re,
               (SELECT COUNT(DISTINCT tid, lot_id) FROM h WHERE h.buyer_id = t.buyer_id AND h.av < t.deadline) AS b_lots_re
        FROM t""")
    f = pd.DataFrame(rows, columns=cols)
    res["feature_recount"] = {"targets": int(len(f)), **{k: int((pd.to_numeric(f[k]) != pd.to_numeric(f[k + "_re"])).sum())
                                                          for k in ("f_bids", "f_wins", "fb_bids", "fc_bids", "b_lots")},
                              "max_abs_diff_f_bids": int((pd.to_numeric(f["f_bids"]) - pd.to_numeric(f["f_bids_re"])).abs().max())}
    # 3. unresolved lots at the snapshot
    rows, cols = q("unresolved by month", f"""
        SELECT TO_CHAR(DATE_TRUNC(month, deadline), 'YYYY-MM') AS m, COUNT(DISTINCT tid, lot_id) AS lots,
               COUNT(DISTINCT IFF(NOT {DECIDED}, tid || lot_id, NULL)) AS unresolved
        FROM {BIDS} WHERE deadline >= '2026-04-01' AND deadline < '2026-12-01' AND n_lots <= 1 GROUP BY 1 ORDER BY 1""")
    res["unresolved_at_snapshot"] = [{"month": m, "lots": int(n), "unresolved": int(u), "share": int(u) / int(n)} for m, n, u in rows]
    con.close()
    res["queries"], res["checked"] = log, time.strftime("%Y-%m-%dT%H:%M:%S")
    DOC.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "queries"}, indent=1, default=str))


if __name__ == "__main__":
    main()
