# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Reconciliation checks for paper v1 (contest counts, fitted vs raw rates, link timing, the 62 decisions).

Read-only against the two tables built for the paper and their inputs; aggregates in the warehouse. Writes
data/gold/paper/reconcile.json and data/gold/paper/decisions_to_check.csv (one row per linked pair named in a common
AMCU decision, with the tenders on which the pair bid on the same lot, for checking against the decision text).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

OUT = GOLD / "paper"
BIDS = "PROZORRO.DEV.MC_BIDV2_BIDS_V20261130C"
GOLD_T = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
CT = "PROZORRO.DEV.MC_PAPER_CONTESTS_V20261201"
PL = "PROZORRO.DEV.MC_PAPER_PAIR_LINKS_V20261201"
AMCU = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261109"
METHODS = "('aboveThreshold', 'aboveThresholdUA', 'aboveThresholdEU', 'belowThreshold')"
LINKED = "(l_owner + l_signatory + l_mixed + l_parent + l_contact) > 0"


def variant_sql(status_filter: str) -> str:
    """Res. 1178 contest counts under a bid-status rule, with and without the 'decided' filter."""
    return f"""
WITH b AS (
  SELECT tid, lot_id, bid_id, TRIM(edrpou) AS firm, TRIM(buyer_id) AS buyer, method, published, budget,
         final_amount AS p, rejected, lot_awarded, lot_n_rejected, bid_status
  FROM {BIDS}
  WHERE method IN {METHODS} AND criteria = 'lowestCost'
    AND COALESCE(budget_currency, 'UAH') = 'UAH' AND COALESCE(bid_currency, 'UAH') = 'UAH' AND budget > 0
    AND final_amount > 0 AND buyer_id IS NOT NULL AND {status_filter}
    AND published >= '2022-10-19' AND published < '2026-01-01'),
r AS (SELECT b.*, COUNT(*) OVER (PARTITION BY tid, lot_id) AS n_bids, COUNT(DISTINCT firm) OVER (PARTITION BY tid, lot_id) AS n_firms,
             ROW_NUMBER() OVER (PARTITION BY tid, lot_id ORDER BY p, bid_id) AS rk FROM b),
lots AS (SELECT tid, lot_id, ANY_VALUE(buyer) AS buyer, ANY_VALUE(method) AS method, ANY_VALUE(published) AS published,
                ANY_VALUE(budget) AS budget, MAX(n_bids) AS n_bids, MAX(n_firms) AS n_firms,
                MAX(IFF(rk = 1, firm, NULL)) AS f1, MAX(IFF(rk = 2, firm, NULL)) AS f2,
                MAX(IFF(rk = 1, p, NULL)) AS p1, MAX(IFF(rk = 2, p, NULL)) AS p2, MAX(IFF(rk = 3, p, NULL)) AS p3,
                MAX(lot_awarded) AS awarded, MAX(lot_n_rejected) AS n_rej
         FROM r GROUP BY 1, 2),
aw AS (SELECT TRIM(procurer_edrpou) AS buyer, TRIM(winning_supplier_edrpou) AS firm, date_awarded::TIMESTAMP_NTZ AS t
       FROM {GOLD_T} WHERE winning_supplier_edrpou IS NOT NULL AND date_awarded IS NOT NULL AND procurer_edrpou IS NOT NULL
       UNION ALL SELECT TRIM(buyer_id), TRIM(edrpou), active_date FROM {BIDS} WHERE won = 1 AND active_date IS NOT NULL),
fa AS (SELECT buyer, firm, MIN(t) AS first_t FROM aw GROUP BY 1, 2),
c AS (SELECT l.*, IFF(a1.first_t < l.published, 1, 0) + IFF(a2.first_t < l.published, 1, 0) AS n_inc,
             (COALESCE(l.awarded, 0) = 1 OR COALESCE(l.n_rej, 0) > 0) AS decided
      FROM lots l LEFT JOIN fa a1 ON a1.buyer = l.buyer AND a1.firm = l.f1 LEFT JOIN fa a2 ON a2.buyer = l.buyer AND a2.firm = l.f2
      WHERE l.n_bids >= 2 AND l.f1 <> l.f2 AND l.p1 < l.p2 AND (l.p3 IS NULL OR l.p2 < l.p3) AND LN(l.p2 / l.p1) <= 0.5)
SELECT COUNT_IF(n_inc = 1) AS mixed_all, COUNT_IF(n_inc = 1 AND decided) AS mixed_decided,
       COUNT_IF(n_inc = 1 AND n_bids = n_firms) AS mixed_one_bid_per_firm,
       COUNT_IF(n_inc = 1 AND n_bids = n_firms AND decided) AS mixed_one_bid_decided,
       COUNT_IF(n_inc = 1 AND n_bids = n_firms AND decided AND budget >= 1000) AS mixed_decided_budget_1000,
       COUNT_IF(n_inc = 1 AND method = 'belowThreshold') AS mixed_simplified,
       COUNT_IF(n_inc = 1 AND n_bids = n_firms AND decided AND published < '2025-01-01') AS mixed_decided_to_2024
FROM c"""


