"""4 DASU codes: a coding assistant for DASU conclusions (console tab 4).

The model is the console's, unchanged: TF-IDF (1-2 grams, min_df 3, 50k features, sublinear tf)
and one L2 logistic regression per code (liblinear, balanced), codes with 20+ training cases.
It is trained once and stored in var/models (keyed by the training file's size and mtime),
instead of being retrained in every process as the console does."""
from __future__ import annotations

from app.core.jsonx import BadInput

import io
import logging
import re
import threading
import time
import uuid

import joblib
import numpy as np
import pandas as pd

from app.config import settings
from app.core.cache import cache, key_of
from app.data import gold

logger = logging.getLogger("dasu")
_lock = threading.Lock()
_model = None
SAMPLE = ("Замовник не відхилив тендерну пропозицію учасника, яка не відповідала вимогам тендерної документації "
          "щодо досвіду виконання аналогічного договору, та визначив його переможцем.")


def _sig(name: str) -> str:
    p = settings().silver / name
    st = p.stat()
    return f"{st.st_size}-{int(st.st_mtime)}"


def coding_series() -> list[dict]:
    """Share of DASU conclusions carrying a violation code, by quarter."""
    def build():
        a_ = gold.read("train_redacted.csv", "silver", usecols=["conclusion_date"]).assign(coded=1)
        b_ = gold.read("target_redacted.csv", "silver", usecols=["conclusion_date"]).assign(coded=0)
        s = pd.concat([a_, b_])
        s["q"] = pd.to_datetime(s["conclusion_date"], errors="coerce").dt.to_period("Q").dt.start_time
        g = s.dropna().groupby("q")["coded"].agg(["mean", "size"]).reset_index()
        return [{"q": q.strftime("%Y-%m-%d"), "share": float(m), "n": int(n)} for q, m, n in zip(g["q"], g["mean"], g["size"])]
    k = key_of("dasu_series", _sig("train_redacted.csv"), _sig("target_redacted.csv"))
    return cache().get_or_set(k, build, ttl=30 * 24 * 3600)


def model():
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is not None:
            return _model
        path = settings().var / "models" / f"dasu_code_model_{_sig('train_redacted.csv')}.joblib"
        if path.exists():
            _model = joblib.load(path)
            return _model
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.multiclass import OneVsRestClassifier
        from sklearn.preprocessing import MultiLabelBinarizer
        t0 = time.perf_counter()
        tr = pd.read_csv(settings().silver / "train_redacted.csv", usecols=["finding_redacted", "code_list"]).dropna()
        y = tr["code_list"].map(lambda s: [c for c in re.split(r"[;,|\s]+", str(s)) if c])
        mlb = MultiLabelBinarizer()
        Y = mlb.fit_transform(y)
        keep = Y.sum(0) >= 20
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=50000, sublinear_tf=True)
        X = vec.fit_transform(tr["finding_redacted"])
        clf = OneVsRestClassifier(LogisticRegression(solver="liblinear", class_weight="balanced")).fit(X, Y[:, keep])
        _model = (vec, clf, mlb.classes_[keep])
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(_model, path)
        logger.info("dasu_model_trained", extra={"fields": {"seconds": round(time.perf_counter() - t0, 1),
                                                            "n_train": int(len(tr)), "codes": int(keep.sum()),
                                                            "path": str(path)}})
        return _model


def suggest(text: str) -> dict:
    vec, clf, names = model()
    x = vec.transform([text])
    p = clf.predict_proba(x)[0]
    o = np.argsort(p)[::-1][:6]
    est = clf.estimators_[o[0]]
    coef = est.coef_[0]
    vocab = {i: w for w, i in vec.vocabulary_.items()}
    contrib = {vocab[i]: coef[i] * v for i, v in zip(x.indices, x.data) if " " not in vocab[i] and coef[i] > 0}
    hot = sorted(contrib, key=contrib.get, reverse=True)[:8]
    tiers = {w: (1 if r_i < 3 else 2) for r_i, w in enumerate(hot)}
    segs, pos = [], 0
    for m in re.finditer(r"\w+", text):          # same tokenisation as the console's highlighter
        if m.start() > pos:
            segs.append({"t": text[pos:m.start()], "k": 0})
        w = m.group(0)
        segs.append({"t": w, "k": tiers.get(w.lower(), 0)})
        pos = m.end()
    if pos < len(text):
        segs.append({"t": text[pos:], "k": 0})
    return {"codes": [{"code": str(names[i]), "score": float(p[i])} for i in o], "top": str(names[o[0]]),
            "terms": hot, "segments": segs}


# ------------------------------------------------------------------ batch coding jobs
_jobs: dict[str, dict] = {}


def _run(job_id: str, src: pd.DataFrame, txt_col: str) -> None:
    j = _jobs[job_id]
    try:
        j["status"] = "running"
        vec, clf, names = model()
        texts = src[txt_col].fillna("").astype(str)
        P = clf.predict_proba(vec.transform(texts))
        top = P.argmax(1)
        out = src.drop(columns=[txt_col]).copy()
        out["top_code"] = names[top]
        out["top_score"] = P.max(1).round(3)
        out["codes_at_0.5"] = [", ".join(names[np.where(r_ >= .5)[0]]) for r_ in P]
        out["text_start"] = texts.str[:160]
        cnt = pd.Series([c for r_ in out["codes_at_0.5"] for c in r_.split(", ") if c]).value_counts().head(12)
        path = settings().var / "jobs" / f"{job_id}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(path, index=False, encoding="utf-8-sig")
        j.update(status="done", n=int(len(out)), n_any=int((P >= .5).any(1).sum()),
                 counts=[{"code": k, "n": int(v)} for k, v in cnt.items()],
                 preview=out.head(200).to_dict("records"), finished=time.time())
    except Exception as e:  # noqa: BLE001
        logger.exception("dasu_batch_failed")
        j.update(status="failed", error=f"{type(e).__name__}: {e}")


def start_batch(org_id: int, upload: bytes | None, text_col: str | None) -> dict:
    if upload is not None:
        src = pd.read_csv(io.BytesIO(upload))
        if not text_col or text_col not in src.columns:
            raise BadInput(f"text_col must be one of {list(src.columns)}")
        txt_col = text_col
    else:
        src = gold.read("target_redacted.csv", "silver",
                        usecols=["monitoring_id", "tender_id", "conclusion_date", "audit_office", "finding_redacted"]).copy()
        txt_col = "finding_redacted"
    job_id = uuid.uuid4().hex[:16]
    _jobs[job_id] = {"id": job_id, "org_id": org_id, "status": "queued", "rows": int(len(src)), "started": time.time()}
    threading.Thread(target=_run, args=(job_id, src, txt_col), daemon=True).start()
    return {k: v for k, v in _jobs[job_id].items() if k != "org_id"}


def job(job_id: str, org_id: int) -> dict | None:
    j = _jobs.get(job_id)
    if not j or j["org_id"] != org_id:
        return None
    return {k: v for k, v in j.items() if k != "org_id"}


def backlog_size() -> int:
    return int(len(gold.read("target_redacted.csv", "silver", usecols=["monitoring_id", "tender_id", "conclusion_date",
                                                                      "audit_office", "finding_redacted"])))
