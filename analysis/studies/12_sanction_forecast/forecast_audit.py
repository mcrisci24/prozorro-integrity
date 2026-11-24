# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Phase II audit of the sanction forecast: target, publication lag, populations, overlap, intensity, drift.

  T  what one AMCU row is; court status; decisions and companies per month; the Jan-Feb 2026 gap
  P  publication lag: first weekly register snapshot ("Зведені відомості ... станом на DD.MM.YYYY") that lists
     a decision, minus its decision date (snapshots from June 2021; earlier decisions are left-censored)
  N  development vs production populations (why 27,974 vs 41,721), feature drift, out-of-range companies
  O  overlap of the fresh cohort with earlier evaluation cohorts: companies, decisions, calendar follow-up
  L  label availability and follow-up completeness per cohort and horizon
  I  enforcement intensity: companies named per 1,000 eligible companies per quarter

Reads the local register snapshots (data/bronze/amcu/snapshots), the cached panel and score files, and runs
three small aggregate queries. Output: data/gold/forecast/audit.json.

    py -3.12 analysis/studies/12_sanction_forecast/forecast_audit.py
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from lib.paths import AMCU, GOLD  # noqa: E402

import json  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
import unicodedata  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import fit_models as F  # noqa: E402
import panel as P  # noqa: E402
import survival as S  # noqa: E402

OUT = GOLD / "forecast" / "audit.json"
LOG: list[dict] = []
# header map as in pipeline/silver/parse_amcu.py (copied, not imported: that module runs on import)
CANON = {"decisionnumber": "decision_number", "dateofdecision": "decision_date", "structuralunit": "amcu_body",
         "theentitythatcommittedtheviolation": "firm_name", "identifier": "code", "номеррішення": "decision_number",
         "датарішення": "decision_date", "ідентифікатор": "code", "кодєдрпоу": "code",
         "subєktgospodaryuvannya": "firm_name", "thecontentofthecourtdecision": "court_outcome"}


def norm_header(h) -> str:
    return re.sub(r"[^a-zа-яіїєґ0-9]", "", unicodedata.normalize("NFKC", str(h)).lower())


def clean_code(v) -> str:
    if pd.isna(v):
        return ""
    s = str(v).strip()
    s = s[:-2] if re.fullmatch(r"\d+\.0", s) else s
    s = re.sub(r"\D", "", s)
    return ("0" + s) if len(s) == 7 else s


def snapshot_dates() -> dict:
    man = json.loads((AMCU / "manifest.json").read_text(encoding="utf-8"))
    out = {}
    for url, v in man.items():
        txt = (v.get("name") or "") + " " + url.rsplit("/", 1)[-1]
        m = re.search(r"(\d{2})[._](\d{2})[._](\d{4})", txt) or re.search(r"(\d{4})-(\d{2})-(\d{2})", txt)
        if m and v.get("file"):
            g = m.groups()
            out[v["file"]] = pd.Timestamp(f"{g[2]}-{g[1]}-{g[0]}") if len(g[0]) == 2 else pd.Timestamp(f"{g[0]}-{g[1]}-{g[2]}")
    return out


def publication_lag() -> dict:
    dates = snapshot_dates()
    rows = []
    for f, d in dates.items():
        p = AMCU / "snapshots" / f
        if not p.exists():
            continue
        try:
            df = pd.read_excel(p, dtype=str)
        except Exception:  # noqa: BLE001 - a few files are malformed (as in parse_amcu)
            continue
        ren = {c: CANON[norm_header(c)] for c in df.columns if norm_header(c) in CANON}
        df = df.rename(columns=ren)
        if not {"code", "decision_number", "decision_date"} <= set(df.columns):
            continue
        rows.append(pd.DataFrame({"code": df.code.map(clean_code), "num": df.decision_number.astype(str).str.strip(),
                                  "dd": pd.to_datetime(df.decision_date, errors="coerce", dayfirst=True, format="mixed"),
                                  "snap": d}))
    a = pd.concat(rows)
    a = a[(a.code != "") & a.dd.notna()]
    g = a.groupby(["num", "dd", "code"]).snap.agg(["min", "max", "count"]).reset_index()
    first_snap = min(dates.values())
    g["lag"] = (g["min"] - g.dd).dt.days
    ok = g[g.dd >= first_snap + pd.Timedelta(days=7)]          # decided after the first snapshot: lag observable
    by_y = ok.groupby(ok.dd.dt.year).lag.describe(percentiles=[.5, .9])[["count", "50%", "90%", "max"]]
    jf = g[(g.dd >= "2026-01-01") & (g.dd < "2026-03-01")]
    return {"snapshots_read": int(a.snap.nunique()), "snapshot_range": [str(min(dates.values()).date()), str(max(dates.values()).date())],
            "rows_with_dates": int(len(g)), "lag_observable": int(len(ok)),
            "lag_days": {"median": float(ok.lag.median()), "p75": float(ok.lag.quantile(.75)), "p90": float(ok.lag.quantile(.9)),
                         "share_within_30": float((ok.lag <= 30).mean()), "share_within_60": float((ok.lag <= 60).mean()),
                         "share_within_90": float((ok.lag <= 90).mean()), "negative": int((ok.lag < 0).sum())},
            "lag_by_year": {int(k): {c: float(v) for c, v in r.items()} for k, r in by_y.iterrows()},
            "jan_feb_2026_rows_in_any_snapshot": int(len(jf)),
            "snapshots_after_mar_2026": int(sum(d >= pd.Timestamp("2026-03-01") for d in dates.values()))}