def main():
    import snowflake.connector
    OUT.mkdir(parents=True, exist_ok=True)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    log, res = [], {}

    def q(label, sql):
        t = time.time()
        cur.execute(sql)
        d = cur.fetch_pandas_all()
        d.columns = [c.lower() for c in d.columns]
        log.append({"step": label, "qid": cur.sfqid, "seconds": round(time.time() - t, 1), "rows": len(d)})
        print(f"-- {label}: qid {cur.sfqid}, {time.time() - t:.1f}s", flush=True)
        return d

    # 1. contest counts under alternative rules
    res["status_mix"] = q("bid statuses in scope", f"""
        SELECT bid_status, COUNT(*) AS bids FROM {BIDS}
        WHERE method IN {METHODS} AND criteria = 'lowestCost' AND published >= '2022-10-19' AND published < '2026-01-01'
        GROUP BY 1 ORDER BY 2 DESC""").to_dict("records")
    res["variant_evaluated_bids"] = q("variant: evaluated bids only", variant_sql("bid_status IN ('active', 'unsuccessful')")).iloc[0].to_dict()
    res["variant_all_bids"] = q("variant: every non-deleted bid", variant_sql("TRUE")).iloc[0].to_dict()

    # 2. raw rates within the main bandwidth, next to the fitted intercepts
    res["raw_rates_h0031"] = q("raw rates within 3.1%", f"""
        WITH m AS (SELECT IFF(inc1 = 1, LN(p1 / p2), LN(p2 / p1)) AS x, COALESCE(d1, 0) AS y FROM {CT}
                   WHERE period = 'res1178' AND one_bid_per_firm AND two_firms AND no_tie AND gap <= 0.5 AND decided AND inc1 + inc2 = 1)
        SELECT IFF(x >= 0, 'outsider_cheapest', 'incumbent_cheapest') AS side, COUNT(*) AS n, SUM(y) AS disqualified, AVG(y) AS rate,
               SUM((1 - ABS(x) / 0.031) * y) / SUM(1 - ABS(x) / 0.031) AS kernel_weighted_rate
        FROM m WHERE ABS(x) < 0.031 GROUP BY 1 ORDER BY 1""").to_dict("records")

    # 3. when each link was observable
    res["link_timing"] = q("link timing", f"""
        SELECT COUNT_IF({LINKED}) AS linked_pairs,
               COUNT_IF(l_contact = 1) AS contact_pairs,
               COUNT_IF(l_contact = 1 AND first_contact_tender <= first_together) AS contact_at_or_before_first_cobid,
               COUNT_IF(l_contact = 1 AND first_contact_tender <= '2022-12-31') AS contact_within_cobid_window,
               COUNT_IF(l_contact = 1 AND first_contact_tender > '2022-12-31') AS contact_first_seen_2023_or_later,
               MEDIAN(IFF(l_contact = 1, DATEDIFF(day, first_together, first_contact_tender), NULL)) AS contact_median_days_after_first_cobid,
               COUNT_IF(l_contact = 1 AND same_decision = 1) AS contact_same,
               COUNT_IF(l_contact = 1 AND same_decision = 1 AND first_contact_tender < first_joint_decision) AS contact_same_seen_before_decision,
               COUNT_IF(l_contact = 1 AND same_decision = 1 AND first_contact_tender <= first_together) AS contact_same_seen_at_first_cobid,
               COUNT_IF(l_contact = 1 AND both_named = 1) AS contact_both,
               COUNT_IF(l_contact = 1 AND both_named = 1 AND first_contact_tender < LEAST(a_first_decision, b_first_decision)) AS contact_both_seen_before_first_decision,
               COUNT_IF((l_owner + l_signatory + l_mixed + l_parent) > 0) AS register_pairs,
               COUNT_IF((l_owner + l_signatory + l_mixed + l_parent) > 0 AND same_decision = 1) AS register_same,
               COUNT_IF((l_owner + l_signatory + l_mixed + l_parent) > 0 AND same_decision = 1 AND first_joint_decision < '2026-09-29') AS register_same_decided_before_snapshot,
               COUNT_IF((l_owner + l_signatory + l_mixed + l_parent) > 0 AND both_named = 1) AS register_both,
               COUNT_IF(same_decision = 1 AND first_joint_decision > first_together) AS all_same_after_first_cobid,
               COUNT_IF(same_decision = 1) AS all_same
        FROM {PL}""").iloc[0].to_dict()

    # 4. the 51 pairs whose links all run through a signatory
    res["signatory_only_51"] = q("signatory-only pairs", f"""
        SELECT COUNT(*) AS pairs, COUNT_IF(both_named = 1) AS both_any_decision, COUNT_IF(same_decision = 1) AS both_same_decision,
               COUNT_IF(either_named = 1) AS at_least_one_named, COUNT_IF(l_mixed = 1) AS also_owner_of_one,
               MEDIAN(n_shared_lots) AS median_shared_lots
        FROM {PL} WHERE l_signatory = 1 AND l_owner = 0 AND l_parent = 0 AND l_contact = 0""").iloc[0].to_dict()

    # 5. the decisions naming both firms of a linked pair, with the pair's shared tenders
    dec = q("linked pairs x common decisions", f"""
        WITH lp AS (SELECT * FROM {PL} WHERE {LINKED}),
        d AS (SELECT TRIM(code) AS code, LOWER(REGEXP_REPLACE(decision_number, '[№[:space:]]', '')) AS dn, decision_date AS dd,
                     ANY_VALUE(decision_number) AS shown_number, ANY_VALUE(amcu_body) AS body
              FROM {AMCU} GROUP BY 1, 2, 3)
        SELECT lp.firm_a, lp.firm_b, lp.l_owner, lp.l_signatory, lp.l_mixed, lp.l_parent, lp.l_contact,
               lp.first_together, lp.first_contact_tender, da.shown_number AS decision_number, da.body, da.dd AS decision_date
        FROM lp JOIN d da ON da.code = lp.firm_a
        JOIN d db ON db.code = lp.firm_b AND db.dn = da.dn AND db.dd = da.dd
        ORDER BY da.dd, da.dn""")
    tend = q("shared tenders of those pairs", f"""
        WITH lp AS (SELECT DISTINCT firm_a, firm_b FROM {PL} WHERE {LINKED}),
        x AS (SELECT DISTINCT tid, lot_id, tender_id, TRIM(edrpou) AS e, deadline FROM {BIDS})
        SELECT lp.firm_a, lp.firm_b, COUNT(DISTINCT xa.tender_id) AS shared_tenders, MIN(xa.deadline) AS first_shared_deadline,
               MAX(xa.deadline) AS last_shared_deadline,
               LISTAGG(DISTINCT xa.tender_id, ' ') WITHIN GROUP (ORDER BY xa.tender_id) AS tender_ids
        FROM lp JOIN x xa ON xa.e = lp.firm_a JOIN x xb ON xb.tid = xa.tid AND xb.lot_id = xa.lot_id AND xb.e = lp.firm_b
        GROUP BY 1, 2""")
    names = q("firm names", """SELECT edrpou, ANY_VALUE(name) AS name FROM PROZORRO.DEV.MC_V_EDR_ENTITIES_LATEST GROUP BY 1""")
    con.close()
    nm = dict(zip(names.edrpou, names.name))
    d = dec.merge(tend, on=["firm_a", "firm_b"], how="left")
    d["name_a"], d["name_b"] = d.firm_a.map(nm), d.firm_b.map(nm)
    d["link"] = d.apply(lambda r: "+".join(k for k, c in (("owner", "l_owner"), ("signatory", "l_signatory"),
                                                           ("owner-signatory", "l_mixed"), ("parent", "l_parent"),
                                                           ("contact", "l_contact")) if r[c] == 1), axis=1)
    d["decision_names_both_firms"] = "yes (register)"
    d["decision_identifies_shared_tender"] = "not checked: decision text not read"
    cols = ["decision_number", "body", "decision_date", "firm_a", "name_a", "firm_b", "name_b", "link", "first_together",
            "first_contact_tender", "shared_tenders", "first_shared_deadline", "last_shared_deadline",
            "decision_names_both_firms", "decision_identifies_shared_tender", "tender_ids"]
    d[cols].to_csv(OUT / "decisions_to_check.csv", index=False, encoding="utf-8-sig")
    res["decisions"] = {"pair_decision_rows": int(len(d)), "distinct_decisions": int(d.assign(k=d.decision_number.str.replace("№", "").str.replace(r"\s", "", regex=True).str.lower())[["k", "decision_date"]].drop_duplicates().shape[0]),
                        "pairs": int(d[["firm_a", "firm_b"]].drop_duplicates().shape[0]),
                        "pairs_without_shared_tender_in_bid_table": int(d.shared_tenders.isna().sum()),
                        "decision_rows_before_first_shared_deadline": int((pd.to_datetime(d.decision_date) < pd.to_datetime(d.first_shared_deadline)).sum())}
    res["queries"] = log
    (OUT / "reconcile.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "queries"}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
