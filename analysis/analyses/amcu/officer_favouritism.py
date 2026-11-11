# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""The professor's original question, at the officer level: does a procurement officer keep
picking the same supplier beyond what you would expect, and does that supplier follow the
officer to a new buyer?

The officer is the contact person Prozorro publishes on every tender (usually the
authorized procurement officer), from MC_TENDER_OFFICERS_V20261107. Only contact points that
look like a person (three-word name, no "відділ", "комітет" and the like) count. One officer
is one normalised name (officer_key); for officers who move, the stricter test also needs
the same phone number at both buyers, because two people can share a name.

  F. FAVOURITISM BY OFFICER. Exactly the buyer test (buyer_favouritism.py section B) with
     the officer in place of the buyer: a supplier's wins on the officer's competitive lots
     against what its record under every OTHER officer predicts, adjusted for crowding.
     Favoured = 2x expected, false-discovery rate under 1%. Then AMCU, DASU, and how many
     of these the buyer-level test missed.
  M. DOES THE SUPPLIER FOLLOW THE OFFICER? For every officer seen at buyer A and then at
     buyer B (5+ tenders at each): the suppliers that won 3+ lots on the officer's own
     tenders at A, against a baseline of suppliers that won 3+ lots at A under other
     officers. Did each start winning at B in the two years after the officer arrived,
     having not won there in the two years before?

A flagged officer is a pattern for review, not a finding of wrongdoing (project rule 1).

Outputs in data/gold/: officer_supplier_favouritism.csv (every judged officer-supplier
relationship), officer_favoured.csv (the favoured ones, with officer names and buyers),
officer_follow_cases.csv (suppliers that followed an officer), officer_favouritism.txt.

    py -3.12 analysis/run.py officer_favouritism     needs build_tender_officers, buyer_favouritism
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402
from buyer_favouritism import score  # noqa: E402

import time

import pandas as pd
import snowflake.connector
from scipy.stats import fisher_exact

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
AMCU = "PROZORRO.DEV.MC_V_AMCU_FIRMS"
MIN_BIDS = 10

SQL_STATS = f"""
SELECT COUNT(*) AS tenders, COUNT_IF(is_person) AS person_tenders,
       COUNT(DISTINCT IFF(is_person, officer_key, NULL)) AS officers,
       COUNT(DISTINCT buyer_id) AS buyers
FROM {OFF} WHERE tid IN (SELECT tid FROM {LB})
"""

SQL_F = f"""
WITH o AS (SELECT tid, officer_key FROM {OFF} WHERE is_person AND officer_key <> ''),
comp AS (SELECT o.officer_key, l.edrpou, l.winner, 1.0 / l.n_bidders AS inv_n
         FROM {LB} l JOIN o ON o.tid = l.tid
         WHERE l.n_bidders >= 2 AND l.winner IS NOT NULL),
bs AS (SELECT officer_key, edrpou, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins,
              SUM(inv_n) AS par FROM comp GROUP BY 1, 2),
tot AS (SELECT edrpou, SUM(bids) AS bids_all, SUM(wins) AS wins_all, SUM(par) AS par_all
        FROM bs GROUP BY 1)
SELECT bs.officer_key, bs.edrpou, bs.bids, bs.wins, bs.par,
       t.bids_all - bs.bids AS bids_else, t.wins_all - bs.wins AS wins_else,
       t.par_all - bs.par AS par_else,
       (a.edrpou IS NOT NULL) AS amcu, (pf.edrpou IS NOT NULL) AS pair_firm
FROM bs JOIN tot t ON t.edrpou = bs.edrpou
LEFT JOIN {AMCU} a ON a.edrpou = bs.edrpou
LEFT JOIN (SELECT firm_a AS edrpou FROM {PAIRS} UNION SELECT firm_b FROM {PAIRS}) pf
       ON pf.edrpou = bs.edrpou
WHERE bs.bids >= {MIN_BIDS} AND t.bids_all - bs.bids >= {MIN_BIDS}
"""

