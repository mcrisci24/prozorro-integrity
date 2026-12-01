# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Same-decision test with a normalized decision key (paper v1 reconciliation).

The register spells the issuing body several ways ("східного міжобласного тв", "східного мтв") and sometimes writes
the number with "№". The key used in linked_rivals.py (number, body, date) can therefore split one decision in two:
it overcounts distinct decisions and can miss a pair whose two firms were filed under different spellings. Here the
key is the decision number with "№", spaces and case removed, plus the decision date; the body is ignored.
Writes data/gold/paper/same_decision_key.json. Read-only.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

PL = "PROZORRO.DEV.MC_PAPER_PAIR_LINKS_V20261201"
AMCU = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261109"
KEY = "LOWER(REGEXP_REPLACE(decision_number, '[№[:space:]]', '')) || '|' || decision_date"   # [:space:]: Snowflake ignores \s here
GROUPS = {
    "any_link": "(l_owner + l_signatory + l_mixed + l_parent + l_contact) > 0",
    "owner": "l_owner = 1", "signatory": "l_signatory = 1", "owner_signatory_mixed": "l_mixed = 1",
    "parent_company": "l_parent = 1", "contact": "l_contact = 1",
    "register_link": "(l_owner + l_signatory + l_mixed + l_parent) > 0",
    "signatory_only_51": "l_signatory = 1 AND l_owner = 0 AND l_parent = 0 AND l_contact = 0",
    "no_link": "(l_owner + l_signatory + l_mixed + l_parent + l_contact) = 0", "all": "TRUE"}


def main():
    import snowflake.connector
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1800")
    res, log = {}, []

    def q(label, sql):
        t = time.time()
        cur.execute(sql)
        rows = cur.fetchall()
        cols = [c[0].lower() for c in cur.description]
        log.append({"step": label, "qid": cur.sfqid, "seconds": round(time.time() - t, 1)})
        return [dict(zip(cols, r)) for r in rows]

    res["register"] = q("distinct decisions", f"""
        SELECT COUNT(DISTINCT decision_number || '|' || body_norm || '|' || decision_date) AS key_number_body_date,
               COUNT(DISTINCT {KEY}) AS key_normalized_number_date FROM {AMCU}""")[0]
    sel = ", ".join(f"COUNT_IF({c}) AS n_{g}, COUNT_IF({c} AND j.firm_a IS NOT NULL) AS s_{g}, "
                    f"COUNT_IF({c} AND p.same_decision = 1) AS old_{g}" for g, c in GROUPS.items())
    row = q("same decision, normalized key", f"""
        WITH d AS (SELECT DISTINCT TRIM(code) AS code, {KEY} AS k, TRY_TO_DATE(decision_date) AS dd FROM {AMCU}
                   WHERE REGEXP_LIKE(TRIM(code), '^([0-9]{{8}}|[0-9]{{10}})$')),
        j AS (SELECT p.firm_a, p.firm_b, MIN(da.dd) AS first_joint, COUNT(DISTINCT da.k) AS n_joint
              FROM {PL} p JOIN d da ON da.code = p.firm_a JOIN d db ON db.code = p.firm_b AND db.k = da.k GROUP BY 1, 2)
        SELECT {sel},
               COUNT_IF(j.firm_a IS NOT NULL AND j.first_joint <= p.first_together) AS joint_on_or_before_first_cobid,
               COUNT_IF(j.firm_a IS NOT NULL AND (p.l_owner + p.l_signatory + p.l_mixed + p.l_parent + p.l_contact) > 0) AS linked_joint_pairs
        FROM {PL} p LEFT JOIN j ON j.firm_a = p.firm_a AND j.firm_b = p.firm_b""")[0]
    res["groups"] = {g: {"pairs": int(row[f"n_{g}"]), "same_decision_normalized": int(row[f"s_{g}"]),
                         "same_decision_v1_key": int(row[f"old_{g}"])} for g in GROUPS}
    res["joint_on_or_before_first_cobid"] = int(row["joint_on_or_before_first_cobid"])
    res["linked_decisions"] = q("decisions naming both firms of a linked pair", f"""
        WITH d AS (SELECT DISTINCT TRIM(code) AS code, {KEY} AS k FROM {AMCU}),
        lp AS (SELECT firm_a, firm_b FROM {PL} WHERE (l_owner + l_signatory + l_mixed + l_parent + l_contact) > 0)
        SELECT COUNT(DISTINCT da.k) AS distinct_decisions, COUNT(DISTINCT lp.firm_a || lp.firm_b) AS pairs,
               COUNT(*) AS pair_decision_rows
        FROM lp JOIN d da ON da.code = lp.firm_a JOIN d db ON db.code = lp.firm_b AND db.k = da.k""")[0]
    bins = ("CASE WHEN p.n_shared_lots = 3 THEN '3' WHEN p.n_shared_lots <= 5 THEN '4-5' WHEN p.n_shared_lots <= 10 "
            "THEN '6-10' WHEN p.n_shared_lots <= 30 THEN '11-30' ELSE '31+' END")
    strata_groups = ("any_link", "owner", "signatory", "owner_signatory_mixed", "parent_company", "contact", "register_link")
    cnt = ", ".join(f"COUNT_IF({GROUPS[g]}) AS n_{g}, COUNT_IF({GROUPS[g]} AND j.firm_a IS NOT NULL) AS s_{g}"
                    for g in strata_groups + ("no_link",))
    strata = q("strata, normalized key", f"""
        WITH d AS (SELECT DISTINCT TRIM(code) AS code, {KEY} AS k FROM {AMCU}),
        j AS (SELECT DISTINCT p.firm_a, p.firm_b FROM {PL} p JOIN d da ON da.code = p.firm_a
              JOIN d db ON db.code = p.firm_b AND db.k = da.k)
        SELECT {bins} AS bin, {cnt}
        FROM {PL} p LEFT JOIN j ON j.firm_a = p.firm_a AND j.firm_b = p.firm_b GROUP BY 1""")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from linked_rivals import mh_rr, rr_ci, wilson
    res["strata"] = strata
    k0, n0 = res["groups"]["no_link"]["same_decision_normalized"], res["groups"]["no_link"]["pairs"]
    for g in strata_groups:
        rows = [(int(r[f"s_{g}"]), int(r[f"n_{g}"]), int(r["s_no_link"]), int(r["n_no_link"])) for r in strata]
        k, n = res["groups"][g]["same_decision_normalized"], res["groups"][g]["pairs"]
        res["groups"][g].update(rate=k / n, wilson=list(wilson(k, n)), rr_crude=list(rr_ci(k, n, k0, n0)), rr_mh=list(mh_rr(rows)))
    res["groups"]["no_link"].update(rate=k0 / n0, wilson=list(wilson(k0, n0)))
    res["queries"] = log
    con.close()
    (GOLD / "paper" / "same_decision_key.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "queries"}, indent=1, default=str))


if __name__ == "__main__":
    main()
