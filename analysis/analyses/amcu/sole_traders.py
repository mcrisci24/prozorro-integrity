# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Sole traders (ФОП) in Prozorro: who they are, who they are linked to, who subcontracts to whom.

Raised after the 5 November work: the subcontract test matched rivals by an 8-digit company
code or a quoted company name, and a sole trader has neither. A sole trader bids under a
10-digit personal tax number (РНОКПП) and a name like "ФОП Іваненко Іван Іванович", so they
were invisible to it, and so were chains (the named subcontractor passing work on again).

Sources, all public:
  * Prozorro bids (MC_V_LOT_BIDS_UNMASKED): a 10-digit identifier marks a sole trader.
  * Bid contact details (MC_BID_CONTACTS_V20261106, build_bid_contacts.py): phone, email,
    contact person. A phone or email used by more than 5 different bidders anywhere is
    treated as a tender agent's or accountant's and ignored.
  * The state register of sole traders (MC_FOP_REGISTER_V20261106, parse_fop_register.py):
    status, registration and termination dates, matched by full name.
  * The company owner register (MC_EDR_OWNERS_V20260929): founders and directors by name.

  A. Who the sole traders are, pre-war and wartime.
  B. Register checks: registered just before the first bid, winning after termination,
     closing soon after the last win.
  C. Bidders on the same lot with the same phone or email: company-company, company-sole
     trader, sole trader-sole trader. Validated against the 188 ownership pairs and AMCU.
  D. A sole trader bidding against a company it founded or runs, or whose bid lists the
     sole trader as its contact person.
  E. Subcontracting: winners naming a sole-trader rival (by code, full name, or surname
     and initials); every code in every declaration as a who-names-whom network, with
     chains (W names S, S names T) and reciprocal naming (W names S, S names W).

Outputs in data/gold/: sole_traders.txt (summary), sole_trader_links.csv (one row per linked
pair of bidders, codes and counts only).

    py -3.12 analysis/run.py sole_traders     needs build_lot_bids, build_bid_contacts,
                                              parse_fop_register
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402
from subcontract_links import NEGATIVE  # noqa: E402

import time

import pandas as pd
import snowflake.connector
from scipy.stats import fisher_exact

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
REG = "PROZORRO.DEV.MC_FOP_REGISTER_V20261106"
OWN = "PROZORRO.DEV.MC_EDR_OWNERS_V20260929"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
AMCU = "PROZORRO.DEV.MC_V_AMCU_FIRMS"
INVASION = "2022-02-24"
SVC = 5                          # a contact shared by more bidders than this is an agent's
FOP = "'^[0-9]{10}$'"
VALID = "'^([0-9]{8}|[0-9]{10})$'"
KEY = "'[^А-ЯІЇЄҐA-Z]'"          # name key: letters only, so spacing and apostrophes cannot matter

SQL_A = f"""
SELECT IFF(event_date < '{INVASION}', 'prewar', 'war') AS period,
       IFF(REGEXP_LIKE(edrpou, {FOP}), 'sole trader', 'company') AS kind,
       COUNT(DISTINCT edrpou) AS bidders, COUNT(*) AS bids,
       COUNT_IF(winner = edrpou) AS wins,
       COUNT_IF(winner = edrpou AND n_bidders >= 2) AS contested_wins,
       MEDIAN(IFF(winner = edrpou, award_amount, NULL)) AS median_award
FROM {LB} WHERE REGEXP_LIKE(edrpou, {VALID}) GROUP BY 1, 2 ORDER BY 1, 2
"""

SQL_B = f"""
WITH fb AS (SELECT edrpou, MIN(event_date)::DATE AS first_bid,
                   MAX(IFF(winner = edrpou, event_date, NULL))::DATE AS last_win
            FROM {LB} WHERE REGEXP_LIKE(edrpou, {FOP}) GROUP BY 1)
SELECT COUNT(*) AS sole_traders,
       COUNT_IF(r.name_norm IS NOT NULL) AS full_name,
       COUNT_IF(r.n_records = 1) AS one_record,
       COUNT_IF(r.n_records = 0 AND r.name_norm IS NOT NULL) AS not_found,
       COUNT_IF(r.n_records > 1) AS several,
       COUNT_IF(r.n_records = 1 AND DATEDIFF('day', r.reg_date, fb.first_bid) BETWEEN 0 AND 30) AS reg_30,
       COUNT_IF(r.n_records = 1 AND DATEDIFF('day', r.reg_date, fb.first_bid) BETWEEN 0 AND 90) AS reg_90,
       COUNT_IF(r.n_records = 1 AND r.status = 'припинено') AS terminated,
       COUNT_IF(r.n_records = 1 AND r.term_date IS NOT NULL AND fb.last_win IS NOT NULL
                AND DATEDIFF('day', fb.last_win, r.term_date) BETWEEN 0 AND 180) AS closed_180
FROM fb JOIN {REG} r ON r.edrpou = fb.edrpou
"""

