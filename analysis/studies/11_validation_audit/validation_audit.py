# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Independent validation audit of every risk signal: exact counts, clustered uncertainty, time, value.

Answers the methodological questions raised on 24 Nov 2026 (docs/audit/P11, assessment section 1),
on the DATED tables only (bids MC_V_LOT_BIDS_UNMASKED of 5 Nov 2026, contacts V20261106,
officers V20261107, AMCU decisions V20261029, DASU monitorings as loaded 23 Apr 2026), so every
number is reproducible. The live tables change nightly and are not used.

  S1  Cheapest bid lost vs unlawful rejection: exact counts, rates of ALL concluded audits and of
      audits with a violation, Wilson and Katz intervals, buyer-clustered bootstrap, by year.
  S2  Audit status at row level: conclusion x violationOccurred x violationType x status.
  S3  Forward test of the tie signals (bids before 2023, first AMCU decision 2023+): exact counts,
      bootstrap clustered by AMCU decision (co-defendants share an outcome).
  S4  Rolling out-of-time test of buyer- and officer-level favored suppliers: flags from bids
      before 1 Jan T only, outcomes on tenders in year T.
  S5  Incremental value among AUDITED tenders (conditional audit yield, not population screening):
      basic characteristics, official indicators and monitoring reasons, the cheapest-bid rule,
      then our signals; trained on audits opened 2020-2022, tested on 2023-2024.
  S6  Money: what DASU's elimination result records; post-stratified extrapolation from audited to
      never-audited tenders as a scenario, kept apart from statistical intervals.

Aggregates and audited-tender rows only; nothing is written to the warehouse.
Output: data/gold/validation_audit.json.

    py -3.12 analysis/run.py validation_audit
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "8_sanctions_and_triage"))
from lib.paths import GOLD  # noqa: E402

import json  # noqa: E402
import time  # noqa: E402
from math import exp, log, sqrt  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import snowflake.connector  # noqa: E402
from scipy.stats import poisson  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402

import review_score as RS  # noqa: E402  (its forward-test SQL, reused unchanged)

OUT = GOLD / "validation_audit.json"
LB = "PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED"
MON = "PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS"
OFF = "PROZORRO.DEV.MC_TENDER_OFFICERS_V20261107"
CON = "PROZORRO.DEV.MC_BID_CONTACTS_V20261106"
PAIRS = "PROZORRO.DEV.MC_V_STRICT_PAIRS"
DEC = "PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029"
RNG = np.random.default_rng(2026)
B = 2000                              # bootstrap resamples
REJ = ("sas24-3-2", "sas24-3-2-1", "sas24-3-5", "sas24-3-15", "sas-3-2", "sas-3-2-1", "sas-3-5")
UR = "ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()))"
SR = "ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()))"

LOTS = f"""l AS (
  SELECT tid, lot_id, ANY_VALUE(event_date)::DATE AS d, ANY_VALUE(buyer_id) AS buyer_id,
         COALESCE(ANY_VALUE(buyer_kind), '(none)') AS kind, ANY_VALUE(n_bidders) AS nb,
         MAX(IFF(edrpou = winner, amount, NULL)) AS w, MIN(amount) AS m, COUNT(amount) AS na
  FROM {LB} WHERE n_bidders >= 2 AND winner IS NOT NULL
  GROUP BY 1, 2 HAVING na = nb AND w IS NOT NULL AND m > 0),
t AS (SELECT tid, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(kind) AS kind, MIN(d) AS d, MAX(nb) AS nb,
             SUM(w) AS value, MAX(IFF(w > m, 1, 0)) AS flag, SUM(IFF(w > m AND w <= 2 * m, w - m, 0)) AS gap
      FROM l GROUP BY 1)"""
MO = f"""mo AS (
  SELECT RAW_DATA:tender_id::STRING AS tid, MIN(YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ)) AS my,
         MAX(IFF(RAW_DATA:conclusion IS NOT NULL, 1, 0)) AS concluded,
         MAX(IFF(RAW_DATA:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS viol,
         MAX(IFF({UR}, 1, 0)) AS ur, MAX(IFF({SR}, 1, 0)) AS sr
  FROM {MON} WHERE YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) BETWEEN 2020 AND 2024 GROUP BY 1)"""

LOG: list[dict] = []


def q(cur, name: str, sql: str) -> pd.DataFrame:
    t0 = time.time()
    cur.execute(sql)
    cols = [d[0].lower() for d in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)
    LOG.append({"query": name, "qid": cur.sfqid, "sec": round(time.time() - t0, 1), "rows": len(df)})
    print(LOG[-1], flush=True)
    return df


