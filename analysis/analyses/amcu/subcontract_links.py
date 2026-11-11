# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Does the winner name a losing bidder as its subcontractor?

From the 5 November meeting: Peter's point that big firms win and then hand the work to
the small firm they bid against. If the small firm could do the whole job, the big firm is
just a middleman taking a cut. In bid rigging it is also how a cover bidder gets paid for
losing: the OECD's guidelines on fighting bid rigging list "the winning bidder subcontracts
work to losing bidders" as a classic warning sign.

THE DATA EXISTS. Every Prozorro bid carries a free-text field, subcontractingDetails, where
the bidder declares any subcontractor it plans to use. Most say "не залучається" (none),
but some name a company, sometimes with its EDRPOU code. That is a declaration made when
bidding, not proof the subcontract happened: what is paid after the award is not in
Prozorro.

THE TEST. For every lot, take the winner's declaration and check whether it names another
firm that bid on the same lot, by that firm's 8-digit code or by the quoted part of its
registered name (the «Дайвфрог» in ТОВ «Дайвфрог»). Then compare how often that happens
in the 188 shared-owner pairs and among AMCU-sanctioned firms against everyone else.

Outputs in data/gold/: subcontract_links.csv (one row per winner naming a rival on the
same lot), subcontract_links.txt (the summary).

    py -3.12 analysis/run.py subcontract_links        needs build_lot_bids first
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import time

import pandas as pd
import snowflake.connector
from scipy.stats import fisher_exact

LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"   # masked (zeroed) tenders removed
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
AMCU = "PROZORRO.DEV.MC_V_AMCU_FIRMS"

# Declarations that say "no subcontractor" in the ways bidders actually write it. Checked
# against a sample of real values before use: не залучається, не планується, без
# субпідрядника, відсутні, немає, ні, a dash.
# Used inside $$...$$ in the SQL so Snowflake does not eat the backslashes.
NEGATIVE = (r"(не\s*залуч|не\s*план|не\s*ма\S*\s*намір|не\s*намір|без\s*суб|відсут|нема|не\s*передбач|"
            r"не\s*буде|не\s*використ|не\s*маємо|не\s*застосов|не\s*потреб|самостійно|"
            r"власними\s*сил|not\s*plan|no\s*subcontract|^\s*ні\s*$|^[-–—. ]*$)")

SQL = f"""
WITH win AS (                          -- the winning bid on each lot
    SELECT tid, lot_id, event_date, buyer_id, buyer_name, edrpou AS winner,
           UPPER(bidder_name) AS winner_name, sub_details, n_bidders, award_amount,
           (sub_details IS NOT NULL
            AND NOT REGEXP_LIKE(LOWER(sub_details), $$.*{NEGATIVE}.*$$, 's')) AS declares
    FROM {LB}
    WHERE winner = edrpou
),
rival AS (                             -- everyone else on the same lot, with a name core
    SELECT tid, lot_id, edrpou,
           UPPER(REGEXP_SUBSTR(bidder_name, '[«"“]([^»"”]{{4,}})[»"”]', 1, 1, 'e', 1)) AS core
    FROM {LB}
),
hit AS (
    SELECT w.tid, w.lot_id, w.event_date, w.buyer_id, w.buyer_name, w.winner,
           r.edrpou AS named_rival, w.n_bidders, w.award_amount, w.sub_details,
           CONTAINS(w.sub_details, r.edrpou) AS by_code
    FROM win w
    JOIN rival r ON r.tid = w.tid AND r.lot_id = w.lot_id AND r.edrpou <> w.winner
    WHERE w.declares
      AND (CONTAINS(w.sub_details, r.edrpou)
           -- a name match only counts when the rival's name is not also part of the
           -- winner's own name: winners often open with "ТОВ «X» повідомляє..."
           OR (r.core IS NOT NULL AND LENGTH(r.core) >= 5
               AND CONTAINS(UPPER(w.sub_details), r.core)
               AND NOT CONTAINS(COALESCE(w.winner_name, ''), r.core)))
),
pf AS (SELECT firm_a, firm_b FROM {PAIRS})
SELECT h.*,
       (p1.firm_a IS NOT NULL OR p2.firm_a IS NOT NULL) AS shared_owner_pair,
       (aw.edrpou IS NOT NULL) AS winner_amcu,
       (ar.edrpou IS NOT NULL) AS rival_amcu
FROM hit h
LEFT JOIN pf p1 ON p1.firm_a = h.winner AND p1.firm_b = h.named_rival
LEFT JOIN pf p2 ON p2.firm_b = h.winner AND p2.firm_a = h.named_rival
LEFT JOIN {AMCU} aw ON aw.edrpou = h.winner
LEFT JOIN {AMCU} ar ON ar.edrpou = h.named_rival
"""

# Denominators: how many winning bids there are, how many declare any subcontractor, and
# the same for lots where both firms of a shared-owner pair bid.
SQL_BASE = f"""
WITH win AS (
    SELECT tid, lot_id, edrpou AS winner, n_bidders,
           (sub_details IS NOT NULL
            AND NOT REGEXP_LIKE(LOWER(sub_details), $$.*{NEGATIVE}.*$$, 's')) AS declares,
           IFF(event_date < '2022-02-24', 'prewar', 'war') AS period
    FROM {LB} WHERE winner = edrpou
),
pair_lots AS (
    SELECT DISTINCT a.tid, a.lot_id
    FROM {LB} a JOIN {LB} b ON b.tid = a.tid AND b.lot_id = a.lot_id
    JOIN {PAIRS} p ON p.firm_a = a.edrpou AND p.firm_b = b.edrpou
    WHERE a.winner IN (p.firm_a, p.firm_b)
)
SELECT period, (p.tid IS NOT NULL) AS pair_lot, (w.n_bidders >= 2) AS contested,
       COUNT(*) AS winning_bids, COUNT_IF(w.declares) AS declare_sub
FROM win w LEFT JOIN pair_lots p ON p.tid = w.tid AND p.lot_id = w.lot_id
GROUP BY 1, 2, 3
"""