def q(cur, name, sql):
    t0 = time.time()
    cur.execute(sql)
    r = cur.fetchall()
    LOG.append({"query": name, "qid": cur.sfqid, "sec": round(time.time() - t0, 1)})
    return r


def warehouse() -> dict:
    import snowflake.connector
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "forecast phase II audit (read-only)"})
    cur = conn.cursor()
    out = {}
    out["court_status"] = {s: n for s, n in q(cur, "court status", f"SELECT court_status, COUNT(*) FROM {P.DEC} GROUP BY 1")}
    out["rows_per_decision"] = {int(k): int(n) for k, n in q(cur, "rows per decision", f"""SELECT n, COUNT(*) FROM (
        SELECT COALESCE(body_norm, amcu_body) || '|' || decision_number || '|' || decision_date k, COUNT(*) n FROM {P.DEC} GROUP BY 1)
        GROUP BY 1""")}
    out["monthly_companies_named"] = {str(m)[:7]: int(n) for m, n in q(cur, "monthly", f"""SELECT DATE_TRUNC(month, TRY_TO_DATE(decision_date)) m,
        COUNT(DISTINCT TRIM(code)) FROM {P.DEC} WHERE TRY_TO_DATE(decision_date) >= '2020-01-01' GROUP BY 1 ORDER BY 1""")}
    fr = q(cur, "source freshness", """SELECT 'bids_dated', MAX(event_date)::DATE FROM PROZORRO.DEV.MC_V_LOT_BIDS_UNMASKED
        UNION ALL SELECT 'bids_live', MAX(event_date)::DATE FROM PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED
        UNION ALL SELECT 'contacts_live_tenders', MAX(l.event_date)::DATE FROM PROZORRO.DEV.MC_BID_CONTACTS_LIVE c
                  JOIN PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED l ON l.tid = c.tid
        UNION ALL SELECT 'officers_live_tenders', MAX(l.event_date)::DATE FROM PROZORRO.DEV.MC_TENDER_OFFICERS_LIVE o
                  JOIN PROZORRO.DEV.MC_V_LOT_BIDS_LIVE_UNMASKED l ON l.tid = o.tid
        UNION ALL SELECT 'amcu_decisions', MAX(TRY_TO_DATE(decision_date)) FROM PROZORRO.DEV.MC_V_AMCU_DECISIONS_LATEST
        UNION ALL SELECT 'dasu_conclusions', MAX(RAW_DATA:conclusion:datePublished::TIMESTAMP_TZ)::DATE
                  FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS""")
    out["freshness"] = {k: str(v) for k, v in fr}
    conn.close()
    return out


