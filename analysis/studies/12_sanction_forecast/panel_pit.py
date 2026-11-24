# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Point-in-time panel (design v3) for the controlled experiments E0-E5. The v2 panel (panel.py) is kept as is.

Differences from v2, each switchable in the experiments so their effects can be separated:

  POPULATION  v2 sampled every company EVER named by AMCU (through Sep 2026) at weight 1: future-informed.
              v3 samples on what is known at each prediction date t only:
                stratum H (weight 1): an AMCU finding against the company already public at t, OR a co-bidder
                                      with a finding public at t, OR 20+ lot bids in the 12 months before t
                stratum L (weight 4): everyone else, kept when HASH(edrpou) mod 100 < 25
              Rows of the v2 sample are kept too (w_old), so E0 can be rerun on the same rows.
  AVAILABILITY  v2 treated a decision as known 30 days after its decision date.
              v3 uses the date it was first listed in the weekly register snapshots (MC_AMCU_PIT_V20261124,
              built by amcu_point_in_time.py --load). Rows decided before the first snapshot (June 2021) or
              never seen in a snapshot keep decision date + 30 days, flagged (seen_src).
              Both versions of every history feature are pulled (*_dd and *_pub).
  LABELS      next_dd (decision date of the next finding on or after t) as before, plus next_seen (when that
              finding was first listed), so a training label can be cut at what was public at the cutoff.

Nothing here uses court status (appeal outcomes are later information).

    py -3.12 analysis/studies/12_sanction_forecast/panel_pit.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import GOLD  # noqa: E402

import hashlib  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from datetime import date  # noqa: E402

import pandas as pd  # noqa: E402

import panel as P  # noqa: E402

PIT_TABLE = "PROZORRO.DEV.MC_AMCU_PIT_V20261124"
H_BIDS = 20
L_PCT = 25
CONFIG = {**P.CONFIG, "design": "v3 point-in-time", "pit_table": PIT_TABLE, "h_bids": H_BIDS, "l_pct": L_PCT}
CONFIG_HASH = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()[:10]
OUT = GOLD / "forecast"