def num(df: pd.DataFrame, skip=()) -> pd.DataFrame:
    for c in df.columns:
        if c not in skip:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def katz(k1, n1, k0, n0, z=1.96):
    if min(k1, k0) == 0:
        return (float("nan"),) * 3
    r = (k1 / n1) / (k0 / n0)
    se = sqrt(1 / k1 - 1 / n1 + 1 / k0 - 1 / n0)
    return (r, exp(log(r) - z * se), exp(log(r) + z * se))


def cluster_boot(g: pd.DataFrame, cl: str, k1: str, n1: str, k0: str, n0: str) -> dict:
    """Bootstrap over clusters (rows of g are clusters with counts): rate1, rate0, ratio, difference."""
    a = g[[k1, n1, k0, n0]].to_numpy(float)
    idx = RNG.integers(0, len(a), size=(B, len(a)))
    s = a[idx].sum(axis=1)
    r1, r0 = s[:, 0] / s[:, 1], s[:, 2] / s[:, 3]
    with np.errstate(divide="ignore", invalid="ignore"):
        rr = r1 / r0
    pct = lambda x: [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]
    return {"clusters": int(len(a)), "rate1": pct(r1), "rate0": pct(r0), "ratio": pct(rr[np.isfinite(rr)]),
            "diff": pct(r1 - r0)}


def summarize(k1, n1, k0, n0) -> dict:
    r, lo, hi = katz(k1, n1, k0, n0)
    return {"k1": int(k1), "n1": int(n1), "rate1": k1 / n1, "ci1": wilson(k1, n1),
            "k0": int(k0), "n0": int(n0), "rate0": k0 / n0, "ci0": wilson(k0, n0),
            "ratio": r, "ratio_ci_katz": [lo, hi]}


# ----------------------------------------------------------------------------------------- S1
def s1_cheapest(cur) -> dict:
    d = num(q(cur, "S1 cheapest-lost by buyer x flag x year", f"""WITH {LOTS}, {MO}
      SELECT t.buyer_id, t.flag, mo.my AS y, COUNT(*) AS audited, SUM(concluded) AS conc, SUM(viol) AS viol,
             SUM(ur) AS ur, SUM(sr) AS sr, SUM(IFF(concluded = 1, gap, 0)) AS gap_conc, SUM(IFF(ur = 1, gap, 0)) AS gap_ur
      FROM t JOIN mo ON mo.tid = t.tid GROUP BY 1, 2, 3"""), skip=("buyer_id",))
    f, u = d[d.flag == 1], d[d.flag == 0]
    out = {"of_concluded": summarize(f.ur.sum(), f.conc.sum(), u.ur.sum(), u.conc.sum()),
           "of_violation_found": summarize(f.ur.sum(), f.viol.sum(), u.ur.sum(), u.viol.sum()),
           "legacy_reconciliation": "C22/C23 reported 295/2,667 vs 3/3,088 (ratio 114): denominators were audits "
                                    "WITH a violation, on the live tables of 19-24 Nov; of all concluded audits on "
                                    "the dated table the ratio is reported here"}
    per_b = (d.assign(k1=np.where(d.flag == 1, d.ur, 0), n1=np.where(d.flag == 1, d.conc, 0),
                      k0=np.where(d.flag == 0, d.ur, 0), n0=np.where(d.flag == 0, d.conc, 0))
             .groupby("buyer_id")[["k1", "n1", "k0", "n0"]].sum())
    out["buyer_clustered"] = cluster_boot(per_b, "buyer_id", "k1", "n1", "k0", "n0")
    out["top_buyer_share_of_flagged_ur"] = float(per_b.k1.max() / per_b.k1.sum())
    gb = d[d.flag == 1].groupby("buyer_id")[["gap_conc", "gap_ur"]].sum()
    a = gb.to_numpy(float)
    idx = RNG.integers(0, len(a), size=(B, len(a)))
    s = a[idx].sum(axis=1)
    out["gap_share_confirmed"] = {"point": float(gb.gap_ur.sum() / gb.gap_conc.sum()),
                                  "buyer_clustered_ci": [float(np.percentile(s[:, 1] / s[:, 0], 2.5)),
                                                         float(np.percentile(s[:, 1] / s[:, 0], 97.5))]}
    by_y = d.groupby(["y", "flag"])[["conc", "viol", "ur"]].sum().reset_index()
    out["by_year"] = [{"y": int(r.y), "flag": int(r.flag), "concluded": int(r.conc), "ur": int(r.ur),
                       "rate": r.ur / r.conc if r.conc else None} for r in by_y.itertuples()]
    return out