# names and buyers of the officers, only for the keys we need
SQL_NAMES = f"""
WITH k (officer_key) AS (SELECT * FROM VALUES {{values}})
SELECT o.officer_key, MODE(o.officer_name) AS officer_name,
       ARRAY_AGG(DISTINCT o.buyer_id) AS buyers, MODE(o.buyer_id) AS main_buyer,
       ANY_VALUE(l.buyer_name) AS main_buyer_name, COUNT(DISTINCT o.tid) AS tenders
FROM {OFF} o JOIN k ON k.officer_key = o.officer_key
LEFT JOIN (SELECT DISTINCT buyer_id, buyer_name FROM {LB}) l ON l.buyer_id = o.buyer_id
WHERE o.is_person GROUP BY 1
"""

SQL_D = f"""
WITH fav (officer_key, edrpou) AS (SELECT * FROM VALUES {{values}}),
o AS (SELECT tid, officer_key FROM {OFF}
      WHERE is_person AND officer_key IN (SELECT officer_key FROM fav)),
wins AS (SELECT DISTINCT l.tid, o.officer_key, l.winner FROM {LB} l JOIN o ON o.tid = l.tid
         WHERE l.winner = l.edrpou AND l.n_bidders >= 2),
t AS (SELECT w.tid, MAX(IFF(f.edrpou IS NOT NULL, 1, 0)) AS favoured
      FROM wins w LEFT JOIN fav f ON f.officer_key = w.officer_key AND f.edrpou = w.winner
      GROUP BY 1),
m AS (SELECT RAW_DATA:tender_id::STRING AS tid,
             MAX(IFF(ARRAY_SIZE(RAW_DATA:conclusion:violationType) > 0, 1, 0)) AS coded,
             MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT,
                     COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0))
                 AS wrong_winner
      FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS GROUP BY 1)
SELECT t.favoured, COUNT(*) AS tenders, COUNT(m.tid) AS audited,
       COALESCE(SUM(m.coded), 0) AS coded, COALESCE(SUM(m.wrong_winner), 0) AS wrong_winner
FROM t LEFT JOIN m ON m.tid = t.tid GROUP BY 1
"""

SQL_MOVE = f"""
CREATE TEMPORARY TABLE PROZORRO.DEV.MC_TMP_FOLLOW AS
WITH o AS (SELECT * FROM {OFF} WHERE is_person AND officer_key <> ''),
sp AS (SELECT officer_key, buyer_id, MIN(tender_date)::DATE AS s, MAX(tender_date)::DATE AS e,
              COUNT(*) AS n, MODE(officer_phone9) AS ph, MODE(officer_name) AS officer_name
       FROM o GROUP BY 1, 2 HAVING COUNT(*) >= 5),
mv AS (SELECT a.officer_key, a.officer_name, a.buyer_id AS ba, b.buyer_id AS bb,
              b.s AS arrive, COALESCE(a.ph = b.ph, FALSE) AS same_phone
       FROM sp a JOIN sp b ON b.officer_key = a.officer_key AND b.buyer_id <> a.buyer_id
       WHERE b.s > a.s AND b.s >= DATEADD('day', -90, a.e)),
won AS (SELECT o.officer_key, o.buyer_id, l.winner AS s
        FROM o JOIN {LB} l ON l.tid = o.tid AND l.winner = l.edrpou
        GROUP BY 1, 2, 3 HAVING COUNT(DISTINCT l.tid || l.lot_id) >= 3),
at_a AS (SELECT buyer_id, winner AS s FROM {LB} WHERE winner = edrpou
         GROUP BY 1, 2 HAVING COUNT(DISTINCT tid || lot_id) >= 3),
cand AS (SELECT mv.*, w.s, 'officer' AS grp FROM mv
         JOIN won w ON w.officer_key = mv.officer_key AND w.buyer_id = mv.ba
         UNION ALL
         SELECT mv.*, x.s, 'baseline' FROM mv JOIN at_a x ON x.buyer_id = mv.ba
         LEFT JOIN won w ON w.officer_key = mv.officer_key AND w.buyer_id = mv.ba AND w.s = x.s
         WHERE w.s IS NULL),
bw AS (SELECT DISTINCT buyer_id, winner AS s, event_date::DATE AS d FROM {LB}
       WHERE winner = edrpou)
SELECT c.officer_key, c.officer_name, c.ba, c.bb, c.arrive, c.same_phone, c.s, c.grp,
       MAX(IFF(bw.d >= c.arrive AND bw.d < DATEADD('year', 2, c.arrive), 1, 0)) AS after_w,
       MAX(IFF(bw.d < c.arrive AND bw.d >= DATEADD('year', -2, c.arrive), 1, 0)) AS before_w
FROM cand c LEFT JOIN bw ON bw.buyer_id = c.bb AND bw.s = c.s
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
"""

