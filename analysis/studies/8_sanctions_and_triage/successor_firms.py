# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Do sanctioned firms come back under a new company code? (follow-up to C19 A)

C19 found that firms AMCU sanctions mostly stop bidding: wins fell 94% the year after. That
may mean the sanction worked, or that the same people carried on under a new code. This
tests the second reading.

A SUCCESSOR of firm F is a firm that is new to Prozorro (its first bid falls between 90 days
before and one year after F's anchor date) and is linked to F by at least one of:
  owner     a shared founder or director (EDR), the name carried by 10 or fewer companies
  contact   the same phone or email on any bid, used by 2 to 5 bidders in all (more than
            five means a tender agent or accountant, ignored as in C17)
  name      the same distinctive name core (the quoted part, letters only, 5+ letters,
            carried by 2 to 5 bidders): «ОЛТЕКС» and «ОЛТЕКС-2»

A. SANCTIONED FIRMS (anchor = first AMCU decision, January 2021 to April 2025, active in the
   year before; the 797 firms of C19). How many have a successor, and how much of their lost
   business do successors win back?
B. THE COMPARISON THAT MAKES IT MEAN SOMETHING. Founders open new companies for ordinary
   reasons, so the question is whether sanctioned firms do it MORE than other firms that
   also stopped. Every firm that stopped bidding (last bid January 2021 to April 2025, 5+
   bids in its last year): sanctioned around the exit (a decision from a year before to
   six months after the last bid) vs never sanctioned. Anchor = last bid. Compared within
   size bands.

Outputs: data/gold/successor_firms.csv (cohort A, one row per sanctioned firm, successor
codes), data/gold/successor_firms.txt.

    py -3.12 analysis/run.py successor_firms
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import numpy as np
import pandas as pd
import snowflake.connector
from scipy.stats import fisher_exact

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
OWN = "PROZORRO.DEV.MC_EDR_OWNERS_V20260929"
ENT = "PROZORRO.DEV.MC_EDR_ENTITIES_V20260929"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
KEY = "'[^А-ЯІЇЄҐA-Z]'"

SQL = f"""
WITH bidders AS (SELECT edrpou, MIN(event_date)::DATE AS fb, MAX(event_date)::DATE AS lb,
                        ANY_VALUE(bidder_name) AS name
                 FROM {LB} WHERE REGEXP_LIKE(edrpou, '^[0-9]{{8}}([0-9]{{2}})?$') GROUP BY 1),
dec AS (SELECT code AS edrpou, MIN(decision_date)::DATE AS d FROM {DEC}
        WHERE REGEXP_LIKE(code, '^[0-9]{{8}}([0-9]{{2}})?$') GROUP BY 1),
-- links ------------------------------------------------------------------------------------
own AS (SELECT DISTINCT edrpou, REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), {KEY}, '') AS k
        FROM {OWN} WHERE edrpou IN (SELECT edrpou FROM bidders)),
own_ok AS (SELECT k FROM (SELECT edrpou, REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), {KEY}, '') AS k
                          FROM {OWN})
           WHERE LENGTH(k) > 12 GROUP BY k HAVING COUNT(DISTINCT edrpou) <= 10),
l_owner AS (SELECT DISTINCT a.edrpou AS f, b.edrpou AS s FROM own a JOIN own b ON b.k = a.k AND b.edrpou <> a.edrpou
            WHERE a.k IN (SELECT k FROM own_ok)),
con AS (SELECT DISTINCT edrpou, phone9 AS v FROM {CON} WHERE phone9 IS NOT NULL
        UNION SELECT DISTINCT edrpou, email FROM {CON} WHERE email IS NOT NULL),
con_ok AS (SELECT v FROM con GROUP BY 1 HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 5),
l_contact AS (SELECT DISTINCT a.edrpou AS f, b.edrpou AS s FROM con a JOIN con b ON b.v = a.v AND b.edrpou <> a.edrpou
              WHERE a.v IN (SELECT v FROM con_ok)),
core AS (SELECT edrpou, REGEXP_REPLACE(UPPER(REGEXP_SUBSTR(name, '[«"“]([^»"”]{{3,}})[»"”]', 1, 1, 'e', 1)), {KEY}, '') AS c
         FROM bidders),
core_ok AS (SELECT c FROM core WHERE LENGTH(c) >= 5 GROUP BY 1 HAVING COUNT(*) BETWEEN 2 AND 5),
l_name AS (SELECT DISTINCT a.edrpou AS f, b.edrpou AS s FROM core a JOIN core b ON b.c = a.c AND b.edrpou <> a.edrpou
           WHERE a.c IN (SELECT c FROM core_ok)),
links AS (SELECT f, s, 'owner' AS why FROM l_owner UNION ALL SELECT f, s, 'contact' FROM l_contact
          UNION ALL SELECT f, s, 'name' FROM l_name),
-- populations -------------------------------------------------------------------------------
pop_a AS (SELECT 'A' AS cohort, d.edrpou AS f, d.d AS anchor, 'sanctioned' AS grp FROM dec d
          JOIN bidders b ON b.edrpou = d.edrpou
          WHERE d.d BETWEEN '2021-01-01' AND '2025-04-17' AND b.fb < d.d
            AND EXISTS (SELECT 1 FROM {LB} l WHERE l.edrpou = d.edrpou
                        AND l.event_date >= DATEADD('day', -365, d.d) AND l.event_date < d.d)),
last_year AS (SELECT b.edrpou, b.lb, COUNT(*) AS bids_last FROM bidders b JOIN {LB} l ON l.edrpou = b.edrpou
              AND l.event_date >= DATEADD('day', -365, b.lb)
              WHERE b.lb BETWEEN '2021-01-01' AND '2025-04-17' GROUP BY 1, 2 HAVING COUNT(*) >= 5),
pop_b AS (SELECT 'B' AS cohort, y.edrpou AS f, y.lb AS anchor,
                 CASE WHEN d.d IS NULL THEN 'never sanctioned'
                      WHEN d.d BETWEEN DATEADD('day', -365, y.lb) AND DATEADD('day', 180, y.lb) THEN 'sanctioned at exit'
                      ELSE 'other' END AS grp
          FROM last_year y LEFT JOIN dec d ON d.edrpou = y.edrpou),
pop AS (SELECT * FROM pop_a UNION ALL SELECT * FROM pop_b WHERE grp <> 'other'),
-- successors -------------------------------------------------------------------------------
cand AS (SELECT p.cohort, p.f, p.anchor, k.s, k.why, b.fb, e.reg_date::DATE AS reg
         FROM pop p JOIN links k ON k.f = p.f JOIN bidders b ON b.edrpou = k.s
         LEFT JOIN {ENT} e ON e.edrpou = k.s
         WHERE b.fb BETWEEN DATEADD('day', -90, p.anchor) AND DATEADD('day', 365, p.anchor)),
succ AS (SELECT cohort, f, anchor, COUNT(DISTINCT s) AS n_succ,
                MAX(IFF(why = 'owner', 1, 0)) AS by_owner, MAX(IFF(why = 'contact', 1, 0)) AS by_contact,
                MAX(IFF(why = 'name', 1, 0)) AS by_name,
                MAX(IFF(reg >= DATEADD('day', -365, anchor), 1, 0)) AS newly_registered,
                ARRAY_AGG(DISTINCT s) AS successors
         FROM cand GROUP BY 1, 2, 3),
old_buyers AS (SELECT DISTINCT p.cohort, p.f, p.anchor, l.buyer_id FROM pop p JOIN {LB} l ON l.edrpou = p.f
               AND l.winner = l.edrpou AND l.event_date >= DATEADD('day', -365, p.anchor) AND l.event_date < p.anchor),
succ_wins AS (SELECT c.cohort, c.f, c.anchor, COUNT(DISTINCT l.tid || l.lot_id) AS succ_wins_after,
                     COUNT(DISTINCT IFF(ob.buyer_id IS NOT NULL, l.tid || l.lot_id, NULL)) AS succ_wins_old_buyers
              FROM (SELECT DISTINCT cohort, f, anchor, s FROM cand) c
              JOIN {LB} l ON l.edrpou = c.s AND l.winner = l.edrpou
                   AND l.event_date >= c.anchor AND l.event_date < DATEADD('day', 365, c.anchor)
              LEFT JOIN old_buyers ob ON ob.cohort = c.cohort AND ob.f = c.f AND ob.anchor = c.anchor
                   AND ob.buyer_id = l.buyer_id
              GROUP BY 1, 2, 3),
own_wins AS (SELECT p.cohort, p.f, p.anchor,
                    COUNT_IF(l.event_date >= DATEADD('day', -365, p.anchor) AND l.event_date < p.anchor) AS bids_before,
                    COUNT_IF(l.winner = l.edrpou AND l.event_date >= DATEADD('day', -365, p.anchor) AND l.event_date < p.anchor) AS wins_before,
                    COUNT_IF(l.event_date >= p.anchor AND l.event_date < DATEADD('day', 365, p.anchor)) AS bids_after,
                    COUNT_IF(l.winner = l.edrpou AND l.event_date >= p.anchor AND l.event_date < DATEADD('day', 365, p.anchor)) AS wins_after
             FROM pop p JOIN {LB} l ON l.edrpou = p.f GROUP BY 1, 2, 3)
SELECT p.cohort, p.f AS edrpou, b.name, p.anchor::STRING AS anchor, p.grp,
       w.bids_before, w.wins_before, w.bids_after, w.wins_after,
       COALESCE(s.n_succ, 0) AS n_succ, COALESCE(s.by_owner, 0) AS by_owner, COALESCE(s.by_contact, 0) AS by_contact,
       COALESCE(s.by_name, 0) AS by_name, COALESCE(s.newly_registered, 0) AS newly_registered,
       COALESCE(sw.succ_wins_after, 0) AS succ_wins_after, COALESCE(sw.succ_wins_old_buyers, 0) AS succ_wins_old_buyers,
       s.successors
FROM pop p JOIN bidders b ON b.edrpou = p.f
LEFT JOIN own_wins w ON w.cohort = p.cohort AND w.f = p.f AND w.anchor = p.anchor
LEFT JOIN succ s ON s.cohort = p.cohort AND s.f = p.f AND s.anchor = p.anchor
LEFT JOIN succ_wins sw ON sw.cohort = p.cohort AND sw.f = p.f AND sw.anchor = p.anchor
"""


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_successor_firms")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark successor firms (read-only)'")
        t0 = time.perf_counter()
        cur.execute(SQL)
        df = pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        print(f"[successors] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(df):,}", flush=True)
    finally:
        conn.close()
    num = ["bids_before", "wins_before", "bids_after", "wins_after", "n_succ", "by_owner", "by_contact", "by_name",
           "newly_registered", "succ_wins_after", "succ_wins_old_buyers"]
    df[num] = df[num].apply(pd.to_numeric).fillna(0)
    df["has_succ"] = df["n_succ"] > 0

    say("=" * 78)
    say("DO SANCTIONED FIRMS COME BACK UNDER A NEW COMPANY CODE?")
    say("=" * 78)
    a = df[df["cohort"] == "A"].copy()
    say(f"A. firms first sanctioned January 2021 to April 2025 and active the year before: {len(a):,}")
    say(f"  with a successor (new to Prozorro from 90 days before to a year after the decision): "
        f"{int(a['has_succ'].sum()):,} ({a['has_succ'].mean():.1%})")
    for c, lab in (("by_owner", "shared founder or director"), ("by_contact", "same phone or email"),
                   ("by_name", "same distinctive name")):
        say(f"    linked by {lab:<27}: {int(a[c].sum()):,}")
    say(f"    successor newly registered (company created within a year before the decision or later): "
        f"{int(((a['newly_registered'] == 1)).sum()):,}")
    wb, wa, sw, so = a["wins_before"].sum(), a["wins_after"].sum(), a["succ_wins_after"].sum(), a["succ_wins_old_buyers"].sum()
    say(f"  wins, year before vs year after: own {int(wb):,} -> {int(wa):,} ({wa / max(wb, 1) - 1:+.0%}); "
        f"successors win {int(sw):,} in the year after ({int(so):,} at buyers the firm had won from)")
    say(f"  with successors counted, wins recover to {(wa + sw) / max(wb, 1):.1%} of the year before "
        f"(own wins alone: {wa / max(wb, 1):.1%})")
    ex = a[a["bids_after"] == 0]
    say(f"  firms that stopped bidding entirely: {len(ex):,}; of these with a successor: "
        f"{int(ex['has_succ'].sum()):,} ({ex['has_succ'].mean():.1%})")

    b = df[df["cohort"] == "B"].copy()
    b["size"] = pd.qcut(b["wins_before"].rank(method="first"), 4, labels=["smallest", "small", "large", "largest"])
    say(f"\nB. every firm that stopped bidding (last bid Jan 2021 to Apr 2025, 5+ bids in its last year)")
    say(f"  {'group':<20}{'firms':>8}{'with a successor':>18}{'by owner':>10}{'by contact':>12}{'by name':>9}")
    for g_ in ("sanctioned at exit", "never sanctioned"):
        x = b[b["grp"] == g_]
        say(f"  {g_:<20}{len(x):>8,}{x['has_succ'].mean():>18.1%}{x['by_owner'].mean():>10.1%}"
            f"{x['by_contact'].mean():>12.1%}{x['by_name'].mean():>9.1%}")
    s_, n_ = b[b["grp"] == "sanctioned at exit"], b[b["grp"] == "never sanctioned"]
    if len(s_) and len(n_):
        _, p = fisher_exact([[s_["has_succ"].sum(), len(s_) - s_["has_succ"].sum()],
                             [n_["has_succ"].sum(), len(n_) - n_["has_succ"].sum()]])
        say(f"  sanctioned vs never: {s_['has_succ'].mean() / max(n_['has_succ'].mean(), 1e-9):.1f}x, p = {p:.2g}")
        say("  within size bands (wins in the last year):")
        rs = []
        for sz, g in b.groupby("size", observed=True):
            s2, n2 = g[g["grp"] == "sanctioned at exit"], g[g["grp"] == "never sanctioned"]
            if len(s2) >= 10:
                say(f"    {sz:<10} sanctioned {s2['has_succ'].mean():>6.1%} ({len(s2):,})  vs never {n2['has_succ'].mean():>6.1%} ({len(n2):,})")
                rs.append((s2["has_succ"].mean(), n2["has_succ"].mean(), len(s2)))
        if rs:
            w = [n for *_, n in rs]
            say(f"    weighted by sanctioned firms: {np.average([r[0] for r in rs], weights=w):.1%} vs "
                f"{np.average([r[1] for r in rs], weights=w):.1%}")

    if len(s_) and len(n_):
        comp = (b[b["grp"] != "other"].groupby(["size", "grp"], observed=True)
                .agg(firms=("has_succ", "size"), with_successor=("has_succ", "mean")).reset_index())
        comp.to_csv(GOLD / "successor_comparison.csv", index=False)
    a["successors"] = a["successors"].astype(str).str.replace(r'[\[\]"\s]', "", regex=True)
    a.drop(columns=["cohort", "grp"]).sort_values("succ_wins_after", ascending=False).to_csv(
        GOLD / "successor_firms.csv", index=False, encoding="utf-8")
    (GOLD / "successor_firms.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote successor_firms.csv, successor_firms.txt in {GOLD}")


if __name__ == "__main__":
    main()