# ----------------------------------------------------------------------------------------- S2
def s2_status(cur) -> dict:
    x = q(cur, "S2 audit status cross-tab", f"""SELECT COALESCE(RAW_DATA:status::STRING, '(null)') AS status,
        IFF(RAW_DATA:conclusion IS NULL, 'no', 'yes') AS conclusion,
        CASE WHEN RAW_DATA:conclusion:violationOccurred IS NULL THEN 'null'
             WHEN RAW_DATA:conclusion:violationOccurred::BOOLEAN THEN 'true' ELSE 'false' END AS violation_occurred,
        CASE WHEN RAW_DATA:conclusion:violationType IS NULL THEN 'null'
             WHEN ARRAY_SIZE(RAW_DATA:conclusion:violationType) = 0 THEN 'empty' ELSE 'non-empty' END AS violation_type,
        COUNT(*) AS n FROM {MON} GROUP BY 1, 2, 3, 4 ORDER BY n DESC""")
    codes = q(cur, "S2 violation codes in 2025-26", f"""SELECT IFF(YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) >= 2025, '2025+', '2020-24') AS period,
        f.value::STRING AS code, COUNT(*) AS n FROM {MON}, LATERAL FLATTEN(input => RAW_DATA:conclusion:violationType) f
        WHERE YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) >= 2020 GROUP BY 1, 2 QUALIFY ROW_NUMBER() OVER (PARTITION BY period ORDER BY n DESC) <= 6""")
    x["n"] = pd.to_numeric(x["n"])
    mismatch = x[((x.violation_occurred == "true") & (x.violation_type != "non-empty")) |
                 ((x.violation_occurred == "false") & (x.violation_type == "non-empty"))]
    return {"table": x.to_dict("records"), "mismatch_rows": int(mismatch.n.sum()),
            "codes": codes.to_dict("records")}


# ----------------------------------------------------------------------------------------- S3
def s3_forward(cur) -> dict:
    base = RS.sql("2023-01-01")
    df = num(q(cur, "S3 forward ties (firm level)", f"""SELECT b.edrpou, b.contact_partners, b.owner_tie, b.quiet_pair, b.first_d, dn.dn
        FROM ({base}) b LEFT JOIN (SELECT TRIM(code) AS code,
                                          MIN_BY(COALESCE(body_norm, amcu_body) || '|' || decision_number || '|' || decision_date,
                                                 TRY_TO_DATE(decision_date)) AS dn
                                    FROM {DEC} GROUP BY 1) dn ON dn.code = b.edrpou"""),
             skip=("edrpou", "first_d", "dn"))
    df = df[df.first_d.isna() | (df.first_d.fillna("") >= "2023-01-01")].copy()
    df["y"] = df.first_d.notna().astype(int)
    df["contact_tie"] = (df.contact_partners > 0).astype(int)
    for c in ("owner_tie", "quiet_pair"):
        df[c] = df[c].astype(str).str.lower().isin(["true", "1"]).astype(int)
    df["ties"] = df[["contact_tie", "owner_tie", "quiet_pair"]].sum(axis=1)
    df["cluster"] = np.where(df.y == 1, "d:" + df.dn.fillna("?").astype(str), "f:" + df.edrpou)
    out = {"firms": int(len(df)), "sanctioned": int(df.y.sum())}
    for name, mask in (("contact_tie", df.contact_tie == 1), ("owner_tie", df.owner_tie == 1),
                       ("quiet_pair", df.quiet_pair == 1), ("ties_1plus", df.ties >= 1), ("ties_2plus", df.ties >= 2)):
        g = df.assign(k1=(mask & (df.y == 1)).astype(int), n1=mask.astype(int),
                      k0=(~mask & (df.y == 1)).astype(int), n0=(~mask).astype(int)).groupby("cluster")[["k1", "n1", "k0", "n0"]].sum()
        out[name] = {**summarize(g.k1.sum(), g.n1.sum(), g.k0.sum(), g.n0.sum()),
                     "decision_clustered": cluster_boot(g, "cluster", "k1", "n1", "k0", "n0")}
    out["decisions_among_positives"] = int(df[df.y == 1].dn.nunique())
    return out