SQL_B2 = f"""
SELECT COUNT(DISTINCT l.edrpou) AS sole_traders, COUNT(*) AS lots,
       SUM(l.award_amount) AS value, MEDIAN(l.award_amount) AS median_award,
       MEDIAN(DATEDIFF('day', r.term_date, l.event_date)) AS median_days_after
FROM {LB} l JOIN {REG} r ON r.edrpou = l.edrpou AND r.n_records = 1
WHERE l.winner = l.edrpou AND r.term_date IS NOT NULL
  AND l.event_date::DATE > DATEADD('day', 30, r.term_date)
"""

# every pair of bidders on the same lot, with their contacts; kept for C, D and the CSV
SQL_PAIRS = f"""
CREATE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_LOT_PAIRS AS
WITH svc_p AS (SELECT phone9 FROM {CON} WHERE phone9 IS NOT NULL
               GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
svc_e AS (SELECT email FROM {CON} WHERE email IS NOT NULL
          GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > {SVC}),
c AS (SELECT c.tid, c.edrpou,
             IFF(p.phone9 IS NULL, c.phone9, NULL) AS phone9,
             IFF(e.email IS NULL, c.email, NULL) AS email,
             REGEXP_REPLACE(c.contact_name, {KEY}, '') AS ckey
      FROM {CON} c LEFT JOIN svc_p p ON p.phone9 = c.phone9
      LEFT JOIN svc_e e ON e.email = c.email)
SELECT a.tid, a.lot_id, a.n_bidders, a.winner, a.event_date,
       a.edrpou AS ea, b.edrpou AS eb,
       IFF(REGEXP_LIKE(a.edrpou, {FOP}), 'F', 'C') AS ta,
       IFF(REGEXP_LIKE(b.edrpou, {FOP}), 'F', 'C') AS tb,
       COALESCE(ca.phone9 = cb.phone9, FALSE) AS same_phone,
       COALESCE(ca.email = cb.email, FALSE) AS same_email,
       ca.ckey AS ckey_a, cb.ckey AS ckey_b
FROM {LB} a
JOIN {LB} b ON b.tid = a.tid AND b.lot_id = a.lot_id AND a.edrpou < b.edrpou
LEFT JOIN c ca ON ca.tid = a.tid AND ca.edrpou = a.edrpou
LEFT JOIN c cb ON cb.tid = b.tid AND cb.edrpou = b.edrpou
WHERE REGEXP_LIKE(a.edrpou, {VALID}) AND REGEXP_LIKE(b.edrpou, {VALID})
"""

# person links: the sole trader's own name against the rival company's founders,
# directors and the contact person on the company's bid
SQL_PERSON = f"""
CREATE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_PERSON AS
WITH x AS (SELECT p.*, IFF(ta = 'F', ea, eb) AS fop, IFF(ta = 'F', eb, ea) AS co,
                  IFF(ta = 'F', ckey_b, ckey_a) AS co_contact
           FROM PROZORRO.DEV.MC_TMP_LOT_PAIRS p WHERE ta <> tb),
own AS (SELECT DISTINCT edrpou,
               REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), {KEY}, '') AS pkey
        FROM {OWN}),
rare AS (SELECT pkey, COUNT(DISTINCT edrpou) AS companies FROM own GROUP BY 1)
SELECT x.tid, x.lot_id, x.winner, x.fop, x.co, x.same_phone, x.same_email,
       (o.edrpou IS NOT NULL) AS owner_link, ra.companies AS name_companies,
       (x.co_contact = REGEXP_REPLACE(r.name_norm, {KEY}, '')) AS contact_link
FROM x JOIN {REG} r ON r.edrpou = x.fop AND r.name_norm IS NOT NULL
LEFT JOIN own o ON o.edrpou = x.co AND o.pkey = REGEXP_REPLACE(r.name_norm, {KEY}, '')
LEFT JOIN rare ra ON ra.pkey = REGEXP_REPLACE(r.name_norm, {KEY}, '')
"""