SQL_MOVE_SUM = """
SELECT grp, same_phone, COUNT(*) AS n, COUNT(DISTINCT officer_key) AS officers,
       COUNT_IF(before_w = 0) AS absent_before,
       COUNT_IF(before_w = 0 AND after_w = 1) AS followed
FROM PROZORRO.DEV.MC_TMP_FOLLOW GROUP BY 1, 2 ORDER BY 1, 2
"""

SQL_MOVE_LIST = """
SELECT officer_name, ba AS from_buyer, bb AS to_buyer, arrive, same_phone, s AS supplier
FROM PROZORRO.DEV.MC_TMP_FOLLOW WHERE grp = 'officer' AND before_w = 0 AND after_w = 1
"""


def run(cur, name, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    cols = [c[0].lower() for c in cur.description] if cur.description else []
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    return pd.DataFrame(rows, columns=cols)


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_officer_favouritism")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark officer favouritism (read-only + temp)'")
        st = run(cur, "officer coverage", SQL_STATS)
        b = run(cur, "F officer-supplier", SQL_F)
        b = score(b)
        fav = b[b["favoured"] & b["edrpou"].fillna("").str.fullmatch(r"\d{8}|\d{10}")]
        keys = sorted(set(fav["officer_key"]))
        vals = ", ".join(f"('{k}')" for k in keys)
        names = run(cur, "officer names", SQL_NAMES.format(values=vals)) if keys else None
        pairs = ", ".join(f"('{k}', '{e}')" for k, e in zip(fav["officer_key"], fav["edrpou"]))
        d = run(cur, "DASU by officer", SQL_D.format(values=pairs)) if len(fav) else None
        run(cur, "movers (temp)", SQL_MOVE)
        ms = run(cur, "follow summary", SQL_MOVE_SUM)
        ml = run(cur, "follow cases", SQL_MOVE_LIST)
    finally:
        conn.close()

    b.to_csv(GOLD / "officer_supplier_favouritism.csv", index=False)
    r = st.iloc[0]
    say("=" * 78)
    say("OFFICER-LEVEL FAVOURITISM (the professor's original question)")
    say("=" * 78)
    say(f"tenders in the bid table: {int(r['tenders']):,}; contact point is a named person: "
        f"{int(r['person_tenders']):,} ({int(r['person_tenders']) / int(r['tenders']):.1%}); "
        f"distinct officers {int(r['officers']):,} at {int(r['buyers']):,} buyers")

    say(f"\nF. officer-supplier relationships with {MIN_BIDS}+ competitive bids under the officer "
        f"and elsewhere: {len(b):,}")
    say(f"   favoured (2x expected, false-discovery rate under 1%): {int(b['favoured'].sum()):,} "
        f"({b['favoured'].mean():.1%}), {fav['officer_key'].nunique():,} officers")
    for lab, col in (("firms AMCU found guilty", "amcu"), ("firms in the 188 pairs", "pair_firm")):
        bb = b[col].astype(bool)
        k, n = int((b["favoured"] & bb).sum()), int(bb.sum())
        K, N = int((b["favoured"] & ~bb).sum()), int((~bb).sum())
        if n and N:
            _, p = fisher_exact([[k, n - k], [K, N - K]])
            say(f"   {lab}: {k}/{n} favoured ({k / n:.1%}) vs {K / N:.1%}, p = {p:.2g}")

    if names is not None and len(names):
        names["buyers"] = names["buyers"].map(lambda x: x if isinstance(x, list) else
                                              [s.strip(' "\n') for s in str(x).strip("[]").split(",") if s.strip()])
        bf = pd.read_csv(GOLD / "buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str})
        bfav = set(zip(bf.loc[bf["favoured"].astype(str).str.lower() == "true", "buyer_id"],
                       bf.loc[bf["favoured"].astype(str).str.lower() == "true", "edrpou"]))
        f2 = fav.merge(names, on="officer_key", how="left")
        f2["buyer_level_too"] = [any((bu, e) in bfav for bu in (bl or []))
                                 for bl, e in zip(f2["buyers"], f2["edrpou"])]
        f2["extra_wins"] = f2["wins"] - f2["expected"]
        f2.sort_values("extra_wins", ascending=False)[
            ["officer_name", "main_buyer_name", "main_buyer", "tenders", "edrpou", "bids", "wins",
             "expected", "ratio", "q", "amcu", "pair_firm", "buyer_level_too"]
        ].to_csv(GOLD / "officer_favoured.csv", index=False)
        k = int(f2["buyer_level_too"].sum())
        say(f"   also flagged by the buyer-level test: {k:,} of {len(f2):,}; "
            f"new at officer level: {len(f2) - k:,} ({(len(f2) - k) / len(f2):.0%})")
        say("   officers with the most wins above expectation (a pattern to review, not a finding):")
        top = (f2.groupby(["officer_name", "main_buyer_name"], dropna=False)
                 .agg(firms=("edrpou", "nunique"), extra=("extra_wins", "sum"))
                 .reset_index().sort_values("extra", ascending=False).head(12))
        for _, x in top.iterrows():
            say(f"     {str(x['officer_name'])[:34]:<35}{str(x['main_buyer_name'])[:40]:<41}"
                f"{int(x['firms']):>2} firms {x['extra']:>6.0f} extra wins")

    if d is not None and len(d):
        d = d.apply(pd.to_numeric)
        rows = {int(x["favoured"]): x for _, x in d.iterrows()}
        if 0 in rows and 1 in rows:
            r1, r0 = rows[1], rows[0]
            _, pa = fisher_exact([[r1["audited"], r1["tenders"] - r1["audited"]],
                                  [r0["audited"], r0["tenders"] - r0["audited"]]])
            _, pw = fisher_exact([[r1["wrong_winner"], r1["coded"] - r1["wrong_winner"]],
                                  [r0["wrong_winner"], r0["coded"] - r0["wrong_winner"]]])
            say("   DASU, tenders run by these officers:")
            for k2, lab in ((1, "won by the favoured supplier"), (0, "won by anyone else")):
                x = rows[k2]
                say(f"     {lab:<30}{int(x['tenders']):>8,} tenders, audited {x['audited'] / x['tenders']:.2%}; "
                    f"of audits with codes, a bid that should have been rejected was not "
                    f"{x['wrong_winner'] / max(x['coded'], 1):.1%} ({int(x['wrong_winner'])}/{int(x['coded'])})")
            say(f"     p (audited) = {pa:.2g}; p (should have been rejected) = {pw:.2g}")

    say("\nM. does the supplier follow the officer to a new buyer?")
    say("   suppliers that won 3+ lots at the old buyer; 'followed' = no win at the new buyer in")
    say("   the 2 years before the officer arrived, a win in the 2 years after")
    ms[["n", "officers", "absent_before", "followed"]] = ms[["n", "officers", "absent_before", "followed"]].apply(pd.to_numeric)
    for sp in (False, True):
        g = ms[ms["same_phone"].astype(str).str.lower().eq(str(sp).lower())]
        o = g[g["grp"] == "officer"]
        bl = g[g["grp"] == "baseline"]
        if not (len(o) and len(bl)):
            continue
        o, bl = o.iloc[0], bl.iloc[0]
        _, p = fisher_exact([[o["followed"], o["absent_before"] - o["followed"]],
                             [bl["followed"], bl["absent_before"] - bl["followed"]]])
        lab = "same name and same phone" if sp else "same name only"
        say(f"   {lab}: {int(o['officers']):,} officers who moved")
        say(f"     the officer's own suppliers  {int(o['followed']):>6,} of {int(o['absent_before']):>7,} "
            f"followed ({o['followed'] / max(o['absent_before'], 1):.1%})")
        say(f"     other suppliers of the old buyer {int(bl['followed']):>6,} of {int(bl['absent_before']):>7,} "
            f"followed ({bl['followed'] / max(bl['absent_before'], 1):.1%}), p = {p:.2g}")
    ml.to_csv(GOLD / "officer_follow_cases.csv", index=False)
    say(f"   follow cases listed in officer_follow_cases.csv: {len(ml):,}")

    (GOLD / "officer_favouritism.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote officer_*.csv and officer_favouritism.txt in {GOLD}")


if __name__ == "__main__":
    main()