# ----------------------------------------------------------------------------------------- S4
def unit_src(unit: str) -> tuple[str, str]:
    if unit == "buyer":
        return LB, "buyer_id"
    return (f"(SELECT lb.*, o.officer_key FROM {LB} lb JOIN {OFF} o ON o.tid = lb.tid "
            f"WHERE o.is_person AND o.officer_key <> '')", "officer_key")


def favored_flags(cur, unit: str, T: str) -> pd.DataFrame:
    src, col = unit_src(unit)
    b = num(q(cur, f"S4 {unit} relationships before {T}", f"""WITH comp AS (
        SELECT {col} AS unit, edrpou, winner, 1.0 / n_bidders AS inv_n FROM {src}
        WHERE event_date < '{T}' AND n_bidders >= 2 AND winner IS NOT NULL AND {col} IS NOT NULL),
      bs AS (SELECT unit, edrpou, COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins, SUM(inv_n) AS par FROM comp GROUP BY 1, 2),
      tot AS (SELECT edrpou, SUM(bids) AS b, SUM(wins) AS w, SUM(par) AS p FROM bs GROUP BY 1)
      SELECT bs.unit, bs.edrpou, bs.bids, bs.wins, bs.par, t.b - bs.bids AS bids_else, t.w - bs.wins AS wins_else,
             t.p - bs.par AS par_else
      FROM bs JOIN tot t ON t.edrpou = bs.edrpou WHERE bs.bids >= 10 AND t.b - bs.bids >= 10"""), skip=("unit", "edrpou"))
    if b.empty:
        return b.assign(favored=False)
    b["expected"] = (b.wins_else / b.par_else.clip(lower=1e-9)) * b.par
    b["ratio"] = b.wins / b.expected.clip(lower=0.5)
    b["p"] = poisson.sf(b.wins - 1, b.expected.clip(lower=1e-9))
    order = b.p.rank(method="first")
    b["q"] = (b.p * len(b) / order).sort_values(ascending=False).cummin().reindex(b.index).clip(upper=1)
    b["favored"] = (b.q < 0.01) & (b.ratio >= 2)
    return b


def values_cte(rows: list[tuple]) -> str:
    """A VALUES list as a UNION ALL of chunks under Snowflake's 16,384-row limit; strings escaped."""
    esc = lambda s: str(s).replace("'", "''")
    fmt = lambda r: "(" + ", ".join(str(v) if isinstance(v, (int, np.integer)) else f"'{esc(v)}'" for v in r) + ")"
    chunks = [rows[i:i + 15000] for i in range(0, len(rows), 15000)]
    return " UNION ALL ".join("SELECT * FROM VALUES " + ", ".join(fmt(r) for r in c) for c in chunks)


def favored_eval(cur, unit: str, T: str, flags: pd.DataFrame) -> pd.DataFrame:
    src, col = unit_src(unit)
    fav = flags[flags.favored]
    if fav.empty:
        return pd.DataFrame()
    values = values_cte(list(zip(fav.unit, fav.edrpou)))
    T1 = f"{int(T[:4]) + 1}-01-01"
    return num(q(cur, f"S4 {unit} outcomes in {T[:4]}", f"""WITH fav (unit, edrpou) AS ({values}),
      w AS (SELECT DISTINCT tid, {col} AS unit, winner FROM {src}
            WHERE event_date >= '{T}' AND event_date < '{T1}' AND n_bidders >= 2 AND winner IS NOT NULL
              AND {col} IN (SELECT unit FROM fav)),
      tw AS (SELECT w.tid, ANY_VALUE(w.unit) AS unit, MAX(IFF(f.edrpou IS NOT NULL, 1, 0)) AS favored
             FROM w LEFT JOIN fav f ON f.unit = w.unit AND f.edrpou = w.winner GROUP BY 1),
      {MO}
      SELECT tw.unit, tw.favored, COUNT(*) AS tenders, COUNT(mo.tid) AS audited, COALESCE(SUM(mo.concluded), 0) AS conc,
             COALESCE(SUM(mo.viol), 0) AS viol, COALESCE(SUM(mo.sr), 0) AS sr
      FROM tw LEFT JOIN mo ON mo.tid = tw.tid GROUP BY 1, 2"""), skip=("unit",))