SQL_C = """
SELECT IFF(ta = tb, ta || tb, 'CF') AS kind, COUNT(*) AS lot_pairs,
       COUNT_IF(same_phone OR same_email) AS linked,
       COUNT_IF(same_phone) AS phone, COUNT_IF(same_email) AS email,
       COUNT_IF((same_phone OR same_email) AND winner IN (ea, eb)) AS linked_one_won,
       COUNT_IF(winner IN (ea, eb)) AS one_won,
       COUNT_IF((same_phone OR same_email) AND n_bidders = 2) AS linked_only_two,
       COUNT_IF(n_bidders = 2) AS only_two
FROM PROZORRO.DEV.MC_TMP_LOT_PAIRS GROUP BY 1 ORDER BY 1
"""

# firm-pair level: met on how many lots, linked on any, both sanctioned, one always wins
SQL_FP = f"""
WITH fp AS (SELECT ea, eb, IFF(ta = tb, ta || tb, 'CF') AS kind, COUNT(*) AS lots,
                   COUNT_IF(same_phone OR same_email) AS linked_lots,
                   COUNT_IF(winner = ea) AS a_won, COUNT_IF(winner = eb) AS b_won
            FROM PROZORRO.DEV.MC_TMP_LOT_PAIRS GROUP BY 1, 2, 3)
SELECT fp.kind, fp.lots >= 3 AS met3, fp.linked_lots > 0 AS linked, COUNT(*) AS pairs,
       COUNT_IF(aa.edrpou IS NOT NULL AND ab.edrpou IS NOT NULL) AS both_amcu,
       COUNT_IF(sp.firm_a IS NOT NULL) AS strict_pairs,
       COUNT_IF(fp.a_won + fp.b_won >= 3 AND (fp.a_won = 0 OR fp.b_won = 0)) AS one_always_wins,
       COUNT_IF(fp.a_won + fp.b_won >= 3) AS three_wins
FROM fp
LEFT JOIN {AMCU} aa ON aa.edrpou = fp.ea
LEFT JOIN {AMCU} ab ON ab.edrpou = fp.eb
LEFT JOIN {PAIRS} sp ON LEAST(sp.firm_a, sp.firm_b) = fp.ea AND GREATEST(sp.firm_a, sp.firm_b) = fp.eb
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
"""

SQL_D = """
SELECT COUNT(*) AS lot_pairs,
       COUNT_IF(owner_link) AS owner_lots, COUNT(DISTINCT IFF(owner_link, fop || co, NULL)) AS owner_pairs,
       COUNT_IF(owner_link AND name_companies <= 3) AS owner_lots_rare,
       COUNT(DISTINCT IFF(owner_link AND name_companies <= 3, fop || co, NULL)) AS owner_pairs_rare,
       COUNT_IF(owner_link AND winner IN (fop, co)) AS owner_one_won,
       COUNT_IF(owner_link AND winner = co) AS owner_co_won,
       COUNT_IF(contact_link) AS contact_lots, COUNT(DISTINCT IFF(contact_link, fop || co, NULL)) AS contact_pairs,
       COUNT_IF(contact_link AND winner IN (fop, co)) AS contact_one_won,
       COUNT_IF(winner IN (fop, co)) AS one_won,
       COUNT_IF(owner_link OR contact_link OR same_phone OR same_email) AS any_link_lots,
       COUNT(DISTINCT IFF(owner_link OR contact_link OR same_phone OR same_email, fop || co, NULL)) AS any_link_pairs
FROM PROZORRO.DEV.MC_TMP_PERSON
"""

