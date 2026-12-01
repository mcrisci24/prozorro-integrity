# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Linked recurring rivals and AMCU bid-rigging decisions, by type of link (paper v1, section 6).

Universe: the 150,994 firm pairs that bid on the same lot three or more times between 31 Dec 2019 and
31 Dec 2022 (MC_COBID_RINGS_V20261029, built by pipeline/gold/firm_entry_and_rings.py).

Links, kept apart because they mean different things:
  owner      the same person is a founder or beneficial owner of both firms (EDR, 29 Sep 2026 snapshot)
  signatory  the same person is the registered signatory (head) of both firms
  mixed      the same person owns one firm and signs for the other
  parent     the same company is a founder of both firms
  contact    the two firms gave the same phone number or e-mail address in their bids on a shared tender
             (a contact used by more than five bidders is treated as an agent's and ignored)
A name counts only if it appears on at most ten firms nationally (role words stripped first), so that
common names do not create links. The register snapshot is current, not point-in-time.

Outcome: both firms appear in the AMCU register of bid-rigging decisions (snapshot MC_AMCU_DECISIONS_V20261109,
decisions dated 24 Apr 2018 to 29 Oct 2026). Stricter: both appear in the same decision (same number, body and
date), and that decision is dated after the pair first bid together. The register carries no tender identifier,
so whether a decision concerns a tender the pair contested is not observable here.

Writes PROZORRO.DEV.MC_PAPER_PAIR_LINKS_V20261201 (one row per pair) and data/gold/paper/linked_rivals.json.
Read-only on every shared object. Query ids and durations go into the JSON.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

OUT = GOLD / "paper"
TABLE = "PROZORRO.DEV.MC_PAPER_PAIR_LINKS_V20261201"
RINGS = "PROZORRO.DEV.MC_COBID_RINGS_V20261029"
OWN = "PROZORRO.DEV.MC_EDR_OWNERS_V20260929"
AMCU = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261109"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED"
CAP, SVC = 10, 5

BUILD = f"""
CREATE TABLE IF NOT EXISTS {TABLE} AS
WITH own AS (
  SELECT DISTINCT TRIM(edrpou) AS edrpou, person, IFF(role = 'signer', 'S', 'O') AS r, is_corporate
  FROM {OWN} WHERE LENGTH(person) > 2),
freq AS (SELECT person, COUNT(DISTINCT edrpou) AS n_firms FROM own GROUP BY 1),
own_c AS (SELECT o.* FROM own o JOIN freq f ON f.person = o.person WHERE f.n_firms <= {CAP}),
lk AS (
  SELECT r.firm_a, r.firm_b, oa.is_corporate AS corp, oa.r AS ra, ob.r AS rb
  FROM {RINGS} r
  JOIN own_c oa ON oa.edrpou = r.firm_a
  JOIN own_c ob ON ob.edrpou = r.firm_b AND ob.person = oa.person),
lk_agg AS (
  SELECT firm_a, firm_b,
         MAX(IFF(NOT corp AND ra = 'O' AND rb = 'O', 1, 0)) AS l_owner,
         MAX(IFF(NOT corp AND ra = 'S' AND rb = 'S', 1, 0)) AS l_signatory,
         MAX(IFF(NOT corp AND ra <> rb, 1, 0))              AS l_mixed,
         MAX(IFF(corp, 1, 0))                               AS l_parent
  FROM lk GROUP BY 1, 2),
svc_p AS (SELECT phone9 FROM {CON} WHERE phone9 IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
svc_e AS (SELECT LOWER(email) AS email FROM {CON} WHERE email IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
c AS (SELECT DISTINCT c.tid, c.edrpou,
             IFF(p.phone9 IS NULL, c.phone9, NULL) AS ph, IFF(e.email IS NULL, LOWER(c.email), NULL) AS em
      FROM {CON} c LEFT JOIN svc_p p ON p.phone9 = c.phone9 LEFT JOIN svc_e e ON e.email = LOWER(c.email)),
td AS (SELECT tid, MIN(event_date)::DATE AS d FROM {LB} GROUP BY 1),
pc AS (
  SELECT r.firm_a, r.firm_b, COUNT(DISTINCT ca.tid) AS n_contact_tenders, MIN(td.d) AS first_contact_tender
  FROM {RINGS} r
  JOIN c ca ON ca.edrpou = r.firm_a
  JOIN c cb ON cb.tid = ca.tid AND cb.edrpou = r.firm_b
  LEFT JOIN td ON td.tid = ca.tid
  WHERE ca.ph = cb.ph OR ca.em = cb.em
  GROUP BY 1, 2),
dec AS (SELECT DISTINCT TRIM(code) AS code, decision_number AS dn, body_norm AS b, TRY_TO_DATE(decision_date) AS d
        FROM {AMCU} WHERE REGEXP_LIKE(TRIM(code), '^([0-9]{{8}}|[0-9]{{10}})$')),
firm_dec AS (SELECT code, MIN(d) AS first_d, COUNT(DISTINCT dn || '|' || b || '|' || d) AS n_dec FROM dec GROUP BY 1),
joint AS (
  SELECT r.firm_a, r.firm_b, MIN(da.d) AS first_joint_decision, COUNT(DISTINCT da.dn || '|' || da.b || '|' || da.d) AS n_joint
  FROM {RINGS} r
  JOIN dec da ON da.code = r.firm_a
  JOIN dec db ON db.code = r.firm_b AND db.dn = da.dn AND db.b = da.b AND db.d = da.d
  GROUP BY 1, 2)
SELECT r.firm_a, r.firm_b, r.n_shared_lots, TRY_TO_DATE(r.first_together) AS first_together,
       COALESCE(l.l_owner, 0) AS l_owner, COALESCE(l.l_signatory, 0) AS l_signatory,
       COALESCE(l.l_mixed, 0) AS l_mixed, COALESCE(l.l_parent, 0) AS l_parent,
       IFF(pc.firm_a IS NULL, 0, 1) AS l_contact, pc.n_contact_tenders, pc.first_contact_tender,
       fa.first_d AS a_first_decision, fb.first_d AS b_first_decision,
       IFF(fa.code IS NOT NULL AND fb.code IS NOT NULL, 1, 0) AS both_named,
       IFF(fa.code IS NOT NULL OR fb.code IS NOT NULL, 1, 0) AS either_named,
       IFF(j.firm_a IS NULL, 0, 1) AS same_decision, j.first_joint_decision, j.n_joint
FROM {RINGS} r
LEFT JOIN lk_agg l ON l.firm_a = r.firm_a AND l.firm_b = r.firm_b
LEFT JOIN pc ON pc.firm_a = r.firm_a AND pc.firm_b = r.firm_b
LEFT JOIN firm_dec fa ON fa.code = r.firm_a
LEFT JOIN firm_dec fb ON fb.code = r.firm_b
LEFT JOIN joint j ON j.firm_a = r.firm_a AND j.firm_b = r.firm_b
"""

# the legacy headline set (exact register string, all roles pooled), for continuity with earlier write-ups
LEGACY = f"""
SELECT COUNT(*) AS pairs, COUNT_IF(t.both_named = 1) AS both_named, COUNT_IF(t.same_decision = 1) AS same_decision,
       COUNT_IF(t.l_owner = 1) AS owner, COUNT_IF(t.l_signatory = 1) AS signatory, COUNT_IF(t.l_mixed = 1) AS mixed,
       COUNT_IF(t.l_parent = 1) AS parent, COUNT_IF(t.l_contact = 1) AS contact
FROM PROZORRO.DEV.MC_V_STRICT_PAIRS s JOIN {TABLE} t ON t.firm_a = s.firm_a AND t.firm_b = s.firm_b"""

GROUPS = {
    "any_registry_or_contact": "(l_owner + l_signatory + l_mixed + l_parent + l_contact) > 0",
    "owner": "l_owner = 1",
    "signatory": "l_signatory = 1",
    "owner_signatory_mixed": "l_mixed = 1",
    "parent_company": "l_parent = 1",
    "contact": "l_contact = 1",
    "owner_only": "l_owner = 1 AND l_signatory + l_mixed + l_parent + l_contact = 0",
    "signatory_only": "l_signatory = 1 AND l_owner + l_mixed + l_parent + l_contact = 0",
    "contact_only": "l_contact = 1 AND l_owner + l_signatory + l_mixed + l_parent = 0",
    "registry_and_contact": "l_contact = 1 AND l_owner + l_signatory + l_mixed + l_parent > 0",
    "no_link": "(l_owner + l_signatory + l_mixed + l_parent + l_contact) = 0",
    "all": "TRUE",
}
BINS = "CASE WHEN n_shared_lots = 3 THEN '3' WHEN n_shared_lots <= 5 THEN '4-5' WHEN n_shared_lots <= 10 THEN '6-10' " \
       "WHEN n_shared_lots <= 30 THEN '11-30' ELSE '31+' END"


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def rr_ci(k1, n1, k0, n0):
    """Risk ratio with a log-scale 95% interval."""
    if min(k1, k0) == 0:
        return (np.nan, np.nan, np.nan)
    rr = (k1 / n1) / (k0 / n0)
    se = np.sqrt(1 / k1 - 1 / n1 + 1 / k0 - 1 / n0)
    return (rr, rr * np.exp(-1.96 * se), rr * np.exp(1.96 * se))


def mh_rr(strata):
    """Mantel-Haenszel risk ratio across strata [(k1, n1, k0, n0)], Greenland-Robins variance."""
    num = sum(k1 * n0 / (n1 + n0) for k1, n1, k0, n0 in strata if n1 and n0)
    den = sum(k0 * n1 / (n1 + n0) for k1, n1, k0, n0 in strata if n1 and n0)
    if not den or not num:
        return (np.nan, np.nan, np.nan)
    rr = num / den
    P = sum(((n1 * n0 * (k1 + k0) - k1 * k0 * (n1 + n0)) / (n1 + n0) ** 2) for k1, n1, k0, n0 in strata if n1 and n0)
    se = np.sqrt(P / (num * den))
    return (rr, rr * np.exp(-1.96 * se), rr * np.exp(1.96 * se))


def main():
    import snowflake.connector
    OUT.mkdir(parents=True, exist_ok=True)
    con = snowflake.connector.connect(connection_name="prozorro")
    cur = con.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    log = []

    def q(label, sql, fetch=True):
        t = time.time()
        cur.execute(sql)
        rows = cur.fetchall() if fetch else None
        cols = [c[0].lower() for c in cur.description] if fetch else None
        log.append({"step": label, "qid": cur.sfqid, "seconds": round(time.time() - t, 1)})
        print(f"-- {label}: qid {cur.sfqid}, {time.time() - t:.1f}s", flush=True)
        return pd.DataFrame(rows, columns=cols) if fetch else None

    q("build pair-link table", BUILD, fetch=False)
    chk = q("row and key check", f"SELECT COUNT(*) AS n, COUNT(DISTINCT firm_a || '|' || firm_b) AS k FROM {TABLE}")
    assert int(chk.n[0]) == 150_994 == int(chk.k[0]), chk

    res = {"universe": "150,994 pairs, 3+ shared lots, 31 Dec 2019 - 31 Dec 2022", "amcu_snapshot": AMCU,
           "edr_snapshot": OWN, "name_cap": CAP, "agent_contact_cap": SVC, "groups": {}, "strata": {}}
    base = q("unlinked baseline", f"""SELECT COUNT(*) n, COUNT_IF(both_named = 1) k_both, COUNT_IF(same_decision = 1) k_same
                                        FROM {TABLE} WHERE {GROUPS['no_link']}""").iloc[0]
    for g, cond in GROUPS.items():
        r = q(f"group {g}", f"""
            SELECT COUNT(*) AS n, COUNT_IF(both_named = 1) AS k_both, COUNT_IF(either_named = 1) AS k_either,
                   COUNT_IF(same_decision = 1) AS k_same,
                   COUNT_IF(same_decision = 1 AND first_joint_decision > first_together) AS k_same_after,
                   COUNT_IF(both_named = 1 AND LEAST(a_first_decision, b_first_decision) > first_together) AS k_both_after,
                   MEDIAN(n_shared_lots) AS med_lots
            FROM {TABLE} WHERE {cond}""").iloc[0]
        n = int(r.n)
        d = {k: int(r[k]) for k in ("n", "k_both", "k_either", "k_same", "k_same_after", "k_both_after")}
        d["median_shared_lots"] = float(r.med_lots)
        for k in ("k_both", "k_same"):
            d[k.replace("k_", "rate_")] = d[k] / n if n else None
            lo, hi = wilson(d[k], n)
            d[k.replace("k_", "ci_")] = [lo, hi]
        if g not in ("no_link", "all"):
            for k, kb in (("both", "k_both"), ("same", "k_same")):
                rr, lo, hi = rr_ci(d[kb], n, int(base[kb]), int(base.n))
                d[f"rr_{k}_vs_unlinked"] = [rr, lo, hi]
                p = stats.fisher_exact([[d[kb], n - d[kb]], [int(base[kb]), int(base.n) - int(base[kb])]])[1]
                d[f"fisher_p_{k}"] = p
        res["groups"][g] = d

    # activity strata: shared lots, compared with unlinked pairs in the same stratum
    st = q("strata", f"""
        SELECT {BINS} AS bin,
               {" , ".join(f"COUNT_IF({c}) AS n_{g}, COUNT_IF({c} AND both_named = 1) AS b_{g}, COUNT_IF({c} AND same_decision = 1) AS s_{g}"
                           for g, c in GROUPS.items() if g in ("owner", "signatory", "owner_signatory_mixed", "parent_company", "contact", "any_registry_or_contact", "no_link"))}
        FROM {TABLE} GROUP BY 1 ORDER BY 1""")
    res["strata"]["table"] = st.to_dict("records")
    for g in ("owner", "signatory", "owner_signatory_mixed", "parent_company", "contact", "any_registry_or_contact"):
        for kind, col in (("both", "b"), ("same", "s")):
            rows = [(int(x[f"{col}_{g}"]), int(x[f"n_{g}"]), int(x[f"{col}_no_link"]), int(x["n_no_link"])) for _, x in st.iterrows()]
            res["strata"][f"mh_rr_{kind}_{g}"] = mh_rr(rows)

    # timing of contacts relative to decisions; joint decisions that came before the pair first co-bid
    res["timing"] = q("timing", f"""
        SELECT COUNT_IF(same_decision = 1) AS same_pairs,
               COUNT_IF(same_decision = 1 AND first_joint_decision <= first_together) AS same_decision_before_first_cobid,
               COUNT_IF(l_contact = 1 AND same_decision = 1) AS contact_same,
               COUNT_IF(l_contact = 1 AND same_decision = 1 AND first_contact_tender < first_joint_decision) AS contact_seen_before_decision,
               MEDIAN(IFF(same_decision = 1, DATEDIFF(day, first_together, first_joint_decision), NULL)) AS med_days_cobid_to_decision
        FROM {TABLE}""").iloc[0].to_dict()
    res["legacy_188"] = q("legacy 188 set", LEGACY).iloc[0].to_dict()
    res["overlap"] = q("link overlap", f"""
        SELECT l_owner, l_signatory, l_mixed, l_parent, l_contact, COUNT(*) AS n, COUNT_IF(both_named = 1) AS both_named,
               COUNT_IF(same_decision = 1) AS same_decision
        FROM {TABLE} WHERE {GROUPS['any_registry_or_contact']} GROUP BY 1, 2, 3, 4, 5 ORDER BY n DESC""").to_dict("records")
    res["queries"] = log
    con.close()
    (OUT / "linked_rivals.json").write_text(json.dumps(res, indent=1, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)),
                                            encoding="utf-8")
    for g, d in res["groups"].items():
        print(f"{g:26s} n={d['n']:>7,} both={d['k_both']:>5} ({100*d['rate_both']:.2f}%) same={d['k_same']:>4} "
              f"({100*d['rate_same']:.2f}%) rr_both={d.get('rr_both_vs_unlinked', ['-'])[0]}")
    print("legacy", res["legacy_188"]); print("timing", res["timing"])


if __name__ == "__main__":
    main()