def s4_favored(cur) -> tuple[dict, dict]:
    out, flags_by_year = {}, {}
    for unit in ("buyer", "officer"):
        res = []
        for T in ("2021-01-01", "2022-01-01", "2023-01-01", "2024-01-01"):
            f = favored_flags(cur, unit, T)
            if unit == "buyer":
                flags_by_year[int(T[:4])] = f[f.favored][["unit", "edrpou"]]
            e = favored_eval(cur, unit, T, f)
            row = {"origin": T, "relationships": int(len(f)), "favored": int(f.favored.sum())}
            if not e.empty:
                g = e.assign(k1=np.where(e.favored == 1, e.sr, 0), n1=np.where(e.favored == 1, e.conc, 0),
                             k0=np.where(e.favored == 0, e.sr, 0), n0=np.where(e.favored == 0, e.conc, 0),
                             a1=np.where(e.favored == 1, e.audited, 0), t1=np.where(e.favored == 1, e.tenders, 0),
                             a0=np.where(e.favored == 0, e.audited, 0), t0=np.where(e.favored == 0, e.tenders, 0)
                             ).groupby("unit")[["k1", "n1", "k0", "n0", "a1", "t1", "a0", "t0"]].sum()
                row["should_have_rejected_of_concluded"] = summarize(g.k1.sum(), max(g.n1.sum(), 1), g.k0.sum(), max(g.n0.sum(), 1))
                v1 = np.where(e.favored == 1, e.viol, 0).sum()
                v0 = np.where(e.favored == 0, e.viol, 0).sum()
                row["violation_of_concluded"] = summarize(v1, max(g.n1.sum(), 1), v0, max(g.n0.sum(), 1))
                row["audit_rate"] = {"favored": g.a1.sum() / max(g.t1.sum(), 1), "other": g.a0.sum() / max(g.t0.sum(), 1),
                                     "favored_tenders": int(g.t1.sum()), "other_tenders": int(g.t0.sum())}
                if g.n1.sum() > 0 and g.k1.sum() > 0:
                    row["clustered"] = cluster_boot(g, "unit", "k1", "n1", "k0", "n0")
                row["_g"] = g
            res.append(row)
        pooled = pd.concat([r.pop("_g") for r in res if "_g" in r])
        pg = pooled.groupby(level=0).sum()
        out[unit] = {"origins": res, "pooled": summarize(pg.k1.sum(), pg.n1.sum(), pg.k0.sum(), pg.n0.sum()),
                     "pooled_clustered": cluster_boot(pg, "unit", "k1", "n1", "k0", "n0")}
    return out, flags_by_year


