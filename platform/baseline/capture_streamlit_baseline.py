"""Capture a regression baseline from the ORIGINAL Streamlit console, unmodified.

Runs analysis/dashboard/app.py headlessly with streamlit.testing.v1.AppTest (the real script, the real
warehouse), drives its widgets the way a user would, and records what it renders: KPI tiles, table
shapes and key cells, X-ray tile states. The platform's regression tests compare the API against this
file, so the comparison is with the dashboard's own output, not with a re-implementation of it.

    cd platform/apps/api
    .venv\\Scripts\\python ..\\..\\baseline\\capture_streamlit_baseline.py --tid <32-hex> --codes "13577250 36427918"

Writes platform/baseline/streamlit_baseline.json (numbers only; names and people are not stored).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
APP = REPO / "analysis" / "dashboard" / "app.py"
sys.path.insert(0, str(APP.parent))
sys.path.insert(0, str(REPO / "analysis"))

from streamlit.testing.v1 import AppTest  # noqa: E402

KPI = re.compile(r'<div class="kpi"><div class="v">(.*?)</div><div class="l">(.*?)</div>', re.S)
TILE = re.compile(r'<div class="chk"[^>]*><div class="h">(.*?)</div><div class="st"[^>]*>(.*?)</div><div class="d">(.*?)</div>', re.S)


def strip(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def kpis(container) -> list[dict]:
    out = []
    for m in container.markdown:
        for v, lab in KPI.findall(m.value):
            out.append({"value": strip(v), "label": strip(lab)})
    return out


def tiles(container) -> list[dict]:
    out = []
    for m in container.markdown:
        for h, st, d in TILE.findall(m.value):
            det = strip(d)
            if "уповноваж" in strip(h).lower() or "officer" in strip(h).lower():
                det = det.split(" · ")[0]          # keep the count, drop officers' names
            out.append({"title": strip(h), "state": strip(st), "detail": det})
    return out


def frames(container) -> list[dict]:
    out = []
    for df in container.dataframe:
        v = df.value
        out.append({"rows": int(len(v)), "n_cols": int(len(v.columns))})
    return out


def by_label(widgets, *needles):
    for w in widgets:
        if any(n in (w.label or "") for n in needles):
            return w
    raise LookupError(f"no widget labelled {needles}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tid", required=True, help="tender id for the X-ray comparison")
    ap.add_argument("--codes", default="13577250 36427918", help="bidder codes for the AMCU check")
    ap.add_argument("--entity", default="13577250", help="EDRPOU for the registers comparison")
    ap.add_argument("--out", default=str(HERE / "streamlit_baseline.json"))
    a = ap.parse_args()

    t0 = time.perf_counter()
    at = AppTest.from_file(str(APP), default_timeout=3600)
    at.run()
    if at.exception:
        raise SystemExit(f"the console raised: {[e.message for e in at.exception]}")
    tabs = at.tabs
    base = {
        "captured_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "app": str(APP.relative_to(REPO)),
        "app_commit": subprocess.run(["git", "log", "-1", "--format=%h", "--", str(APP)], cwd=REPO, capture_output=True,
                                     text=True).stdout.strip(),
        "language": "uk (default)",
        "hero_kpis": kpis(at),
        "sections": {},
        "inputs": {"tid": a.tid, "codes": a.codes, "entity": a.entity},
    }
    names = ["overview", "linked", "amcu", "quiet", "dasu", "registers", "favouritism", "subcontracting", "priority",
             "models", "xray"]
    for i, nm in enumerate(names):
        base["sections"][nm] = {"kpis": kpis(tabs[i]), "frames": frames(tabs[i]), "tiles": tiles(tabs[i])}
    # DASU: the top suggested code for the default sample text
    m = [x.value for x in tabs[4].markdown if "Words behind" in x.value or "Слова, що підказують" in x.value]
    base["sections"]["dasu"]["top_code"] = re.search(r"`([^`]+)`", m[0]).group(1) if m else None

    # interactions, one at a time, as a user would do them
    by_label(at.text_area, "Коди ЄДРПОУ", "Bidder EDRPOU").set_value(a.codes)
    by_label(at.text_input, "32 символи", "32-character").set_value(a.tid)
    by_label(at.text_input, "ЄДРПОУ або повне ПІБ", "EDRPOU or full name").set_value(a.entity)
    at.run()
    if at.exception:
        raise SystemExit(f"the console raised after input: {[e.message for e in at.exception]}")
    tabs = at.tabs
    base["sections"]["amcu_codes"] = {"kpis": kpis(tabs[2]), "frames": frames(tabs[2])}
    base["sections"]["xray_tender"] = {"tiles": tiles(tabs[10]), "frames": frames(tabs[10]), "kpis": kpis(tabs[10]),
                                       "summary": [strip(x.value) for x in tabs[10].markdown if 'class="why"' in x.value]}
    base["sections"]["registers_entity"] = {"kpis": kpis(tabs[5])}
    base["seconds"] = round(time.perf_counter() - t0, 1)
    Path(a.out).write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"baseline written to {a.out} in {base['seconds']} s")


if __name__ == "__main__":
    main()