def panel_sql(origin: str | None = None, lb: str = P.LB, con: str = P.CON, off: str = P.OFF) -> str:
    """Research panel by default. With `origin`, one prediction date and the whole eligible population (scoring);
    lb / con / off can point at the live tables."""
    m12 = "b.d >= DATEADD(month, -12, p.t)"
    priced = "b.nb >= 2 AND b.na = b.nb"
    W = P.WINDOW
    return f"""
WITH o AS ({P.origins_sql(False) if origin is None else f"SELECT '{origin}'::DATE AS t"}),
lot AS (SELECT tid, lot_id, MIN(event_date)::DATE AS d, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(buyer_region) AS region,
               LEFT(ANY_VALUE(cpv), 2) AS cpv2, ANY_VALUE(n_bidders) AS nb, ANY_VALUE(winner) AS winner,
               MIN(amount) AS mn, COUNT(amount) AS na, MAX(award_amount) AS aw
        FROM {lb} GROUP BY 1, 2),
bid AS (SELECT b.tid, b.lot_id, b.edrpou, b.bidder_name, b.amount, l.d, l.buyer_id, l.region, l.cpv2, l.nb, l.winner, l.mn, l.na, l.aw
        FROM {lb} b JOIN lot l ON l.tid = b.tid AND l.lot_id = b.lot_id
        WHERE REGEXP_LIKE(b.edrpou, '^[0-9]{{8}}([0-9]{{2}})?$')),
pit AS (SELECT code, dd, MIN(first_seen) AS first_seen, BOOLOR_AGG(left_censored) AS left_censored FROM {PIT_TABLE} GROUP BY 1, 2),
sanc AS (SELECT TRIM(d.code) AS code, TRY_TO_DATE(d.decision_date) AS dd,
                COALESCE(d.body_norm, d.amcu_body) || '|' || d.decision_number || '|' || d.decision_date AS dk,
                CASE WHEN pit.code IS NULL OR pit.left_censored THEN DATEADD(day, {P.PUB_LAG}, TRY_TO_DATE(d.decision_date))
                     ELSE pit.first_seen END AS seen,
                CASE WHEN pit.code IS NULL THEN 'not_in_snapshots' WHEN pit.left_censored THEN 'left_censored' ELSE 'snapshot' END AS seen_src
         FROM {P.DEC} d LEFT JOIN pit ON pit.code = TRIM(d.code) AND pit.dd = TRY_TO_DATE(d.decision_date)
         WHERE TRY_TO_DATE(d.decision_date) IS NOT NULL),
ever AS (SELECT DISTINCT TRIM(code) AS code FROM {P.DEC}),
pop AS (SELECT o.t, b.edrpou, COUNT(*) AS bids_12m_all FROM o JOIN bid b ON b.d < o.t AND b.d >= DATEADD(month, -12, o.t) GROUP BY 1, 2),
fsanc_pub AS (SELECT code, MIN(seen) AS first_seen FROM sanc GROUP BY 1),
fsanc_dd AS (SELECT code, MIN(dd) AS first_dd FROM sanc GROUP BY 1),
own_pub AS (SELECT p.t, p.edrpou FROM pop p JOIN fsanc_pub s ON s.code = p.edrpou AND s.first_seen < p.t),
cob_pub AS (SELECT DISTINCT p.t, p.edrpou FROM pop p
            JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t AND b.d >= DATEADD(month, -12, p.t)
            JOIN bid c ON c.tid = b.tid AND c.lot_id = b.lot_id AND c.edrpou <> b.edrpou
            JOIN fsanc_pub s ON s.code = c.edrpou AND s.first_seen < p.t),
p AS (SELECT * FROM (SELECT pop.t, pop.edrpou,
             IFF(own_pub.edrpou IS NOT NULL OR cob_pub.edrpou IS NOT NULL OR pop.bids_12m_all >= {H_BIDS}, 'H', 'L') AS stratum,
             IFF(own_pub.edrpou IS NOT NULL OR cob_pub.edrpou IS NOT NULL OR pop.bids_12m_all >= {H_BIDS}, 1.0,
                 IFF(MOD(ABS(HASH(pop.edrpou)), 100) < {L_PCT}, {100 / L_PCT}, 0.0)) AS w_pit,
             IFF(e.code IS NOT NULL, 1.0, IFF(MOD(ABS(HASH(pop.edrpou)), 100) < {P.SAMPLE_PCT}, {100 / P.SAMPLE_PCT}, 0.0)) AS w_old
      FROM pop LEFT JOIN own_pub ON own_pub.t = pop.t AND own_pub.edrpou = pop.edrpou
      LEFT JOIN cob_pub ON cob_pub.t = pop.t AND cob_pub.edrpou = pop.edrpou
      LEFT JOIN ever e ON e.code = pop.edrpou) WHERE {'TRUE' if origin else 'w_pit > 0 OR w_old > 0'}),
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
         JOIN {off} f ON f.tid = b.tid AND f.is_person AND f.officer_key <> '' GROUP BY 1, 2, 3),
offc AS (SELECT t, edrpou, MAX(w) / SUM(w) AS top_officer_win_share, COUNT(*) AS officers_won FROM foff GROUP BY 1, 2),
co_raw AS (SELECT p.t, p.edrpou, c.edrpou AS e2, COUNT(*) AS n
           FROM p JOIN bid b ON b.edrpou = p.edrpou AND b.d < p.t AND {m12}
           JOIN bid c ON c.tid = b.tid AND c.lot_id = b.lot_id AND c.edrpou <> b.edrpou GROUP BY 1, 2, 3),
co AS (SELECT r.t, r.edrpou, COUNT(*) AS cobidders_12m, MAX(r.n) / SUM(r.n) AS top_cobidder_share,
              COUNT_IF(r.n >= 5) AS repeat_cobidders_12m,
              COUNT_IF(sd.first_dd < DATEADD(day, -{P.PUB_LAG}, r.t)) AS cobidders_sanctioned_dd,
              COUNT_IF(sp.first_seen < r.t) AS cobidders_sanctioned_pub
       FROM co_raw r LEFT JOIN fsanc_dd sd ON sd.code = r.e2 LEFT JOIN fsanc_pub sp ON sp.code = r.e2 GROUP BY 1, 2),
cd AS (SELECT c.edrpou, c.phone9, c.email, t0.d FROM {con} c
       JOIN (SELECT tid, MIN(d) AS d FROM lot GROUP BY 1) t0 ON t0.tid = c.tid),
ck AS (SELECT o.t, cd.phone9 AS k, cd.edrpou FROM o JOIN cd ON cd.d < o.t AND cd.d >= DATEADD(month, -{W}, o.t)
         WHERE cd.phone9 IS NOT NULL
       UNION SELECT o.t, 'e:' || cd.email, cd.edrpou FROM o JOIN cd ON cd.d < o.t AND cd.d >= DATEADD(month, -{W}, o.t)
         WHERE cd.email IS NOT NULL),
kf AS (SELECT t, k, COUNT(DISTINCT edrpou) AS nf FROM ck GROUP BY 1, 2),
ct AS (SELECT ck.t, ck.edrpou, SUM(IFF(kf.nf BETWEEN 2 AND 5, kf.nf - 1, 0)) AS contact_links,
              MAX(IFF(kf.nf > 5, 1, 0)) AS uses_service_contact
       FROM ck JOIN kf ON kf.t = ck.t AND kf.k = ck.k JOIN p ON p.t = ck.t AND p.edrpou = ck.edrpou GROUP BY 1, 2),
ps AS (SELECT p.t, p.edrpou,
              COUNT(DISTINCT IFF(s.dd < DATEADD(day, -{P.PUB_LAG}, p.t), s.dk, NULL)) AS prior_decisions_dd,
              DATEDIFF(day, MAX(IFF(s.dd < DATEADD(day, -{P.PUB_LAG}, p.t), s.dd, NULL)), p.t) AS days_since_decision_dd,
              COUNT(DISTINCT IFF(s.seen < p.t AND s.dd < p.t, s.dk, NULL)) AS prior_decisions_pub,
              DATEDIFF(day, MAX(IFF(s.seen < p.t AND s.dd < p.t, s.dd, NULL)), p.t) AS days_since_decision_pub
       FROM p JOIN sanc s ON s.code = p.edrpou AND s.dd < p.t GROUP BY 1, 2),
nx AS (SELECT p.t, p.edrpou, MIN(s.dd) AS next_dd, MIN_BY(s.dk, s.dd) AS next_dk, MIN_BY(s.seen, s.dd) AS next_seen,
              MIN_BY(s.seen_src, s.dd) AS next_seen_src
       FROM p JOIN sanc s ON s.code = p.edrpou AND s.dd >= p.t GROUP BY 1, 2),
mon AS (SELECT RAW_DATA:tender_id::STRING AS tid, RAW_DATA:conclusion:datePublished::TIMESTAMP_TZ::DATE AS dp,
               IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0) AS v
        FROM {P.MON} WHERE RAW_DATA:conclusion IS NOT NULL),
won AS (SELECT DISTINCT tid, winner AS edrpou FROM lot WHERE winner IS NOT NULL),
pdasu AS (SELECT p.t, p.edrpou, COUNT(*) AS dasu_concluded, SUM(m.v) AS dasu_violations
          FROM p JOIN won ON won.edrpou = p.edrpou JOIN mon m ON m.tid = won.tid AND m.dp < p.t
            AND m.dp >= DATEADD(month, -{W}, p.t) GROUP BY 1, 2),
edr AS (SELECT edrpou, MIN(TRY_TO_DATE(reg_date::STRING)) AS reg FROM {P.ENT} GROUP BY 1)
SELECT p.t, p.edrpou, p.stratum, p.w_pit, p.w_old,
       fb.bids_3m, fb.bids_6m, fb.bids_12m, fb.bids_24m, fb.bids_prev12m, fb.wins_12m, fb.comp_12m, fb.cwins_12m, fb.par_12m,
       fb.single_wins_12m, fb.value_won_12m, fb.value_won_prev12m, fb.buyers_12m, fb.priced_12m, fb.cheapest_lost_12m,
       fb.won_not_cheapest_12m, fb.mean_premium_12m, fb.cpv2, fb.region, fb.last_bid, fb.name, fst.first_bid,
       conc.top_buyer_share, conc.buyer_hhi, conc.top_buyer_win_share, offc.top_officer_win_share, offc.officers_won,
       co.cobidders_12m, co.top_cobidder_share, co.repeat_cobidders_12m, co.cobidders_sanctioned_dd, co.cobidders_sanctioned_pub,
       ct.contact_links, ct.uses_service_contact, ps.prior_decisions_dd, ps.days_since_decision_dd,
       ps.prior_decisions_pub, ps.days_since_decision_pub,
       pdasu.dasu_concluded, pdasu.dasu_violations, edr.reg, nx.next_dd, nx.next_dk, nx.next_seen, nx.next_seen_src
FROM p JOIN fb ON fb.t = p.t AND fb.edrpou = p.edrpou
LEFT JOIN fst ON fst.t = p.t AND fst.edrpou = p.edrpou
LEFT JOIN conc ON conc.t = p.t AND conc.edrpou = p.edrpou LEFT JOIN offc ON offc.t = p.t AND offc.edrpou = p.edrpou
LEFT JOIN co ON co.t = p.t AND co.edrpou = p.edrpou LEFT JOIN ct ON ct.t = p.t AND ct.edrpou = p.edrpou
LEFT JOIN ps ON ps.t = p.t AND ps.edrpou = p.edrpou LEFT JOIN pdasu ON pdasu.t = p.t AND pdasu.edrpou = p.edrpou
LEFT JOIN edr ON edr.edrpou = p.edrpou LEFT JOIN nx ON nx.t = p.t AND nx.edrpou = p.edrpou"""


