# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""When each link was observable, relative to the first joint bid and the joint AMCU decision (normalized key).

Contact links are dated by the first shared tender in which both firms gave the same phone or e-mail; register links
(owner, signatory, parent) are known only as of the EDR snapshot of 29 Sep 2026. Writes data/gold/paper/link_timing.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402
from same_decision_key import AMCU, KEY, PL  # noqa: E402

REG = "(p.l_owner + p.l_signatory + p.l_mixed + p.l_parent) > 0"
ANY = "(p.l_owner + p.l_signatory + p.l_mixed + p.l_parent + p.l_contact) > 0"
SQL = f"""
WITH d AS (SELECT DISTINCT TRIM(code) AS code, {KEY} AS k, TRY_TO_DATE(decision_date) AS dd FROM {AMCU}),
j AS (SELECT p.firm_a, p.firm_b, MIN(da.dd) AS first_joint FROM {PL} p
      JOIN d da ON da.code = p.firm_a JOIN d db ON db.code = p.firm_b AND db.k = da.k GROUP BY 1, 2)
SELECT COUNT_IF({ANY}) AS linked_same, COUNT_IF(p.l_contact = 1) AS contact_same,
       COUNT_IF(p.l_contact = 1 AND p.first_contact_tender < j.first_joint) AS contact_seen_before_decision,
       COUNT_IF(p.l_contact = 1 AND p.first_contact_tender <= p.first_together) AS contact_seen_by_first_cobid,
       COUNT_IF({REG}) AS register_same, COUNT_IF({REG} AND j.first_joint < '2026-09-29') AS register_decided_before_edr_snapshot,
       COUNT_IF({REG} AND p.l_contact = 1) AS register_and_contact_same,
       COUNT_IF(j.first_joint <= p.first_together) AS joint_on_or_before_first_cobid, COUNT(*) AS all_same,
       MEDIAN(IFF({ANY}, DATEDIFF(day, p.first_together, j.first_joint), NULL)) AS linked_median_days,
       PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY IFF({ANY}, DATEDIFF(day, p.first_together, j.first_joint), NULL)) AS linked_p25,
       PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY IFF({ANY}, DATEDIFF(day, p.first_together, j.first_joint), NULL)) AS linked_p75
FROM {PL} p JOIN j ON j.firm_a = p.firm_a AND j.firm_b = p.firm_b"""
ALL_CONTACT = f"""
SELECT COUNT(*) AS contact_pairs, COUNT_IF(first_contact_tender <= first_together) AS seen_by_first_cobid,
       COUNT_IF(first_contact_tender <= '2022-12-31') AS seen_within_cobid_window,
       COUNT_IF(first_contact_tender > '2022-12-31') AS first_seen_2023_or_later, COUNT_IF(first_contact_tender IS NULL) AS undated
FROM {PL} WHERE l_contact = 1"""


def main():
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")
    out = {}
    overlap = f"""
WITH d AS (SELECT DISTINCT TRIM(code) AS code, {KEY} AS k FROM {AMCU}),
j AS (SELECT DISTINCT p.firm_a, p.firm_b FROM {PL} p JOIN d da ON da.code = p.firm_a JOIN d db ON db.code = p.firm_b AND db.k = da.k)
SELECT p.l_owner, p.l_signatory, p.l_mixed, p.l_parent, p.l_contact, COUNT(*) AS n, COUNT_IF(p.both_named = 1) AS both_named,
       COUNT_IF(j.firm_a IS NOT NULL) AS same_decision
FROM {PL} p LEFT JOIN j ON j.firm_a = p.firm_a AND j.firm_b = p.firm_b
WHERE {ANY.replace('p.', 'p.')} GROUP BY 1, 2, 3, 4, 5 ORDER BY n DESC"""
    cur.execute(overlap)
    cols = [c[0].lower() for c in cur.description]
    out["overlap_normalized"] = {"rows": [dict(zip(cols, r)) for r in cur.fetchall()], "qid": cur.sfqid}
    for name, sql in (("same_decision_pairs", SQL), ("all_contact_pairs", ALL_CONTACT)):
        t = time.time()
        cur.execute(sql)
        cols = [c[0].lower() for c in cur.description]
        out[name] = dict(zip(cols, cur.fetchone()))
        out[name].update(qid=cur.sfqid, seconds=round(time.time() - t, 1))
    con.close()
    (GOLD / "paper" / "link_timing.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