def populations(df: pd.DataFrame) -> dict:
    sc_status = json.loads((GOLD / "forecast" / "forecast_status.json").read_text(encoding="utf-8"))
    sc = pd.read_parquet(GOLD / "forecast" / sc_status["scores_file"])
    last = df[df.t == df.t.max()]
    X = F.features(df)
    tr = df.t < pd.Timestamp("2025-01-01")
    out = {"panel_rows": int(len(df)), "panel_companies": int(df.edrpou.nunique()), "panel_dates": int(df.t.nunique()),
           "last_date": str(df.t.max().date()), "last_date_sampled_rows": int(len(last)),
           "last_date_weighted": float(last.w.sum()), "score_population": int(len(sc)),
           "explanation": "The panel is a case-cohort sample over 22 dates (all ever-named companies plus a fixed 20% of the "
                          "rest), so 27,974 is the number of distinct sampled companies across dates. The score file is the "
                          "full, unsampled population on one date. Same eligibility rule and SQL (panel_sql(score=True) only "
                          "drops the sampling filter); on the last date the sample's weighted size is close to the score count."}
    # drift: production population against training dates (weighted), top features
    pop = sc.copy()
    cols = ["log_bids_12m", "log_value_won_12m", "log_buyers_12m", "win_rate_12m", "log_cobidders_12m",
            "log_cobidders_sanctioned", "has_contact_link", "age_years", "is_sole_trader", "prior_sanctioned"]
    names = sc_status["feature_names"]
    Xs = pd.DataFrame({n: pop[f"x_{j}"] for j, n in enumerate(names) if n in cols})
    w = df.w[tr].to_numpy(float)
    drift = {}
    for c in cols:
        a = X.loc[tr, c].to_numpy(float)
        b = Xs[c].to_numpy(float)
        ma, mb = np.nanmean(a) if False else np.average(np.nan_to_num(a, nan=np.nanmedian(a)), weights=w), np.nanmean(b)
        sd = np.nanstd(a) or 1.0
        lo, hi = np.nanpercentile(a, 0.5), np.nanpercentile(a, 99.5)
        edges = np.unique(np.nanpercentile(a, np.linspace(0, 100, 11)))
        if len(edges) > 2:
            pa = np.histogram(a[np.isfinite(a)], edges)[0] / np.isfinite(a).sum()
            pb = np.histogram(np.clip(b[np.isfinite(b)], edges[0], edges[-1]), edges)[0] / max(np.isfinite(b).sum(), 1)
            psi = float(np.sum((pb - pa) * np.log((pb + 1e-6) / (pa + 1e-6))))
        else:
            psi = None
        drift[c] = {"train_mean": float(ma), "prod_mean": float(mb), "std_diff": float((mb - ma) / sd), "psi": psi,
                    "prod_missing": float(np.isnan(b).mean()), "train_missing": float(np.isnan(a).mean()),
                    "prod_outside_train_99": float(((b < lo) | (b > hi)).mean())}
    out["drift_vs_training_2021_2024"] = drift
    out["industry_share_top"] = {"train": X.loc[tr, "cpv2"].value_counts(normalize=True).head(5).round(3).to_dict(),
                                 "production": sc.cpv2.value_counts(normalize=True).head(5).round(3).to_dict()}
    return out


def overlap(df: pd.DataFrame) -> dict:
    time_, ev = S.outcome(df.t, df.next_dd, F.ADMIN_END, F.ADMIN_END)
    df = df.assign(time=time_, ev=ev)
    cohorts = {"A": ["2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01"], "B": ["2024-01-01", "2024-04-01", "2024-07-01"],
               "final": ["2025-01-01", "2025-04-01", "2025-07-01"], "fresh": ["2025-10-01", "2026-01-01"]}
    sets, evk = {}, {}
    for k, ds in cohorts.items():
        m = df.t.isin(pd.to_datetime(ds))
        sets[k] = set(df.edrpou[m])
        h = 6 if k == "fresh" else 12
        e = m & (df.ev == 1) & (df.time <= h)
        evk[k] = set(df.next_dk[e].dropna())
    fr = sets["fresh"]
    return {"fresh_companies": len(fr),
            "fresh_companies_also_in": {k: round(len(fr & sets[k]) / len(fr), 3) for k in ("A", "B", "final")},
            "fresh_6m_event_decisions": len(evk["fresh"]),
            "fresh_event_decisions_also_final_12m_events": len(evk["fresh"] & evk["final"]),
            "calendar": {"final_followup": "2025-01-01 to 2026-07-01 (12 months from the last final date)",
                         "fresh_followup": "2025-10-01 to 2026-07-01 (6 months)",
                         "shared_window": "2025-10-01 to 2026-07-01"},
            "conclusion": "The fresh cohort is not independent of the final cohort: mostly the same companies, an "
                          "overlapping calendar window and shared decisions. It is new only in its prediction dates."}


def labels(df: pd.DataFrame) -> dict:
    time_, ev = S.outcome(df.t, df.next_dd, F.ADMIN_END, F.ADMIN_END)
    out = {}
    for t, g in df.assign(time=time_, ev=ev).groupby("t"):
        r = {"rows": int(len(g)), "weighted": float(g.w.sum())}
        for h in S.HORIZONS:
            y, known = S.horizon_label(g.time.to_numpy(), g.ev.to_numpy(), h)
            r[f"h{h}"] = {"known_share": float(known.mean()), "events": int(y.sum())}
        out[str(t.date())] = r
    return out


def intensity(df: pd.DataFrame) -> dict:
    time_, ev = S.outcome(df.t, df.next_dd, F.ADMIN_END, F.ADMIN_END)
    g = df.assign(y=((ev == 1) & (time_ <= 3)).astype(float))
    out = {}
    for t, x in g.groupby("t"):
        if pd.Timestamp(t) + pd.DateOffset(months=3) <= F.ADMIN_END:
            out[str(t.date())] = round(1000 * float(np.average(x.y, weights=x.w)), 3)
    return {"named_within_3_months_per_1000_eligible": out}


def main():
    df = P.tidy(pd.read_parquet(GOLD / "forecast" / f"panel_{P.CONFIG_HASH}.parquet"))
    res = {"P": publication_lag()}
    print("publication lag done", flush=True)
    res["T"] = warehouse()
    res["N"] = populations(df)
    res["O"] = overlap(df)
    res["L"] = labels(df)
    res["I"] = intensity(df)
    res["log"] = LOG
    OUT.write_text(json.dumps(res, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