# E1: on the same lot, does the winner's declaration name a sole-trader rival?
SQL_E1 = f"""
WITH w AS (SELECT tid, lot_id, edrpou AS winner, sub_details,
                  ' ' || TRIM(REGEXP_REPLACE(UPPER(sub_details), '[^А-ЯІЇЄҐA-Z0-9]+', ' ')) || ' ' AS sd
           FROM {LB}
           WHERE winner = edrpou AND n_bidders >= 2 AND sub_details IS NOT NULL
             AND NOT REGEXP_LIKE(LOWER(sub_details), $$.*{NEGATIVE}.*$$, 's')),
r AS (SELECT l.tid, l.lot_id, l.edrpou,
             TRIM(REGEXP_REPLACE(f.name_norm, '[^А-ЯІЇЄҐA-Z0-9]+', ' ')) AS n
      FROM {LB} l JOIN {REG} f ON f.edrpou = l.edrpou),
m AS (SELECT w.tid, w.lot_id, w.winner, r.edrpou AS rival,
             CONTAINS(w.sub_details, r.edrpou) AS by_code,
             r.n IS NOT NULL AND CONTAINS(w.sd, ' ' || r.n || ' ') AS by_name,
             r.n IS NOT NULL AND (
               CONTAINS(w.sd, ' ' || SPLIT_PART(r.n, ' ', 1) || ' ' || LEFT(SPLIT_PART(r.n, ' ', 2), 1)
                              || ' ' || LEFT(SPLIT_PART(r.n, ' ', 3), 1) || ' ')
               OR CONTAINS(w.sd, ' ' || LEFT(SPLIT_PART(r.n, ' ', 2), 1) || ' '
                              || LEFT(SPLIT_PART(r.n, ' ', 3), 1) || ' ' || SPLIT_PART(r.n, ' ', 1) || ' ')
             ) AS by_initials
      FROM w JOIN r ON r.tid = w.tid AND r.lot_id = w.lot_id AND r.edrpou <> w.winner)
SELECT COUNT(DISTINCT tid || lot_id) AS lots, COUNT_IF(by_code) AS by_code,
       COUNT_IF(by_name) AS by_name, COUNT_IF(by_initials) AS by_initials,
       COUNT_IF(REGEXP_LIKE(winner, {FOP})) AS winner_is_sole_trader
FROM m WHERE by_code OR by_name OR by_initials
"""

# E2: every 8- or 10-digit code in every winning declaration, as edges winner -> named
SQL_EDGES = f"""
CREATE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_SUB_EDGES AS
SELECT DISTINCT l.tid, l.lot_id, l.edrpou AS w, f.value::STRING AS s
FROM {LB} l, LATERAL FLATTEN(input => REGEXP_SUBSTR_ALL(l.sub_details, '[0-9]+')) f
WHERE l.winner = l.edrpou AND l.sub_details IS NOT NULL
  AND LENGTH(f.value::STRING) IN (8, 10) AND f.value::STRING <> l.edrpou
  -- only codes that belong to a real party: an 8-digit number in free text is often a CPV
  -- product code (45230000 = construction works), not a company
  AND (f.value::STRING IN (SELECT edrpou FROM PROZORRO.DEV.MC_EDR_ENTITIES_V20260929)
       OR f.value::STRING IN (SELECT DISTINCT edrpou FROM {LB}))
"""

SQL_E2 = f"""
WITH e AS (SELECT * FROM PROZORRO.DEV.MC_TMP_SUB_EDGES),
bidders AS (SELECT DISTINCT edrpou FROM {LB}),
rivals AS (SELECT DISTINCT e.tid, e.lot_id, e.s FROM e
           JOIN {LB} l ON l.tid = e.tid AND l.lot_id = e.lot_id AND l.edrpou = e.s),
ws AS (SELECT DISTINCT w, s FROM e),
chain AS (SELECT DISTINCT a.w, a.s, b.s AS t FROM ws a JOIN ws b ON b.w = a.s AND b.s <> a.w),
recip AS (SELECT DISTINCT a.w, a.s FROM ws a JOIN ws b ON b.w = a.s AND b.s = a.w)
SELECT (SELECT COUNT(*) FROM e) AS edges_lots,
       (SELECT COUNT(*) FROM ws) AS edges_pairs,
       (SELECT COUNT(*) FROM ws WHERE REGEXP_LIKE(s, {FOP})) AS named_sole_trader,
       (SELECT COUNT(*) FROM ws JOIN bidders b ON b.edrpou = ws.s) AS named_is_bidder,
       (SELECT COUNT(*) FROM ws JOIN bidders b ON b.edrpou = ws.s WHERE REGEXP_LIKE(ws.s, {FOP})) AS named_sole_trader_bidder,
       (SELECT COUNT(*) FROM rivals) AS named_rival_same_lot,
       (SELECT COUNT(*) FROM rivals WHERE REGEXP_LIKE(s, {FOP})) AS named_sole_trader_rival,
       (SELECT COUNT(*) FROM chain) AS chains,
       (SELECT COUNT(DISTINCT s) FROM chain) AS chain_middles,
       (SELECT COUNT(*) FROM chain WHERE REGEXP_LIKE(t, {FOP})) AS chains_to_sole_trader,
       (SELECT COUNT(*) FROM recip) / 2 AS reciprocal_pairs
"""

