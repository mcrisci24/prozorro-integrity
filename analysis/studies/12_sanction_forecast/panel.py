# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Point-in-time company panel for the sanction forecast: one row per (company, prediction date).

WHAT A ROW IS
  A company eligible on prediction date t (at least one lot bid in the 12 months before t), its
  features computed ONLY from records dated before t, and its outcome: the date of the first AMCU
  decision naming it on or after t, observed up to ADMIN_END.

THE EVENT
  An AMCU decision naming the company's EDRPOU code (MC_AMCU_DECISIONS_V20261029: decisions on
  anticompetitive concerted actions in tenders, 2018-04 to 2026-09). Event date = DECISION date. The
  data has no publication date and no conduct date: the conduct usually predates the decision by one to
  three years, and publication follows it by an unknown lag. 76 undated rows are excluded. An event is
  an enforcement action, not proof of the full conduct, and its absence is not a clean record.

WHAT IS KNOWN AT t (leakage rules, each enforced in the SQL below and in the tests)
  bids, prices, wins, buyers, officers, co-bidders   tender date < t
  contacts (phone, e-mail) and service-contact screen   tender date in the 12 months before t, every t
  prior AMCU decisions (own and co-bidders')          decision date < t - PUB_LAG days
  DASU findings on tenders the company won            conclusion published in the 12 months before t
  company age                                          registration date (EDR, stable fact) < t
  Every window is 12 months at every t (v2): a longer window would exist only for later dates, and
  its presence would tell a model the calendar period (the defect of the second run).
  NOT USED: EDR owners and company status (2026 snapshot only, no history), the quiet-pair and
  strict-pair tables (built on 2019-2022 bids), and any DASU risk indicator (exists only for audited
  tenders).

SAMPLING (keeps the local pull small; rule 6)
  Every company AMCU ever named is kept; other companies are kept when HASH(edrpou) mod 100 <
  SAMPLE_PCT, the same companies at every t, with weight 100 / SAMPLE_PCT. This is a case-cohort
  design: weighted estimates are unbiased for the full population. The scoring population (latest t)
  is never sampled.

    py -3.12 analysis/studies/12_sanction_forecast/panel.py              build the training panel
    py -3.12 analysis/studies/12_sanction_forecast/panel.py --score      full population at the last t
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from lib.paths import GOLD  # noqa: E402

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from datetime import date  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = GOLD / "forecast"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
ENT = "PROZORRO.DEV.MC_V_EDR_ENTITIES_LATEST"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"

ORIGIN0 = "2021-01-01"      # first prediction date: 12 months of bid history exist (bids start 2019-12-31)
N_ORIGINS = 22               # quarterly, to 2026-04-01 (bids end 2026-04-17)
ADMIN_END = "2026-08-31"     # last day outcomes are treated as complete (decisions to 2026-09-24)
PUB_LAG = 30                 # days between a decision and the date it is assumed known
SAMPLE_PCT = 20
WINDOW = 12                  # months of history behind every feature, the same at every prediction date
CONFIG = {"lb": LB, "dec": DEC, "off": OFF, "con": CON, "ent": ENT, "mon": MON, "origin0": ORIGIN0,
          "n_origins": N_ORIGINS, "admin_end": ADMIN_END, "pub_lag": PUB_LAG, "sample_pct": SAMPLE_PCT,
          "window": WINDOW, "design": "v2 fixed windows"}
CONFIG_HASH = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()[:10]


def origins_sql(score: bool) -> str:
    if score:
        last = pd.Timestamp(ORIGIN0) + pd.DateOffset(months=3 * (N_ORIGINS - 1))
        return f"SELECT '{last.date()}'::DATE AS t"
    return (f"SELECT DATEADD(month, 3 * (ROW_NUMBER() OVER (ORDER BY SEQ4()) - 1), '{ORIGIN0}'::DATE) AS t "
            f"FROM TABLE(GENERATOR(ROWCOUNT => {N_ORIGINS}))")


def panel_sql(score: bool = False) -> str:
    keep = "TRUE" if score else f"e.code IS NOT NULL OR MOD(ABS(HASH(p.edrpou)), 100) < {SAMPLE_PCT}"
    weight = "1.0" if score else f"IFF(e.code IS NOT NULL, 1.0, {100 / SAMPLE_PCT})"
    m12 = "b.d >= DATEADD(month, -12, p.t)"
    priced = "b.nb >= 2 AND b.na = b.nb"
    return f"""
WITH o AS ({origins_sql(score)}),
lot AS (SELECT tid, lot_id, MIN(event_date)::DATE AS d, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(buyer_region) AS region,
               LEFT(ANY_VALUE(cpv), 2) AS cpv2, ANY_VALUE(n_bidders) AS nb, ANY_VALUE(winner) AS winner,
               MIN(amount) AS mn, COUNT(amount) AS na, MAX(award_amount) AS aw
        FROM {LB} GROUP BY 1, 2),
bid AS (SELECT b.tid, b.lot_id, b.edrpou, b.bidder_name, b.amount, l.d, l.buyer_id, l.region, l.cpv2, l.nb, l.winner, l.mn, l.na, l.aw
        FROM {LB} b JOIN lot l ON l.tid = b.tid AND l.lot_id = b.lot_id
        WHERE REGEXP_LIKE(b.edrpou, '^[0-9]{{8}}([0-9]{{2}})?$')),
sanc AS (SELECT TRIM(code) AS code, TRY_TO_DATE(decision_date) AS dd,
                COALESCE(body_norm, amcu_body) || '|' || decision_number || '|' || decision_date AS dk
         FROM {DEC} WHERE TRY_TO_DATE(decision_date) IS NOT NULL),
ever AS (SELECT DISTINCT TRIM(code) AS code FROM {DEC}),
pop AS (SELECT DISTINCT o.t, b.edrpou FROM o JOIN bid b ON b.d < o.t AND b.d >= DATEADD(month, -12, o.t)),
p AS (SELECT p.t, p.edrpou, {weight} AS w FROM pop p LEFT JOIN ever e ON e.code = p.edrpou WHERE {keep}),
fb AS (SELECT p.t, p.edrpou,
         COUNT_IF(b.d >= DATEADD(month, -3, p.t)) AS bids_3m, COUNT_IF(b.d >= DATEADD(month, -6, p.t)) AS bids_6m,
         COUNT_IF({m12}) AS bids_12m, COUNT(*) AS bids_24m, COUNT_IF(b.d < DATEADD(month, -12, p.t)) AS bids_prev12m,
         COUNT_IF({m12} AND b.winner = b.edrpou) AS wins_12m, COUNT_IF({m12} AND b.nb >= 2) AS comp_12m,
         COUNT_IF({m12} AND b.nb >= 2 AND b.winner = b.edrpou) AS cwins_12m,
         SUM(IFF({m12} AND b.nb >= 2, 1.0 / b.nb, 0)) AS par_12m,
         COUNT_IF({m12} AND b.nb = 1 AND b.winner = b.edrpou) AS single_wins_12m,
         SUM(IFF({m12} AND b.winner = b.edrpou, COALESCE(b.aw, 0), 0)) AS value_won_12m,
         SUM(IFF(b.d < DATEADD(month, -12, p.t) AND b.winner = b.edrpou, COALESCE(b.aw, 0), 0)) AS value_won_prev12m,
         COUNT(DISTINCT IFF({m12}, b.buyer_id, NULL)) AS buyers_12m,
         COUNT_IF({m12} AND {priced}) AS priced_12m,
         COUNT_IF({m12} AND {priced} AND b.amount = b.mn AND b.winner <> b.edrpou) AS cheapest_lost_12m,
         COUNT_IF({m12} AND {priced} AND b.winner = b.edrpou AND b.amount > b.mn) AS won_not_cheapest_12m,
         AVG(IFF({m12} AND {priced} AND b.mn > 0, LEAST(b.amount / b.mn - 1, 1), NULL)) AS mean_premium_12m,
         MODE(b.cpv2) AS cpv2, MODE(b.region) AS region, MAX(b.d) AS last_bid, MAX_BY(b.bidder_name, b.d) AS name
       FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t AND b.d >= DATEADD(month, -24, p.t) GROUP BY 1, 2),
fst AS (SELECT p.t, p.edrpou, MIN(b.d) AS first_bid FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t GROUP BY 1, 2),
fbuy AS (SELECT p.t, p.edrpou, b.buyer_id, COUNT(*) AS n, COUNT_IF(b.winner = b.edrpou) AS w
         FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t AND {m12} GROUP BY 1, 2, 3),
conc AS (SELECT t, edrpou, MAX(n) / SUM(n) AS top_buyer_share, SUM(n * n) / POWER(SUM(n), 2) AS buyer_hhi,
                MAX(w) / NULLIF(SUM(w), 0) AS top_buyer_win_share FROM fbuy GROUP BY 1, 2),
foff AS (SELECT p.t, p.edrpou, f.officer_key, COUNT(*) AS w
         FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.winner = b.edrpou AND b.d < p.t AND {m12}
         JOIN {OFF} f ON f.tid = b.tid AND f.is_person AND f.officer_key <> '' GROUP BY 1, 2, 3),
offc AS (SELECT t, edrpou, MAX(w) / SUM(w) AS top_officer_win_share, COUNT(*) AS officers_won FROM foff GROUP BY 1, 2),
co_raw AS (SELECT p.t, p.edrpou, c.edrpou AS e2, COUNT(*) AS n
           FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t AND {m12}
           JOIN bid c ON c.tid = b.tid AND c.lot_id = b.lot_id AND c.edrpou <> b.edrpou GROUP BY 1, 2, 3),
fsanc AS (SELECT code, MIN(dd) AS first_dd FROM sanc GROUP BY 1),
co AS (SELECT r.t, r.edrpou, COUNT(*) AS cobidders_12m, MAX(r.n) / SUM(r.n) AS top_cobidder_share,
              COUNT_IF(r.n >= 5) AS repeat_cobidders_12m,
              COUNT_IF(s.first_dd < DATEADD(day, -{PUB_LAG}, r.t)) AS cobidders_sanctioned
       FROM co_raw r LEFT JOIN fsanc s ON s.code = r.e2 GROUP BY 1, 2),
cd AS (SELECT c.edrpou, c.phone9, c.email, t0.d FROM {CON} c
       JOIN (SELECT tid, MIN(d) AS d FROM lot GROUP BY 1) t0 ON t0.tid = c.tid),
ck AS (SELECT o.t, cd.phone9 AS k, cd.edrpou FROM o JOIN cd ON cd.d < o.t AND cd.d >= DATEADD(month, -{WINDOW}, o.t)
         WHERE cd.phone9 IS NOT NULL
       UNION SELECT o.t, 'e:' || cd.email, cd.edrpou FROM o JOIN cd ON cd.d < o.t AND cd.d >= DATEADD(month, -{WINDOW}, o.t)
         WHERE cd.email IS NOT NULL),
kf AS (SELECT t, k, COUNT(DISTINCT edrpou) AS nf FROM ck GROUP BY 1, 2),
ct AS (SELECT ck.t, ck.edrpou, SUM(IFF(kf.nf BETWEEN 2 AND 5, kf.nf - 1, 0)) AS contact_links,
              MAX(IFF(kf.nf > 5, 1, 0)) AS uses_service_contact
       FROM ck JOIN kf ON kf.t = ck.t AND kf.k = ck.k JOIN p ON p.t = ck.t AND p.edrpou = ck.edrpou GROUP BY 1, 2),
ps AS (SELECT p.t, p.edrpou, COUNT(DISTINCT s.dk) AS prior_decisions, DATEDIFF(day, MAX(s.dd), p.t) AS days_since_decision
       FROM p JOIN sanc s ON s.code = p.edrpou AND s.dd < DATEADD(day, -{PUB_LAG}, p.t) GROUP BY 1, 2),
nx AS (SELECT p.t, p.edrpou, MIN(s.dd) AS next_dd, MIN_BY(s.dk, s.dd) AS next_dk
       FROM p JOIN sanc s ON s.code = p.edrpou AND s.dd >= p.t GROUP BY 1, 2),
mon AS (SELECT RAW_DATA:tender_id::STRING AS tid, RAW_DATA:conclusion:datePublished::TIMESTAMP_TZ::DATE AS dp,
               IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0) AS v
        FROM {MON} WHERE RAW_DATA:conclusion IS NOT NULL),
won AS (SELECT DISTINCT tid, winner AS edrpou FROM lot WHERE winner IS NOT NULL),
pdasu AS (SELECT p.t, p.edrpou, COUNT(*) AS dasu_concluded, SUM(m.v) AS dasu_violations
          FROM p JOIN won ON won.edrpou = p.edrpou JOIN mon m ON m.tid = won.tid AND m.dp < p.t
            AND m.dp >= DATEADD(month, -{WINDOW}, p.t) GROUP BY 1, 2),
edr AS (SELECT edrpou, MIN(TRY_TO_DATE(reg_date::STRING)) AS reg FROM {ENT} GROUP BY 1)
SELECT p.t, p.edrpou, p.w,
       fb.bids_3m, fb.bids_6m, fb.bids_12m, fb.bids_24m, fb.bids_prev12m, fb.wins_12m, fb.comp_12m, fb.cwins_12m, fb.par_12m,
       fb.single_wins_12m, fb.value_won_12m, fb.value_won_prev12m, fb.buyers_12m, fb.priced_12m, fb.cheapest_lost_12m,
       fb.won_not_cheapest_12m, fb.mean_premium_12m, fb.cpv2, fb.region, fb.last_bid, fb.name, fst.first_bid,
       conc.top_buyer_share, conc.buyer_hhi, conc.top_buyer_win_share, offc.top_officer_win_share, offc.officers_won,
       co.cobidders_12m, co.top_cobidder_share, co.repeat_cobidders_12m, co.cobidders_sanctioned,
       ct.contact_links, ct.uses_service_contact, ps.prior_decisions, ps.days_since_decision,
       pdasu.dasu_concluded, pdasu.dasu_violations, edr.reg, nx.next_dd, nx.next_dk
FROM p JOIN fb ON fb.t = p.t AND fb.edrpou = p.edrpou
LEFT JOIN fst ON fst.t = p.t AND fst.edrpou = p.edrpou
LEFT JOIN conc ON conc.t = p.t AND conc.edrpou = p.edrpou LEFT JOIN offc ON offc.t = p.t AND offc.edrpou = p.edrpou
LEFT JOIN co ON co.t = p.t AND co.edrpou = p.edrpou LEFT JOIN ct ON ct.t = p.t AND ct.edrpou = p.edrpou
LEFT JOIN ps ON ps.t = p.t AND ps.edrpou = p.edrpou LEFT JOIN pdasu ON pdasu.t = p.t AND pdasu.edrpou = p.edrpou
LEFT JOIN edr ON edr.edrpou = p.edrpou LEFT JOIN nx ON nx.t = p.t AND nx.edrpou = p.edrpou"""


NUMERIC_RAW = ["w", "bids_3m", "bids_6m", "bids_12m", "bids_24m", "bids_prev12m", "wins_12m", "comp_12m", "cwins_12m",
               "par_12m", "single_wins_12m", "value_won_12m", "value_won_prev12m", "buyers_12m", "priced_12m",
               "cheapest_lost_12m", "won_not_cheapest_12m", "mean_premium_12m", "top_buyer_share", "buyer_hhi",
               "top_buyer_win_share", "top_officer_win_share", "officers_won", "cobidders_12m", "top_cobidder_share",
               "repeat_cobidders_12m", "cobidders_sanctioned", "contact_links", "uses_service_contact",
               "prior_decisions", "days_since_decision", "dasu_concluded", "dasu_violations"]
DATES = ["t", "last_bid", "first_bid", "reg", "next_dd"]


def fetch(score: bool = False) -> tuple[pd.DataFrame, dict]:
    import snowflake.connector
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "sanction forecast panel (read-only)",
                                                           "STATEMENT_TIMEOUT_IN_SECONDS": 3600})
    cur = conn.cursor()
    t0 = time.time()
    cur.execute(panel_sql(score))
    df = cur.fetch_pandas_all()
    meta = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(df)}
    cur.execute(f"SELECT GET_DDL('VIEW', '{ENT}')")
    meta["edr_view_ddl"] = " ".join(cur.fetchone()[0].split())[-160:]
    conn.close()
    df.columns = [c.lower() for c in df.columns]
    return df, meta


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    """Types, then the leakage and integrity checks that must hold for every row."""
    for c in DATES:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in NUMERIC_RAW:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["edrpou"] = df["edrpou"].astype(str)
    check(df)
    return df


