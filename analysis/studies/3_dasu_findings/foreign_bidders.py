# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Who bids in Prozorro from outside Ukraine, and do they behave differently?

The question from the meeting was whether we can bring in non-Ukrainian businesses, or
businesses owned by international companies, and compare. Before sourcing anything
external, the obvious check is whether Prozorro already identifies them, and it does.
Every bid carries `tenderers[0].identifier.scheme`, which is `UA-EDR` for a Ukrainian
legal entity and a different code for a foreign one, plus an address with a country name.

This returns, per identifier scheme and bidder country, the number of firms, lot-bids and
wins, and the mean number of rival bidders on the lots they entered. That gives a direct
within-Prozorro comparison between domestic and foreign bidders without needing any
outside database, and it establishes whether the foreign slice is large enough to compare
at all before anyone spends effort acquiring one.

Scope and filters are identical to firm_entry_and_rings.py so the output lines up with
everything else in this folder.

Read-only. Aggregated in-warehouse.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import AMCU, DASU, EDR, REF, DOCS  # noqa: E402


import time
from pathlib import Path

import pandas as pd
import snowflake.connector

HERE = AMCU
LO = "2019-12-31"
T = "2022-12-31"
CREATED_MIN = "2019-01-01"
CREATED_MAX = "2023-07-01"

METHODS = [
    "belowThreshold", "aboveThreshold", "aboveThresholdUA", "aboveThresholdEU",
    "priceQuotation", "aboveThresholdUA.defense", "simple.defense",
    "closeFrameworkAgreementSelectionUA", "closeFrameworkAgreementUA", "esco",
    "requestForProposal", "competitiveOrdering", "competitiveDialogueUA",
    "competitiveDialogueEU", "competitiveDialogueUA.stage2", "competitiveDialogueEU.stage2",
]

# The VARCHAR guard again: 48.3% of the table stores the payload as a JSON string and a
# path expression against a VARCHAR returns NULL with no error.
SQL = """
WITH base AS (
    SELECT d:id::STRING AS tid,
           COALESCE(TRY_TO_TIMESTAMP_NTZ(d:tenderPeriod:endDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:auctionPeriod:startDate::STRING),
                    TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING))  AS event_date,
           d:value:currency::STRING                               AS currency,
           TRY_TO_TIMESTAMP_NTZ(d:dateModified::STRING)           AS date_modified,
           d:bids AS bids, d:awards AS awards
    FROM (SELECT IFF(TYPEOF(data) = 'VARCHAR', TRY_PARSE_JSON(data::STRING), data) AS d
          FROM PROZORRO.BRONZE.BRONZE_RAW_TENDERS WHERE data IS NOT NULL)
    WHERE d:id IS NOT NULL
      AND ARRAY_SIZE(d:bids) >= 1
      AND d:procurementMethodType::STRING IN ({methods})
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) >= '{cmin}'::TIMESTAMP_NTZ
      AND TRY_TO_TIMESTAMP_NTZ(d:dateCreated::STRING) <  '{cmax}'::TIMESTAMP_NTZ
    QUALIFY ROW_NUMBER() OVER (PARTITION BY d:id::STRING ORDER BY date_modified DESC NULLS LAST) = 1
),
scoped AS (
    SELECT tid, event_date, bids, awards FROM base
    WHERE (currency = 'UAH' OR currency IS NULL)
      AND event_date > '{lo}'::TIMESTAMP_NTZ AND event_date <= '{T}'::TIMESTAMP_NTZ
),
lb AS (
    SELECT s.tid,
           COALESCE(lv.value:relatedLot::STRING, '__single')        AS lot_id,
           bid.value:tenderers[0]:identifier:id::STRING             AS edrpou,
           UPPER(COALESCE(bid.value:tenderers[0]:identifier:scheme::STRING,
                          '(none)'))                                AS scheme,
           UPPER(COALESCE(bid.value:tenderers[0]:address:countryName_en::STRING,
                          bid.value:tenderers[0]:address:countryName::STRING,
                          '(none)'))                                AS country,
           bid.value:status::STRING                                 AS bid_status,
           lv.value:status::STRING                                  AS lot_value_status
    FROM scoped s,
         LATERAL FLATTEN(input => s.bids) bid,
         LATERAL FLATTEN(input => bid.value:lotValues, OUTER => TRUE) lv
),
clean AS (
    SELECT DISTINCT tid, lot_id, edrpou, scheme, country
    FROM lb
    WHERE edrpou IS NOT NULL AND LENGTH(edrpou) >= 8
      AND COALESCE(bid_status, '')       NOT IN ('deleted', 'draft')
      AND COALESCE(lot_value_status, '') NOT IN ('deleted', 'draft')
),
wins AS (
    SELECT s.tid, COALESCE(aw.value:lotID::STRING, '__single') AS lot_id,
           aw.value:suppliers[0]:identifier:id::STRING         AS winner
    FROM scoped s, LATERAL FLATTEN(input => s.awards, OUTER => TRUE) aw
    WHERE aw.value:status::STRING = 'active'
),
rivals AS (
    SELECT tid, lot_id, COUNT(DISTINCT edrpou) AS n_bidders FROM clean GROUP BY 1, 2
)
SELECT c.scheme, c.country,
       COUNT(DISTINCT c.edrpou)                      AS n_firms,
       COUNT(*)                                      AS n_lotbids,
       COUNT_IF(w.winner = c.edrpou)                 AS n_wins,
       AVG(r.n_bidders)                              AS mean_bidders
FROM clean c
LEFT JOIN wins   w ON w.tid = c.tid AND w.lot_id = c.lot_id
JOIN      rivals r ON r.tid = c.tid AND r.lot_id = c.lot_id
GROUP BY 1, 2
"""