# ----------------------------------------------------------------------------------------- S5
def s5_incremental(cur, flags_by_year: dict) -> dict:
    fav_values = values_cte([(int(y), u, e) for y, f in flags_by_year.items() for u, e in zip(f.unit, f.edrpou)])
    rej = ", ".join(f"'{x}'" for x in REJ)
    df = q(cur, "S5 audited tenders with features", f"""WITH
      mon AS (SELECT RAW_DATA:tender_id::STRING AS tid, RAW_DATA:dateCreated::TIMESTAMP_TZ::DATE AS md, RAW_DATA AS r
              FROM {MON} WHERE YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) BETWEEN 2020 AND 2024),
      mt AS (SELECT tid, MIN(YEAR(md)) AS my,
                    MAX(IFF(r:conclusion IS NOT NULL, 1, 0)) AS concluded,
                    MAX(IFF(r:conclusion:violationOccurred::BOOLEAN, 1, 0)) AS viol,
                    MAX(IFF(ARRAY_CONTAINS('rejectionOfBidsNotByLaw'::VARIANT, COALESCE(r:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS ur,
                    MAX(IFF(ARRAY_CONTAINS('corruptionAwarded'::VARIANT, COALESCE(r:conclusion:violationType, ARRAY_CONSTRUCT())), 1, 0)) AS sr,
                    MAX(IFF(ARRAY_SIZE(COALESCE(r:riskIndicators, ARRAY_CONSTRUCT())) > 0, 1, 0)) AS any_ind,
                    MAX(IFF(ARRAYS_OVERLAP(COALESCE(r:riskIndicators, ARRAY_CONSTRUCT()), ARRAY_CONSTRUCT({rej})), 1, 0)) AS rej_ind,
                    MAX(IFF(ARRAY_CONTAINS('indicator'::VARIANT, r:reasons), 1, 0)) AS why_indicator,
                    MAX(IFF(ARRAY_CONTAINS('public'::VARIANT, r:reasons), 1, 0)) AS why_public,
                    MAX(IFF(ARRAY_CONTAINS('authorities'::VARIANT, r:reasons), 1, 0)) AS why_authorities,
                    MAX(IFF(ARRAY_CONTAINS('media'::VARIANT, r:reasons), 1, 0)) AS why_media,
                    MAX(IFF(ARRAY_CONTAINS('fiscal'::VARIANT, r:reasons), 1, 0)) AS why_fiscal
             FROM mon GROUP BY 1 HAVING concluded = 1),
      lots AS (SELECT tid, lot_id, ANY_VALUE(buyer_id) AS buyer_id, COALESCE(ANY_VALUE(buyer_kind), '(none)') AS kind,
                      ANY_VALUE(event_date)::DATE AS d, ANY_VALUE(method) AS method, ANY_VALUE(n_bidders) AS nb,
                      MAX(award_amount) AS aw, MAX(IFF(edrpou = winner, amount, NULL)) AS w, MIN(amount) AS mn, COUNT(amount) AS na,
                      ANY_VALUE(winner) AS winner
               FROM {LB} WHERE tid IN (SELECT tid FROM mt) GROUP BY 1, 2),
      tl AS (SELECT tid, ANY_VALUE(buyer_id) AS buyer_id, ANY_VALUE(kind) AS kind, MIN(d) AS d, ANY_VALUE(method) AS method,
                    MAX(nb) AS nb, COUNT(*) AS lots, COALESCE(SUM(aw), 0) AS value,
                    MAX(IFF(nb >= 2 AND na = nb AND w > mn, 1, 0)) AS cheapest_lost,
                    MAX(IFF(nb = 1, 1, 0)) AS single_bid_lot,
                    MAX(IFF(nb >= 2 AND na = nb AND w > mn AND mn > 0, LEAST((w - mn) / mn, 1), 0)) AS max_prem
             FROM lots GROUP BY 1),
      bidders AS (SELECT DISTINCT tid, lot_id, edrpou FROM {LB} WHERE tid IN (SELECT tid FROM mt)),
      svc_p AS (SELECT phone9 FROM {CON} WHERE phone9 IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > 5),
      svc_e AS (SELECT email FROM {CON} WHERE email IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > 5),
      c AS (SELECT c.tid, c.edrpou, IFF(p.phone9 IS NULL, c.phone9, NULL) AS phone9, IFF(e.email IS NULL, c.email, NULL) AS email
            FROM {CON} c LEFT JOIN svc_p p ON p.phone9 = c.phone9 LEFT JOIN svc_e e ON e.email = c.email
            WHERE c.tid IN (SELECT tid FROM mt)),
      linked AS (SELECT DISTINCT x.tid FROM bidders x JOIN bidders y ON y.tid = x.tid AND y.lot_id = x.lot_id AND x.edrpou < y.edrpou
                 JOIN c cx ON cx.tid = x.tid AND cx.edrpou = x.edrpou JOIN c cy ON cy.tid = y.tid AND cy.edrpou = y.edrpou
                 WHERE cx.phone9 = cy.phone9 OR cx.email = cy.email),
      owned AS (SELECT DISTINCT x.tid FROM bidders x JOIN bidders y ON y.tid = x.tid AND y.lot_id = x.lot_id
                JOIN {PAIRS} p ON p.firm_a = x.edrpou AND p.firm_b = y.edrpou),
      amcu AS (SELECT DISTINCT b.tid FROM bidders b JOIN tl ON tl.tid = b.tid
               JOIN {DEC} a ON TRIM(a.code) = b.edrpou AND TRY_TO_DATE(a.decision_date) < tl.d),
      fav (y, unit, edrpou) AS ({fav_values}),
      favw AS (SELECT DISTINCT l.tid FROM lots l JOIN fav f ON f.y = YEAR(l.d) AND f.unit = l.buyer_id AND f.edrpou = l.winner)
      SELECT tl.*, mt.my, mt.viol, mt.ur, mt.sr, mt.any_ind, mt.rej_ind, mt.why_indicator, mt.why_public, mt.why_authorities,
             mt.why_media, mt.why_fiscal,
             IFF(linked.tid IS NOT NULL, 1, 0) AS shared_contact, IFF(owned.tid IS NOT NULL, 1, 0) AS owner_pair,
             IFF(amcu.tid IS NOT NULL, 1, 0) AS amcu_prior, IFF(favw.tid IS NOT NULL, 1, 0) AS favored_asof
      FROM tl JOIN mt ON mt.tid = tl.tid
      LEFT JOIN linked ON linked.tid = tl.tid LEFT JOIN owned ON owned.tid = tl.tid
      LEFT JOIN amcu ON amcu.tid = tl.tid LEFT JOIN favw ON favw.tid = tl.tid""")
    df = num(df, skip=("tid", "buyer_id", "kind", "d", "method"))
    df["log_value"] = np.log1p(df.value.clip(lower=0))
    train, test = df[df.my <= 2022], df[df.my >= 2023]
    basic_num = ["log_value", "nb", "lots", "single_bid_lot"]
    cats = ["kind", "method"]
    sets = {
        "F0 basic": basic_num,
        "F1 + official indicators and audit reasons": basic_num + ["any_ind", "rej_ind", "why_indicator", "why_public",
                                                                   "why_authorities", "why_media", "why_fiscal"],
    }
    sets["F2 + cheapest bid lost"] = sets["F1 + official indicators and audit reasons"] + ["cheapest_lost", "max_prem"]
    sets["F3 + linked, AMCU history, favored"] = sets["F2 + cheapest bid lost"] + ["shared_contact", "owner_pair",
                                                                                   "amcu_prior", "favored_asof"]

    def design(frame, cols):
        X = frame[cols].astype(float).copy()
        for c in cats:
            for v in sorted(train[c].dropna().unique()):
                X[f"{c}={v}"] = (frame[c] == v).astype(float)
        return X

    out = {"rows": int(len(df)), "train": int(len(train)), "test": int(len(test)),
           "flag_prevalence_test": {c: float(test[c].mean()) for c in ["cheapest_lost", "shared_contact", "owner_pair",
                                                                       "amcu_prior", "favored_asof", "any_ind", "rej_ind"]}}
    for y in ("viol", "ur", "sr"):
        res, preds = {"base_rate_test": float(test[y].mean()), "positives_test": int(test[y].sum())}, {}
        for name, cols in sets.items():
            Xtr, Xte = design(train, cols), design(test, cols)
            mu, sd = Xtr.mean(), Xtr.std().replace(0, 1)
            m = LogisticRegression(max_iter=2000, C=1.0).fit((Xtr - mu) / sd, train[y])
            p = m.predict_proba((Xte - mu) / sd)[:, 1]
            preds[name] = p
            k10, k20 = int(round(.1 * len(test))), int(round(.2 * len(test)))
            order = np.argsort(-p)
            res[name] = {"pr_auc": float(average_precision_score(test[y], p)), "roc_auc": float(roc_auc_score(test[y], p)),
                         "precision_top10": float(test[y].to_numpy()[order[:k10]].mean()),
                         "recall_top10": float(test[y].to_numpy()[order[:k10]].sum() / max(test[y].sum(), 1)),
                         "precision_top20": float(test[y].to_numpy()[order[:k20]].mean()),
                         "recall_top20": float(test[y].to_numpy()[order[:k20]].sum() / max(test[y].sum(), 1))}
        # buyer-clustered bootstrap of PR-AUC differences between nested feature sets
        names = list(sets)
        buyers = test.buyer_id.to_numpy()
        ub, inv = np.unique(buyers, return_inverse=True)
        yv = test[y].to_numpy()
        diffs = {f"{names[i + 1]} vs {names[i]}": [] for i in range(len(names) - 1)}
        for _ in range(500):
            pick = RNG.integers(0, len(ub), len(ub))
            w = np.bincount(pick, minlength=len(ub))[inv]
            if yv[w > 0].sum() == 0:
                continue
            ap = {n: average_precision_score(yv, preds[n], sample_weight=w) for n in names}
            for i in range(len(names) - 1):
                diffs[f"{names[i + 1]} vs {names[i]}"].append(ap[names[i + 1]] - ap[names[i]])
        res["pr_auc_difference_ci"] = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in diffs.items() if v}
        # single rules on the test set
        res["single_rules"] = {c: {"flagged": int(test[c].sum()), "precision": float(test.loc[test[c] == 1, y].mean()) if test[c].sum() else None,
                                   "recall": float(test.loc[test[c] == 1, y].sum() / max(test[y].sum(), 1))}
                               for c in ["cheapest_lost", "rej_ind", "any_ind", "shared_contact", "owner_pair", "amcu_prior", "favored_asof"]}
        out[y] = res
    return out