def check(df: pd.DataFrame) -> None:
    errs = []
    if df.duplicated(["t", "edrpou"]).any():
        errs.append("duplicate (t, edrpou)")
    if (df.last_bid >= df.t).any():
        errs.append("a feature bid on or after t")
    if (df.first_bid >= df.t).any():
        errs.append("first bid on or after t")
    if (df.next_dd < df.t).any():
        errs.append("an outcome before t")
    if ((df.t - pd.to_timedelta(df.days_since_decision, unit="D")) >= df.t - pd.Timedelta(days=PUB_LAG)).any():
        errs.append("a prior decision inside the publication lag")
    if (df.bids_12m < 1).any():
        errs.append("an ineligible company (no bid in the 12 months before t)")
    if errs:
        raise AssertionError("panel checks failed: " + "; ".join(errs))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", action="store_true", help="full population at the last prediction date")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    df, meta = fetch(a.score)
    df = tidy(df)
    name = "score_population" if a.score else "panel"
    path = OUT / f"{name}_{CONFIG_HASH}.parquet"
    df.to_parquet(path, index=False)
    meta.update({"config": CONFIG, "config_hash": CONFIG_HASH, "built": str(date.today()), "path": str(path.name),
                 "origins": int(df.t.nunique()), "companies": int(df.edrpou.nunique()),
                 "events_any": int(df.next_dd.notna().sum()), "weighted_rows": float(df.w.sum()),
                 "null_share": {c: round(float(df[c].isna().mean()), 4) for c in ("reg", "cpv2", "region", "contact_links",
                                                                                 "top_officer_win_share")}})
    (OUT / f"{name}_{CONFIG_HASH}.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "config"}, indent=1, default=str))
    print(df.groupby("t").agg(rows=("edrpou", "size"), weighted=("w", "sum"),
                              ev=("next_dd", lambda s: int(s.notna().sum()))).to_string())
    _ = np  # numpy kept for downstream callers importing this module


if __name__ == "__main__":
    main()