NUM = ["w_pit", "w_old", "bids_3m", "bids_6m", "bids_12m", "bids_24m", "bids_prev12m", "wins_12m", "comp_12m", "cwins_12m",
       "par_12m", "single_wins_12m", "value_won_12m", "value_won_prev12m", "buyers_12m", "priced_12m", "cheapest_lost_12m",
       "won_not_cheapest_12m", "mean_premium_12m", "top_buyer_share", "buyer_hhi", "top_buyer_win_share",
       "top_officer_win_share", "officers_won", "cobidders_12m", "top_cobidder_share", "repeat_cobidders_12m",
       "cobidders_sanctioned_dd", "cobidders_sanctioned_pub", "contact_links", "uses_service_contact",
       "prior_decisions_dd", "days_since_decision_dd", "prior_decisions_pub", "days_since_decision_pub",
       "dasu_concluded", "dasu_violations"]
DATES = ["t", "last_bid", "first_bid", "reg", "next_dd", "next_seen"]


def tidy(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [c.lower() for c in df.columns]
    for c in DATES:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in NUM:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["edrpou"] = df.edrpou.astype(str)
    check(df)
    return df


def check(df: pd.DataFrame) -> None:
    errs = []
    if df.duplicated(["t", "edrpou"]).any():
        errs.append("duplicate (t, edrpou)")
    if (df.last_bid >= df.t).any() or (df.first_bid >= df.t).any():
        errs.append("a feature bid on or after t")
    if (df.next_dd < df.t).any():
        errs.append("an outcome before t")
    neg = int((df.next_seen < df.next_dd).sum())      # register date errors: 2 entries in the whole register
    if neg > max(5, 0.001 * df.next_seen.notna().sum()):
        errs.append(f"outcomes listed before their decision date ({neg} rows)")
    if ((df.w_pit <= 0) & (df.w_old <= 0)).any():
        errs.append("a row in neither sample")
    if (df.prior_decisions_pub > df.prior_decisions_dd + 50).any():
        errs.append("implausible prior-decision counts")
    if errs:
        raise AssertionError("v3 panel checks failed: " + "; ".join(errs))


def main() -> None:
    import snowflake.connector
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "sanction forecast panel v3 (read-only)",
                                                           "STATEMENT_TIMEOUT_IN_SECONDS": 3600})
    cur = conn.cursor()
    t0 = time.time()
    cur.execute(panel_sql())
    df = cur.fetch_pandas_all()
    meta = {"qid": cur.sfqid, "seconds": round(time.time() - t0, 1), "rows": len(df), "config": CONFIG,
            "config_hash": CONFIG_HASH, "built": str(date.today())}
    conn.close()
    df = tidy(df)
    path = OUT / f"panel_pit_{CONFIG_HASH}.parquet"
    df.to_parquet(path, index=False)
    meta.update({"path": path.name, "pit_rows": int((df.w_pit > 0).sum()), "old_rows": int((df.w_old > 0).sum()),
                 "both": int(((df.w_pit > 0) & (df.w_old > 0)).sum()), "stratum_H": int((df.stratum == "H").sum()),
                 "pit_weighted": float(df.w_pit.sum()), "old_weighted": float(df.w_old.sum()),
                 "seen_src_of_outcomes": df.next_seen_src.value_counts().to_dict()})
    (OUT / f"panel_pit_{CONFIG_HASH}.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "config"}, indent=1, default=str))


if __name__ == "__main__":
    main()


def build_eval(dates: list[str]) -> pd.DataFrame:
    """Full (unsampled) eligible population on each evaluation date, dated tables, cached per date.

    The weighted point-in-time sample is design-unbiased, but its low-risk stratum is a fixed 25% of companies, so
    its sampling error is correlated across dates. Evaluating on the whole population removes that noise."""
    import snowflake.connector
    cache = OUT / "eval_population"
    cache.mkdir(exist_ok=True)
    frames = []
    conn = None
    for d in dates:
        f = cache / f"eval_{CONFIG_HASH}_{d}.parquet"
        if not f.exists():
            conn = conn or snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                                       session_parameters={"QUERY_TAG": "sanction forecast eval population (read-only)"})
            cur = conn.cursor()
            t0 = time.time()
            cur.execute(panel_sql(origin=d))
            x = cur.fetch_pandas_all()
            x.columns = [c.lower() for c in x.columns]
            x["w_pit"], x["w_old"] = 1.0, 1.0
            x = tidy(x)
            x.to_parquet(f, index=False)
            print(f"eval population {d}: {len(x)} rows, query {cur.sfqid}, {time.time() - t0:.0f}s", flush=True)
        frames.append(pd.read_parquet(f))
    if conn:
        conn.close()
    return pd.concat(frames, ignore_index=True)