# ----------------------------------------------------------------------------------------- S6
def s6_money(cur) -> dict:
    elim = q(cur, "S6 elimination outcomes", f"""SELECT IFF({UR}, 'unlawful rejection', 'other violation') AS kind,
        COALESCE(RAW_DATA:eliminationResolution:result::STRING, '(no resolution recorded)') AS result,
        IFF(RAW_DATA:eliminationReport IS NOT NULL, 1, 0) AS buyer_reported, COUNT(*) AS n
        FROM {MON} WHERE RAW_DATA:conclusion:violationOccurred::BOOLEAN
          AND YEAR(RAW_DATA:dateCreated::TIMESTAMP_TZ) BETWEEN 2020 AND 2024 GROUP BY 1, 2, 3 ORDER BY 1, 4 DESC""")
    keys = q(cur, "S6 elimination resolution fields", f"""SELECT f.key, COUNT(*) AS n FROM {MON},
        LATERAL FLATTEN(input => RAW_DATA:eliminationResolution) f GROUP BY 1 ORDER BY 2 DESC""")
    strata = """CASE WHEN value < 2e5 THEN 'a<200k' WHEN value < 1e6 THEN 'b200k-1M' WHEN value < 1e7 THEN 'c1-10M' ELSE 'd10M+' END AS vb,
                 CASE WHEN nb = 2 THEN '2' WHEN nb = 3 THEN '3' WHEN nb <= 5 THEN '4-5' ELSE '6+' END AS bb"""
    aud = num(q(cur, "S6 audited flagged strata (2020-24 audits)", f"""WITH {LOTS}, {MO}
        SELECT kind, {strata}, COUNT(*) AS n, SUM(gap) AS gap, SUM(IFF(mo.ur = 1, gap, 0)) AS gap_ur
        FROM t JOIN mo ON mo.tid = t.tid WHERE t.flag = 1 AND mo.concluded = 1 GROUP BY 1, 2, 3"""), skip=("kind", "vb", "bb"))
    una = num(q(cur, "S6 never-audited flagged strata (tenders 2023-25)", f"""WITH {LOTS},
        ever AS (SELECT DISTINCT RAW_DATA:tender_id::STRING AS tid FROM {MON})
        SELECT kind, {strata}, COUNT(*) AS n, SUM(gap) AS gap FROM t LEFT JOIN ever ON ever.tid = t.tid
        WHERE t.flag = 1 AND ever.tid IS NULL AND YEAR(t.d) BETWEEN 2023 AND 2025 GROUP BY 1, 2, 3"""), skip=("kind", "vb", "bb"))
    pooled = aud.gap_ur.sum() / aud.gap.sum()
    m = una.merge(aud, on=["kind", "vb", "bb"], how="left", suffixes=("", "_aud"))
    m["share"] = np.where(m.n_aud.fillna(0) >= 30, m.gap_ur / m.gap_aud, pooled)
    years = 3.0
    naive = float(una.gap.sum() * pooled / years)
    post = float((m.gap * m.share).sum() / years)
    return {
        "elimination": elim.to_dict("records"), "resolution_fields": keys.to_dict("records"),
        "audited_gap_share_pooled": float(pooled), "unaudited_gap_per_year": float(una.gap.sum() / years),
        "strata_audited": int(len(aud)), "strata_with_30plus_audits": int((aud.n >= 30).sum()),
        "scenarios_per_year": {
            "naive pooled share, no discount": naive, "post-stratified, no discount": post,
            "naive x 1/2": naive / 2, "post-stratified x 1/2": post / 2,
            "naive x 1/4": naive / 4, "post-stratified x 1/4": post / 4},
    }


def main() -> None:
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_validation_audit",
                                       session_parameters={"QUERY_TAG": "validation audit (read-only)",
                                                           "STATEMENT_TIMEOUT_IN_SECONDS": 3600})
    cur = conn.cursor()
    res = {"tables": {"bids": LB, "monitorings": MON, "officers": OFF, "contacts": CON, "pairs": PAIRS, "amcu": DEC}}

    def save():
        res["log"] = LOG
        OUT.write_text(json.dumps(res, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print("saved", OUT, list(res), flush=True)

    for key, fn in (("S1", s1_cheapest), ("S2", s2_status), ("S3", s3_forward)):
        res[key] = fn(cur)
        save()
    res["S4"], flags = s4_favored(cur)
    save()
    res["S5"] = s5_incremental(cur, flags)
    save()
    res["S6"] = s6_money(cur)
    save()
    conn.close()


if __name__ == "__main__":
    main()