COLS = ["scheme", "country", "n_firms", "n_lotbids", "n_wins", "mean_bidders"]


def main() -> None:
    sql = SQL.format(methods=", ".join(f"'{m}'" for m in METHODS),
                     cmin=CREATED_MIN, cmax=CREATED_MAX, lo=LO, T=T)
    conn = snowflake.connector.connect(connection_name="prozorro",
                                       application="cartel_foreign_bidders")
    try:
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 10800")
        cur.execute("ALTER SESSION SET QUERY_TAG = 'mark foreign bidders (read-only)'")
        t0 = time.perf_counter()
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"[foreign bidders] qid={cur.sfqid}  {time.perf_counter() - t0:.1f}s  "
              f"rows={len(rows):,}", flush=True)
    finally:
        conn.close()

    d = pd.DataFrame(rows, columns=COLS)
    for c in ("n_firms", "n_lotbids", "n_wins"):
        d[c] = pd.to_numeric(d[c])
    d["mean_bidders"] = pd.to_numeric(d["mean_bidders"], errors="coerce")
    d.to_csv(HERE / "foreign_bidders.csv", index=False, encoding="utf-8-sig")

    d["domestic"] = d["scheme"].str.contains("UA-EDR", na=False)
    g = d.groupby("domestic").agg(schemes=("scheme", "nunique"),
                                  firms=("n_firms", "sum"),
                                  lotbids=("n_lotbids", "sum"),
                                  wins=("n_wins", "sum"))
    print("\nby identifier scheme group:")
    print(f"  {'':<12}{'firms':>10}{'lot-bids':>12}{'wins':>10}{'win rate':>10}")
    for k, r in g.iterrows():
        lab = "UA-EDR" if k else "other"
        print(f"  {lab:<12}{r['firms']:>10,}{r['lotbids']:>12,}{r['wins']:>10,}"
              f"{r['wins'] / max(r['lotbids'], 1):>9.1%}")

    print("\ntop identifier schemes:")
    s = d.groupby("scheme")[["n_firms", "n_lotbids"]].sum().sort_values(
        "n_lotbids", ascending=False).head(12)
    for k, r in s.iterrows():
        print(f"  {k:<28}{r['n_firms']:>9,} firms{r['n_lotbids']:>12,} lot-bids")

    print("\ntop non-Ukraine bidder countries:")
    c = d[~d["country"].isin(["UA", "UKRAINE", "УКРАЇНА", "(NONE)"])]
    cc = c.groupby("country")[["n_firms", "n_lotbids", "n_wins"]].sum().sort_values(
        "n_lotbids", ascending=False).head(15)
    for k, r in cc.iterrows():
        print(f"  {k:<28}{r['n_firms']:>8,} firms{r['n_lotbids']:>10,} bids"
              f"{r['n_wins']:>9,} wins")
    tot = d["n_lotbids"].sum()
    print(f"\n  non-Ukraine share of all lot-bids: "
          f"{c['n_lotbids'].sum() / tot:.3%} of {tot:,}")
    print("\nwrote foreign_bidders.csv")


if __name__ == "__main__":
    main()