SQL_LINKS = """
SELECT ea, eb, IFF(ta = tb, ta || tb, 'CF') AS kind, COUNT(*) AS lots,
       COUNT_IF(same_phone) AS same_phone_lots, COUNT_IF(same_email) AS same_email_lots,
       COUNT_IF(winner = ea) AS a_won, COUNT_IF(winner = eb) AS b_won
FROM PROZORRO.DEV.MC_TMP_LOT_PAIRS
GROUP BY 1, 2, 3 HAVING COUNT_IF(same_phone OR same_email) > 0
"""


def run(cur, name, sql, fetch=True):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall() if fetch else []
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    if not fetch:
        return None
    df = pd.DataFrame(rows, columns=[c[0].lower() for c in cur.description])
    for c in df.columns:
        if c not in ("period", "kind", "ea", "eb", "met3", "linked"):
            df[c] = pd.to_numeric(df[c], errors="ignore")
    return df


def pct(a, b):
    return f"{a / b:.1%}" if b else "n/a"


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_sole_traders")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark sole traders (read-only + temp)'")
        a = run(cur, "A who", SQL_A)
        b = run(cur, "B register", SQL_B)
        b2 = run(cur, "B wins after termination", SQL_B2)
        run(cur, "pairs (temp)", SQL_PAIRS, fetch=False)
        c = run(cur, "C contacts", SQL_C)
        fp = run(cur, "C firm pairs", SQL_FP)
        links = run(cur, "links csv", SQL_LINKS)
        run(cur, "person (temp)", SQL_PERSON, fetch=False)
        d = run(cur, "D person links", SQL_D)
        e1 = run(cur, "E1 same-lot sole-trader subcontract", SQL_E1)
        run(cur, "edges (temp)", SQL_EDGES, fetch=False)
        e2 = run(cur, "E2 who names whom", SQL_E2)
    finally:
        conn.close()

    links.to_csv(GOLD / "sole_trader_links.csv", index=False)

    say("=" * 78)
    say("SOLE TRADERS (ФОП) IN PROZORRO: WHO THEY ARE, WHO THEY ARE LINKED TO")
    say("=" * 78)
    say("A. who bids (a 10-digit personal tax number marks a sole trader)")
    for _, r in a.iterrows():
        say(f"  {r['period']:<7}{r['kind']:<12}{int(r['bidders']):>8,} bidders {int(r['bids']):>10,} bids "
            f"{int(r['wins']):>9,} wins  median award {float(r['median_award'] or 0):>10,.0f} UAH")

    r = b.iloc[0]
    say("\nB. matched to the state register of sole traders, by full name")
    say(f"  sole traders bidding: {int(r['sole_traders']):,}; with a full three-part name "
        f"{int(r['full_name']):,}; on exactly one register record {int(r['one_record']):,}; "
        f"on several {int(r['several']):,}; not found {int(r['not_found']):,}")
    one = int(r["one_record"])
    say(f"  of the {one:,} matched to one record:")
    say(f"    registered 0-30 days before their first bid : {int(r['reg_30']):,} ({pct(r['reg_30'], one)})")
    say(f"    registered 0-90 days before their first bid : {int(r['reg_90']):,} ({pct(r['reg_90'], one)})")
    say(f"    terminated by the register date             : {int(r['terminated']):,} ({pct(r['terminated'], one)})")
    say(f"    closed within 180 days after their last win : {int(r['closed_180']):,} ({pct(r['closed_180'], one)})")
    r = b2.iloc[0]
    say(f"  won a lot more than 30 days AFTER their registration was terminated: "
        f"{int(r['sole_traders'] or 0):,} sole traders, {int(r['lots'] or 0):,} lots, "
        f"{float(r['value'] or 0) / 1e6:,.1f}m UAH (median award {float(r['median_award'] or 0):,.0f}; "
        f"median {float(r['median_days_after'] or 0):,.0f} days after termination)")

    say("\nC. bidders on the same lot with the same phone or email (agents' contacts excluded)")
    say(f"  {'pair':<6}{'lot pairs':>12}{'linked':>9}{'share':>8}{'phone':>8}{'email':>8}"
        f"{'one wins, linked':>18}{'one wins, all':>15}")
    for _, r in c.iterrows():
        say(f"  {r['kind']:<6}{int(r['lot_pairs']):>12,}{int(r['linked']):>9,}"
            f"{pct(r['linked'], r['lot_pairs']):>8}{int(r['phone']):>8,}{int(r['email']):>8,}"
            f"{pct(r['linked_one_won'], r['linked']):>18}{pct(r['one_won'], r['lot_pairs']):>15}")
    say("  (CC company-company, CF company-sole trader, FF sole trader-sole trader)")
    fp["met3"] = fp["met3"].astype(str).str.lower().eq("true")
    fp["linked"] = fp["linked"].astype(str).str.lower().eq("true")
    for kind in ("CC", "CF", "FF"):
        g = fp[(fp["kind"] == kind) & fp["met3"]]
        if not len(g):
            continue
        L, N = g[g["linked"]].sum(numeric_only=True), g[~g["linked"]].sum(numeric_only=True)
        _, p = fisher_exact([[L["both_amcu"], L["pairs"] - L["both_amcu"]],
                             [N["both_amcu"], N["pairs"] - N["both_amcu"]]])
        say(f"  {kind}, firm pairs that met on 3+ lots: linked {int(L['pairs']):,}, not {int(N['pairs']):,}")
        say(f"    both sanctioned by AMCU: {pct(L['both_amcu'], L['pairs'])} vs "
            f"{pct(N['both_amcu'], N['pairs'])} ({int(L['both_amcu'])} vs {int(N['both_amcu'])}), p = {p:.2g}")
        say(f"    one firm always wins (3+ wins between them): {pct(L['one_always_wins'], L['three_wins'])} vs "
            f"{pct(N['one_always_wins'], N['three_wins'])}")
        if kind == "CC":
            say(f"    of the 188 ownership pairs, met on 3+ lots and contact-linked: "
                f"{int(L['strict_pairs'])} (not linked: {int(N['strict_pairs'])})")

    r = d.iloc[0]
    say("\nD. a sole trader bidding against a company it is personally tied to")
    say(f"  company-sole trader lot pairs: {int(r['lot_pairs']):,}; one of the two won {pct(r['one_won'], r['lot_pairs'])}")
    say(f"  sole trader is a founder or director of the rival company: {int(r['owner_lots']):,} lots, "
        f"{int(r['owner_pairs']):,} pairs ({int(r['owner_pairs_rare']):,} pairs where the name is on 3 or "
        f"fewer companies); one of the two won {pct(r['owner_one_won'], r['owner_lots'])}, "
        f"the company {pct(r['owner_co_won'], r['owner_lots'])}")
    say(f"  sole trader is the contact person on the rival company's bid: {int(r['contact_lots']):,} lots, "
        f"{int(r['contact_pairs']):,} pairs; one of the two won {pct(r['contact_one_won'], r['contact_lots'])}")
    say(f"  any tie (owner, contact person, phone or email): {int(r['any_link_lots']):,} lots, "
        f"{int(r['any_link_pairs']):,} pairs")

    r = e1.iloc[0]
    say("\nE. subcontracting and sole traders")
    say(f"  winner names a sole-trader rival from the same lot: {int(r['lots']):,} lots "
        f"(by code {int(r['by_code'])}, by full name {int(r['by_name'])}, by surname and initials "
        f"{int(r['by_initials'])}); winner itself a sole trader in {int(r['winner_is_sole_trader'])}")
    r = e2.iloc[0]
    say(f"  every code in every winning declaration: {int(r['edges_lots']):,} lot mentions, "
        f"{int(r['edges_pairs']):,} distinct winner -> named pairs")
    say(f"    named party is a sole trader: {int(r['named_sole_trader']):,}; is itself a Prozorro bidder: "
        f"{int(r['named_is_bidder']):,} (sole traders {int(r['named_sole_trader_bidder']):,})")
    say(f"    named party bid on the same lot: {int(r['named_rival_same_lot']):,} "
        f"(sole traders {int(r['named_sole_trader_rival']):,})")
    say(f"    chains, W names S and S names T on its own wins: {int(r['chains']):,} "
        f"through {int(r['chain_middles']):,} middle firms; ending in a sole trader {int(r['chains_to_sole_trader']):,}")
    say(f"    reciprocal, W names S and S names W: {int(r['reciprocal_pairs']):,} pairs")

    (GOLD / "sole_traders.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote sole_traders.txt, sole_trader_links.csv in {GOLD}")


if __name__ == "__main__":
    main()