SAMPLE_DECLARED = f"""
SELECT sub_details FROM {LB} SAMPLE (5)
WHERE winner = edrpou AND sub_details IS NOT NULL
  AND NOT REGEXP_LIKE(LOWER(sub_details), $$.*{NEGATIVE}.*$$, 's')
LIMIT 200
"""


def run(cur, name, sql):
    t0 = time.perf_counter()
    cur.execute(sql)
    rows = cur.fetchall()
    cols = [c[0].lower() for c in cur.description]
    print(f"[{name}] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  rows={len(rows):,}",
          flush=True)
    return pd.DataFrame(rows, columns=cols)


def main() -> None:
    lines: list[str] = []

    def say(s=""):
        print(s)
        lines.append(s)

    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="mark_subcontract_links")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark subcontract links (read-only)'")
        base = run(cur, "denominators", SQL_BASE)
        hits = run(cur, "winner names a rival", SQL)
        sample = run(cur, "sample of declarations", SAMPLE_DECLARED)
    finally:
        conn.close()

    base[["winning_bids", "declare_sub"]] = base[["winning_bids", "declare_sub"]].apply(
        pd.to_numeric)
    # the declaration text stays in the warehouse: it can name a sole trader (ФОП), which
    # is a person's name and tax number, and project rule 8 keeps people out of outputs
    hits.drop(columns=["sub_details", "winner_name"], errors="ignore").to_csv(
        GOLD / "subcontract_links.csv", index=False)
    lots_hit = hits.drop_duplicates(["tid", "lot_id"])

    say("=" * 78)
    say("DOES THE WINNER NAME A LOSING BIDDER AS ITS SUBCONTRACTOR?")
    say("=" * 78)
    contested = base[base["contested"]]
    wb, ds = int(contested["winning_bids"].sum()), int(contested["declare_sub"].sum())
    say(f"winning bids on lots with 2+ bidders     : {wb:,}")
    say(f"  declaring a planned subcontractor      : {ds:,} ({ds / wb:.1%})")
    say(f"  naming a rival from the same lot       : {len(lots_hit):,} lots "
        f"({len(lots_hit) / max(ds, 1):.1%} of declarations)")
    say(f"     matched by EDRPOU code              : {int(lots_hit['by_code'].sum()):,}")
    for per in ("prewar", "war"):
        g = contested[contested["period"] == per]
        say(f"  {per}: {int(g['declare_sub'].sum()) / int(g['winning_bids'].sum()):.1%} of "
            f"winning bids declare a subcontractor")

    # the 188 pairs: on lots where both firms of a pair bid and one of them won, does the
    # winner name its partner? Compared with the rate among all other contested wins.
    pl = contested[contested["pair_lot"]]
    k = int(lots_hit["shared_owner_pair"].sum()); n = int(pl["winning_bids"].sum())
    K = len(lots_hit) - k; N = wb - n
    say(f"\nlots won by a firm of a shared-owner pair against its partner: {n:,}")
    if n:
        _, p = fisher_exact([[k, n - k], [K, N - K]])
        say(f"  winner names its partner as subcontractor: {k:,} ({k / n:.2%}) vs "
            f"{K / N:.3%} on all other contested lots, "
            f"{(k / n) / (K / N) if K else float('nan'):.0f}x, p = {p:.2g}")
    for lab, col in (("winner sanctioned by AMCU", "winner_amcu"),
                     ("named rival sanctioned by AMCU", "rival_amcu")):
        say(f"  {lab}: {int(lots_hit[col].sum()):,} of {len(lots_hit):,} links")

    say("\nbuyers where winners most often name a rival from the same lot:")
    top = (lots_hit.groupby(["buyer_id", "buyer_name"]).size()
           .sort_values(ascending=False).head(12))
    for (bid, name), cnt in top.items():
        say(f"  {str(name)[:60]:<62}{cnt:>5}")

    # what the declarations name, counted, never quoted (they can contain people's names)
    txt = sample["sub_details"].astype(str).str.upper()
    say(f"\nwhat {len(txt)} randomly sampled declarations name:")
    for lab, pat in (("a company (ТОВ, ПП, ПрАТ, ДП ...)", r"\b(?:ТОВ|ТЗОВ|ПП|ПРАТ|ПАТ|АТ|ДП|КП)\b"),
                     ("a sole trader (ФОП)", r"ФОП|ФІЗИЧНА ОСОБА"),
                     ("an EDRPOU code", r"\b\d{8}\b"),
                     ("no one specific (\"will be engaged\", \"up to 20%\")", None)):
        if pat:
            say(f"  {lab:<52}{txt.str.contains(pat).mean():.0%}")
        else:
            none = ~txt.str.contains(r"\b(?:ТОВ|ТЗОВ|ПП|ПРАТ|ПАТ|АТ|ДП|КП)\b|ФОП|ФІЗИЧНА ОСОБА")
            say(f"  {lab:<52}{none.mean():.0%}")

    (GOLD / "subcontract_links.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote subcontract_links.csv and subcontract_links.txt in {GOLD}")


if __name__ == "__main__":
    main()
