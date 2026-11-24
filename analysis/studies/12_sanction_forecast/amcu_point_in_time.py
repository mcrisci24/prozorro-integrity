# © 2026 Mark Crisci. All rights reserved. Proprietary and confidential; see LICENSE.
"""Point-in-time AMCU register, rebuilt from the 265 weekly snapshots ("Зведені відомості ... станом на DD.MM.YYYY").

The published register is a ROLLING list of companies held liable for anticompetitive concerted actions in
tenders (the Article 17 exclusion list). Each weekly file shows what was public that week. The warehouse table
MC_AMCU_DECISIONS_V20261029 is the de-duplicated union: it keeps decision dates but not when each row first
became public, nor how its court status changed. This rebuilds both.

Per register row (company code, decision date, decision number):
  first_seen / last_seen   first and last snapshot listing it (publication proxy; left-censored before the
                           first snapshot)
  n_seen, n_possible       snapshots listing it, and snapshots between first and last (missing = gaps)
  court_first_seen         first snapshot with any court text; court status at first and last sighting
  status_changes           distinct court statuses seen over time
  dropped_early            disappeared before the three-year window would have aged it out
  retrospective            first listed more than a year after the decision date
Outputs:
  data/silver/amcu_snapshot_rows.parquet     every (snapshot, row) parsed (cache)
  data/silver/amcu_point_in_time.parquet     one row per register entry with the fields above
  data/gold/forecast/amcu_point_in_time.json  cadence, lags by year / type / appeal, maturation, comparisons

    py -3.12 analysis/studies/12_sanction_forecast/amcu_point_in_time.py [--reparse]
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "1_paper_audit"))
from lib.paths import AMCU, GOLD  # noqa: E402

import argparse  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import unicodedata  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from classify_court import classify  # noqa: E402  (the project's court-outcome rules, unchanged)

SILVER = GOLD.parent / "silver"
ROWS = SILVER / "amcu_snapshot_rows.parquet"
PIT = SILVER / "amcu_point_in_time.parquet"
OUT = GOLD / "forecast" / "amcu_point_in_time.json"
CANON = {  # as pipeline/silver/parse_amcu.py
    "decisionnumber": "decision_number", "dateofdecision": "decision_date", "structuralunit": "amcu_body",
    "theentitythatcommittedtheviolation": "firm_name", "identifier": "code", "courtcasenumber": "court_case",
    "thenameofthecourt": "court_name", "dateofcourtdecision": "court_date", "thecontentofthecourtdecision": "court_outcome",
    "notes": "notes", "номеррішення": "decision_number", "датарішення": "decision_date",
    "субєктгосподарювання": "firm_name", "ідентифікатор": "code", "кодєдрпоу": "code"}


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
        m = re.search(r"(\d{2})[._-](\d{2})[._-](\d{4})", txt)
        m2 = re.search(r"(\d{4})-(\d{2})-(\d{2})", txt)
        if v.get("file") and (m or m2):
            out[v["file"]] = pd.Timestamp(f"{m[3]}-{m[2]}-{m[1]}") if m else pd.Timestamp(f"{m2[1]}-{m2[2]}-{m2[3]}")
    return out


PREFIX = [  # normalized-header prefixes for the layouts CANON misses (Form 2, 2021-06; English without codes, 2022-23)
    ("noрішенняусправі", "decision_number"), ("датарішенняусправі", "decision_date"),
    ("органамкущоприйняврішення", "amcu_body"), ("субєктгосподарюванняякийвчинив", "firm_name"),
    ("ідентифікаційнийномер", "code"), ("noсудовоїсправи", "court_case"), ("courcasenumber", "court_case"),
    ("змістрішеннясуду", "court_outcome"), ("оскарженнярішенняорганукомітету", "court_outcome"),
    ("thenumberofthedecisionbythecom", "review_number"), ("dateofthedecisionbythecommitte", "review_date"),
    ("contentsofthedecisionbythecomm", "review_content"), ("переглядтаперевіркаорганомкоміт", "review_content"),
    ("theentitythatcommittedtheviola", "firm_name")]


def map_header(h) -> str | None:
    n = norm_header(h)
    if n in CANON:
        return CANON[n]
    return next((v for k, v in PREFIX if n.startswith(k)), None)


def norm_name(v) -> str:
    s = unicodedata.normalize("NFKC", str(v) if pd.notna(v) else "").lower().replace("ʼ", "'").replace("’", "'")
    return re.sub(r"[^a-zа-яіїєґ0-9]", "", s)


def read_snapshot(p) -> pd.DataFrame | None:
    """Any of the three layouts: header on the first row (most files), header further down (Form 2), or no
    company-code column (Sep 2022 - May 2023). Returns canonical columns or None."""
    raw = pd.read_excel(p, dtype=str, header=None)
    hr = next((i for i in range(min(15, len(raw))) if sum(map_header(x) in ("decision_number", "decision_date")
                                                           for x in raw.iloc[i].tolist()) >= 2), None)
    if hr is None:
        return None
    cols, seen = [], set()
    for x in raw.iloc[hr].tolist():
        m = map_header(x)
        cols.append(m if m and m not in seen else None)
        seen.add(m)
    df = raw.iloc[hr + 1:].copy()
    df.columns = [c if c else f"_x{i}" for i, c in enumerate(cols)]
    df = df[[c for c in df.columns if not c.startswith("_x")]]
    if "code" not in df.columns:
        df["code"] = None
    return df


def parse_all() -> tuple[pd.DataFrame, dict]:
    dates = snapshot_dates()
    frames, bad, uncoded = [], [], []
    for f, d in sorted(dates.items(), key=lambda kv: kv[1]):
        p = AMCU / "snapshots" / f
        if not p.exists():
            bad.append((f, "missing file"))
            continue
        try:
            df = read_snapshot(p)
        except Exception as e:  # noqa: BLE001 - malformed files are counted
            bad.append((f, type(e).__name__))
            continue
        if df is None:
            bad.append((f, "no header row found"))
            continue
        if df.code.isna().all():
            uncoded.append(f)
        keep = [c for c in ("decision_number", "decision_date", "amcu_body", "firm_name", "code", "court_case",
                            "court_date", "court_outcome", "review_number", "review_date", "review_content") if c in df.columns]
        x = df[keep].copy()
        x["snap"], x["src"] = d, f
        frames.append(x)
    rows = pd.concat(frames, ignore_index=True)
    rows["dd"] = pd.to_datetime(rows.decision_date, errors="coerce", dayfirst=True, format="mixed")
    rows = rows[rows.dd.notna()].copy()
    rows["num"] = rows.decision_number.astype(str).str.replace(r"[^0-9/]", "", regex=True).str.strip("/")
    rows["name_key"] = rows.firm_name.map(norm_name)
    rows["code"] = rows.code.map(clean_code)
    # files without codes: take the code from coded snapshots with the same decision number, date and company name
    known = rows[rows.code != ""].drop_duplicates(["num", "dd", "name_key"])[["num", "dd", "name_key", "code"]]
    amb = known.duplicated(["num", "dd", "name_key"], keep=False)
    known = known[~amb]
    miss = rows.code == ""
    filled = rows[miss].drop(columns="code").merge(known, on=["num", "dd", "name_key"], how="left")
    rows.loc[miss, "code"] = filled.code.fillna("").values
    unmatched = int((rows.code == "").sum())
    rows = rows[rows.code != ""]
    rows["kind"] = np.where(rows.decision_number.astype(str).str.contains("р/к", regex=False), "р/к (administrative board)", "other")
    rows["court_text"] = rows.get("court_outcome", pd.Series(index=rows.index, dtype=str)).fillna("").str.strip()
    rows["review_text"] = rows.get("review_content", pd.Series(index=rows.index, dtype=str)).fillna("").str.strip()
    meta = {"files_dated": len(dates), "unreadable": bad, "uncoded_files": len(uncoded),
            "uncoded_rows_matched": int(miss.sum() - unmatched), "uncoded_rows_unmatched": unmatched}
    return rows, meta


def build(rows: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    snaps = np.sort(rows.snap.unique())
    first_snap, last_snap = pd.Timestamp(snaps[0]), pd.Timestamp(snaps[-1])
    r = rows[rows.dd.notna()].copy()
    r["status"] = r.court_text.map(lambda s: classify(s) if s else "none")
    key = ["code", "dd", "num"]
    g = r.groupby(key)
    pit = g.agg(first_seen=("snap", "min"), last_seen=("snap", "max"), n_seen=("snap", "nunique"),
                kind=("kind", "first"), body=("amcu_body", "first")).reset_index()
    has_court = r[r.court_text != ""]
    cf = has_court.groupby(key).agg(court_first_seen=("snap", "min"), n_statuses=("status", "nunique")).reset_index()
    rv = r[r.review_text != ""].groupby(key).agg(review_first_seen=("snap", "min")).reset_index()
    last_status = r.sort_values("snap").groupby(key).status.last().rename("status_last").reset_index()
    pit = pit.merge(cf, on=key, how="left").merge(last_status, on=key, how="left").merge(rv, on=key, how="left")
    idx = {pd.Timestamp(s): i for i, s in enumerate(snaps)}
    pit["n_possible"] = pit.last_seen.map(idx) - pit.first_seen.map(idx) + 1
    pit["missing_within"] = pit.n_possible - pit.n_seen
    pit["lag_days"] = (pit.first_seen - pit.dd).dt.days
    pit["left_censored"] = pit.first_seen <= first_snap + pd.Timedelta(days=3)
    pit["retrospective"] = (~pit.left_censored) & (pit.lag_days > 365)
    pit["aged_out_expected"] = pit.dd + pd.DateOffset(years=3)
    pit["dropped_early"] = (pit.last_seen < last_snap - pd.Timedelta(days=14)) & (pit.last_seen < pit.aged_out_expected - pd.Timedelta(days=30))
    pit["appealed"] = pit.court_first_seen.notna()
    return pit, {"first_snapshot": str(first_snap.date()), "last_snapshot": str(last_snap.date()), "snapshots": len(snaps),
                 "gaps_over_10_days": [[str(pd.Timestamp(a).date()), str(pd.Timestamp(b).date())] for a, b in zip(snaps[:-1], snaps[1:])
                                       if (pd.Timestamp(b) - pd.Timestamp(a)).days > 10]}


def summarize(pit: pd.DataFrame, cad: dict) -> dict:
    obs = pit[~pit.left_censored]
    q = lambda s: {"n": int(s.size), "median": float(s.median()) if s.size else None, "p75": float(s.quantile(.75)) if s.size else None,
                   "p90": float(s.quantile(.9)) if s.size else None, "p95": float(s.quantile(.95)) if s.size else None}
    out = {"cadence": cad, "rows": int(len(pit)), "companies": int(pit.code.nunique()),
           "decisions": int(pit.groupby(["dd", "num"]).ngroups),
           "left_censored": int(pit.left_censored.sum()), "lag_observable": int(len(obs)),
           "lag_all": q(obs.lag_days), "negative_lag": int((obs.lag_days < 0).sum()),
           "lag_by_year": {int(y): q(s) for y, s in obs.groupby(obs.dd.dt.year).lag_days},
           "lag_by_kind": {k: q(s) for k, s in obs.groupby("kind").lag_days},
           "lag_by_appeal": {("appealed" if k else "not appealed"): q(s) for k, s in obs.groupby("appealed").lag_days},
           "retrospective_additions": int(obs.retrospective.sum()),
           "missing_within_rows": int((pit.missing_within > 0).sum()),
           "dropped_early": int(pit.dropped_early.sum()),
           "court": {"appealed_rows": int(pit.appealed.sum()), "status_last": pit.status_last.value_counts().to_dict(),
                     "status_changed": int((pit.n_statuses.fillna(0) > 1).sum()),
                     "court_lag_days": q((pit.court_first_seen - pit.dd).dt.days.dropna())},
           "reviewed_by_amcu_rows": int(pit.review_first_seen.notna().sum()),
           "jan_feb_2026_rows": int(((pit.dd >= "2026-01-01") & (pit.dd < "2026-03-01")).sum()),
           "monthly_rows_2025_2026": {str(k)[:7]: int(v) for k, v in pit[pit.dd >= "2025-06-01"].groupby(pit.dd.dt.to_period("M")).size().items()}}
    # maturation: share of eventual rows (decided in a month) already listed d days after the month ends
    mat = {}
    for d in (0, 30, 60, 90, 120, 180, 270, 365):
        m_end = obs.dd.dt.to_period("M").dt.end_time
        mat[d] = float((obs.first_seen <= m_end + pd.Timedelta(days=d)).mean())
    out["share_listed_within_d_days_of_month_end"] = mat
    return out


def compare_with_table(pit: pd.DataFrame) -> dict:
    import snowflake.connector
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "amcu point-in-time comparison (read-only)"})
    cur = conn.cursor()
    cur.execute("SELECT TRIM(code), TRY_TO_DATE(decision_date) FROM PROZORRO.DEV.MC_AMCU_DECISIONS_V20261029 WHERE TRY_TO_DATE(decision_date) IS NOT NULL")
    qid = cur.sfqid
    tab = pd.DataFrame(cur.fetchall(), columns=["code", "dd"])
    conn.close()
    tab["dd"] = pd.to_datetime(tab.dd)
    a = set(zip(tab.code, tab.dd))
    b = set(zip(pit.code, pit.dd))
    return {"qid": qid, "table_rows": int(len(tab)), "table_keys": len(a), "pit_keys": len(b), "in_both": len(a & b),
            "table_only": len(a - b), "pit_only": len(b - a)}


TABLE = "MC_AMCU_PIT_V20261124"


def load_to_warehouse(pit: pd.DataFrame) -> dict:
    """One new, versioned DEV table for the panel SQL. Never replaces: refuses if it already holds rows."""
    import snowflake.connector
    from snowflake.connector.pandas_tools import write_pandas
    conn = snowflake.connector.connect(connection_name="prozorro", application="mark_sanction_forecast",
                                       session_parameters={"QUERY_TAG": "amcu point-in-time load (dev table)"})
    cur = conn.cursor()
    cur.execute(f"""CREATE TABLE IF NOT EXISTS PROZORRO.DEV.{TABLE} (CODE STRING, DD DATE, NUM STRING, FIRST_SEEN DATE,
        LAST_SEEN DATE, LEFT_CENSORED BOOLEAN, N_SEEN INTEGER, STATUS_LAST STRING, COURT_FIRST_SEEN DATE)""")
    cur.execute(f"SELECT COUNT(*) FROM PROZORRO.DEV.{TABLE}")
    if cur.fetchone()[0]:
        conn.close()
        return {"table": TABLE, "status": "exists with rows; not reloaded"}
    up = pd.DataFrame({"CODE": pit.code, "DD": pit.dd.dt.date, "NUM": pit.num, "FIRST_SEEN": pit.first_seen.dt.date,
                       "LAST_SEEN": pit.last_seen.dt.date, "LEFT_CENSORED": pit.left_censored.astype(bool),
                       "N_SEEN": pit.n_seen.astype(int), "STATUS_LAST": pit.status_last.fillna("none"),
                       "COURT_FIRST_SEEN": pit.court_first_seen.dt.date})
    ok, chunks, n, _ = write_pandas(conn, up, TABLE, database="PROZORRO", schema="DEV")
    qid = cur.sfqid
    conn.close()
    return {"table": TABLE, "loaded": bool(ok), "rows": int(n), "qid": qid}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reparse", action="store_true")
    ap.add_argument("--load", action="store_true", help=f"write PROZORRO.DEV.{TABLE} (new versioned table)")
    a = ap.parse_args()
    SILVER.mkdir(parents=True, exist_ok=True)
    if ROWS.exists() and not a.reparse:
        rows, meta = pd.read_parquet(ROWS), json.loads((ROWS.with_suffix(".json")).read_text(encoding="utf-8"))
    else:
        rows, meta = parse_all()
        rows.astype({c: str for c in rows.columns if rows[c].dtype == object}).to_parquet(ROWS, index=False)
        ROWS.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    pit, cad = build(rows)
    pit.to_parquet(PIT, index=False)
    res = {"parse": meta, **summarize(pit, cad), "vs_warehouse_table": compare_with_table(pit)}
    if a.load:
        res["load"] = load_to_warehouse(pit)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("saved", PIT, OUT)


if __name__ == "__main__":
    main()
