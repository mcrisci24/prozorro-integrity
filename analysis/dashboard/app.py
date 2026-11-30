"""Prozorro integrity console: the seven recommendations as live, visual tools.

© 2026 Mark Crisci. All rights reserved. Proprietary; see LICENSE at the repository root.

For Ukrainian oversight bodies (AMCU, DASU, NAZK, Prozorro). Live screens read the
PROZORRO.DEV tables that refresh_live.py keeps current from the public Prozorro feed;
analysis screens read the latest results in data/gold. Every flag is a reason to look
closer; none declares anyone guilty (project rule 1).

Color: the dataviz skill's validated dark palette (first three categorical slots, valid
all-pairs on #1a1a19), its status palette for AMCU/DASU flags (always with a label), a
blue sequential ramp and a blue<->red diverging pair with a gray midpoint. Ukrainian blue
and yellow appear only as decoration, never as data.

    py -3.12 -m streamlit run analysis/dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.paths import BRONZE, GOLD, SILVER  # noqa: E402
import json  # noqa: E402

import datetime as dt
import hashlib
import html
import re

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import snowflake.connector
import streamlit as st

from en_names import Translator, region_en, translit  # noqa: E402

# ---------------------------------------------------------------- tokens
SURF, PAGE, LINE = "#1a1a19", "#121211", "#2c2c2a"
INK, INK2, MUTED = "#f0efec", "#c3c2b7", "#8a897f"
S1, S2, S3 = "#3987e5", "#d95926", "#199e70"            # categorical slots 1-3 (dark)
GOOD, WARN, SERIOUS, CRIT = "#0ca30c", "#fab219", "#ec835a", "#d03b3b"
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
DIV_LO, DIV_MID, DIV_HI = "#3987e5", "#383835", "#e66767"
UA_BLUE, UA_YELLOW = "#0057B7", "#FFD500"                 # decoration only

DEV = "PROZORRO.DEV"
LB = f"{DEV}.MC_V_LOT_BIDS_LIVE_UNMASKED"
CON = f"{DEV}.MC_BID_CONTACTS_LIVE"
OWN = f"{DEV}.MC_V_EDR_OWNERS_LATEST"
OFF = f"{DEV}.MC_TENDER_OFFICERS_LIVE"
ENT = f"{DEV}.MC_V_EDR_ENTITIES_LATEST"
AMCU = f"{DEV}.MC_V_AMCU_DECISIONS_LATEST"
AMCU_F = f"{DEV}.MC_V_AMCU_FIRMS"
PAIRS = f"{DEV}.MC_V_STRICT_PAIRS"
FEED = f"{DEV}.MC_FEED_TENDERS"
API = "https://public-api.prozorro.gov.ua/api/2.5/tenders/"
KEY = "'[^А-ЯІЇЄҐA-Z]'"
PKEY = f"REGEXP_REPLACE(REGEXP_REPLACE(party_norm, ' КЕРІВНИК$', ''), {KEY}, '')"

REGIONS = {  # administrative centers, (lat, lon)
    "Вінницька": (49.233, 28.468), "Волинська": (50.747, 25.325), "Дніпропетровська": (48.465, 35.046),
    "Донецька": (48.015, 37.802), "Житомирська": (50.254, 28.658), "Закарпатська": (48.621, 22.288),
    "Запорізька": (47.838, 35.139), "Івано-Франківська": (48.922, 24.711), "Київська": (49.95, 30.95),
    "м. Київ": (50.450, 30.523), "Кіровоградська": (48.508, 32.262), "Луганська": (48.574, 39.307),
    "Львівська": (49.839, 24.029), "Миколаївська": (46.975, 31.994), "Одеська": (46.482, 30.723),
    "Полтавська": (49.588, 34.551), "Рівненська": (50.619, 26.251), "Сумська": (50.907, 34.798),
    "Тернопільська": (49.553, 25.594), "Харківська": (49.993, 36.230), "Херсонська": (46.635, 32.616),
    "Хмельницька": (49.421, 26.996), "Черкаська": (49.444, 32.059), "Чернівецька": (48.292, 25.935),
    "Чернігівська": (51.498, 31.289), "Крим": (44.952, 34.102), "Севастополь": (44.616, 33.525),
}

st.set_page_config(page_title="Prozorro integrity console", page_icon="🔎", layout="wide")
UK = st.sidebar.radio("Мова / Language", ["Українська", "English"], horizontal=True) == "Українська"
EN_DATA = (not UK) and st.sidebar.toggle(
    "Show data in English", value=True,
    help="People's names in Latin letters (the official Ukrainian transliteration, as in passports). "
         "Organizations and texts are machine-translated inside Snowflake. Switch off for the Ukrainian originals.")


def t(uk: str, en: str) -> str:
    return uk if UK else en


# ---------------------------------------------------------------- style
st.markdown(f"""
<style>
.block-container {{padding-top: 1.2rem; max-width: 1500px;}}
.hero {{position: relative; padding: 26px 30px 22px; border-radius: 18px; margin-bottom: 14px;
  background: radial-gradient(1200px 300px at 0% 0%, rgba(57,135,229,.22), transparent 60%),
              radial-gradient(800px 260px at 100% 0%, rgba(255,213,0,.08), transparent 60%), {SURF};
  border: 1px solid {LINE}; overflow: hidden;}}
.hero h1 {{font-size: 2.15rem; line-height: 1.15; margin: 0 0 6px; color: {INK}; letter-spacing: -.02em;}}
.hero p {{color: {INK2}; margin: 0; font-size: 1.02rem; max-width: 900px;}}
.flagbar {{position:absolute; left:0; top:0; bottom:0; width:6px;
  background: linear-gradient({UA_BLUE} 0 50%, {UA_YELLOW} 50% 100%);}}
.live {{display:inline-flex; align-items:center; gap:8px; font-size:.78rem; letter-spacing:.12em;
  color:{INK2}; text-transform:uppercase; margin-bottom:10px;}}
.dot {{width:9px; height:9px; border-radius:50%; background:{GOOD}; box-shadow:0 0 0 0 rgba(12,163,12,.7);
  animation: pulse 1.8s infinite;}}
@keyframes pulse {{0% {{box-shadow:0 0 0 0 rgba(12,163,12,.65);}} 70% {{box-shadow:0 0 0 12px rgba(12,163,12,0);}}
  100% {{box-shadow:0 0 0 0 rgba(12,163,12,0);}}}}
.kpi {{background:{SURF}; border:1px solid {LINE}; border-radius:16px; padding:16px 18px 10px; height:100%;
  transition: transform .15s ease, border-color .15s ease;}}
.kpi:hover {{transform: translateY(-2px); border-color:{S1};}}
.kpi .v {{font-size:2.1rem; font-weight:750; color:{INK}; letter-spacing:-.02em; line-height:1.05;}}
.kpi .v small {{font-size:1rem; color:{MUTED}; font-weight:500;}}
.kpi .l {{color:{INK2}; font-size:.86rem; margin-top:4px;}}
.kpi .s {{color:{MUTED}; font-size:.74rem; margin-top:6px;}}
.card {{background:{SURF}; border:1px solid {LINE}; border-radius:16px; padding:16px 18px; margin-bottom:12px;}}
.why {{border-left:3px solid {S1}; padding:8px 14px; color:{INK2}; font-size:.88rem; background:rgba(57,135,229,.06);
  border-radius:0 10px 10px 0; margin:6px 0 14px;}}
.badge {{display:inline-block; padding:2px 9px; border-radius:999px; font-size:.75rem; margin:2px 4px 2px 0;
  border:1px solid {LINE}; color:{INK2};}}
.badge.crit {{border-color:{CRIT}; color:#f3b0b0;}} .badge.warn {{border-color:{WARN}; color:#ffd98a;}}
.badge.good {{border-color:{GOOD}; color:#9fe39f;}}
mark.k1 {{background:rgba(57,135,229,.45); color:{INK}; border-radius:4px; padding:0 2px;}}
mark.k2 {{background:rgba(57,135,229,.25); color:{INK}; border-radius:4px; padding:0 2px;}}
.textbox {{background:{SURF}; border:1px solid {LINE}; border-radius:12px; padding:14px 16px; line-height:1.7; color:{INK2};}}
div[data-baseweb="tab-list"] button {{font-size:.95rem;}}
.chk {{background:{SURF}; border:1px solid {LINE}; border-radius:14px; padding:12px 14px 10px; height:100%; margin-bottom:10px;}}
.chk .h {{color:{INK2}; font-size:.8rem; letter-spacing:.04em; text-transform:uppercase;}}
.chk .st {{font-size:1.15rem; font-weight:700; margin:4px 0 2px;}}
.chk .d {{color:{INK}; font-size:.86rem; min-height:2.4em;}}
.chk .e {{color:{MUTED}; font-size:.72rem; margin-top:6px; border-top:1px dashed {LINE}; padding-top:6px;}}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data access
@st.cache_resource
def conn():
    # keep-alive stops Snowflake ending the session while the app sits idle
    return snowflake.connector.connect(connection_name="prozorro", application="integrity_console",
                                       client_session_keep_alive=True)


@st.cache_data(ttl=900, show_spinner=False)
def sql(q: str) -> pd.DataFrame:
    for attempt in (1, 2):
        try:
            cur = conn().cursor()
            cur.execute(q)
            return pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
        except (snowflake.connector.errors.DatabaseError, snowflake.connector.errors.ProgrammingError) as e:
            # an expired or closed session: drop the cached connection, log in again, retry once
            msg = str(e).lower()
            if attempt == 1 and ("390114" in msg or "expired" in msg or "session" in msg or "closed" in msg):
                conn.clear()
                continue
            raise


@st.cache_resource
def translator() -> Translator:
    return Translator(lambda: conn().cursor(), GOLD / "translation_cache.csv")


def en_names(values) -> list:
    """English versions of a column of names when the English data switch is on."""
    vals = list(values)
    if not EN_DATA or not vals:
        return vals
    m = translator().names(vals)
    return [m.get(v, v) for v in vals]


def en_name(v):
    return en_names([v])[0]


def en_people(values) -> list:
    """Columns that are always people (officers, founders, the convicted): transliterated, never translated."""
    vals = list(values)
    return [translit(v) if EN_DATA and isinstance(v, str) else v for v in vals]


def en_region(v):
    return region_en(v) if EN_DATA else v


@st.cache_data(show_spinner=False)
def successors() -> pd.DataFrame:
    p = GOLD / "successor_firms.csv"
    return pd.read_csv(p, dtype={"edrpou": str, "successors": str}) if p.exists() else pd.DataFrame()


@st.cache_data(show_spinner=False)
def review_scores() -> pd.DataFrame:
    p = GOLD / "review_score.csv"
    if not p.exists():
        return pd.DataFrame(columns=["score"])
    return pd.read_csv(p, dtype={"edrpou": str, "first_d": str}).set_index("edrpou")


IND_SQL = {  # war-critical industries by CPV, as in critical_industries.py
    "defence and security": "(LEFT(cpv, 2) = '35' OR LEFT(cpv, 4) IN ('7971', '7972'))",
    "fuel and energy": "(LEFT(cpv, 2) IN ('09', '65') OR LEFT(cpv, 3) = '311')",
    "food and agriculture": "LEFT(cpv, 2) IN ('15', '03')",
    "medical": "LEFT(cpv, 2) IN ('33', '85')",
    "construction and fortification": "LEFT(cpv, 2) IN ('45', '44', '71')",
    "vehicles, repair and transport": "LEFT(cpv, 2) IN ('34', '50', '60', '63')",
    "communications and IT": "LEFT(cpv, 2) IN ('32', '30', '48', '64', '72')",
    "clothing, kit and supplies": "LEFT(cpv, 2) IN ('18', '39')",
}
IND_EN = {"defence and security": "defense and security"}   # the research files' British key, shown in American English
IND_UK = {"defence and security": "оборона і безпека", "fuel and energy": "пальне, енергія",
          "food and agriculture": "продукти, агро", "medical": "медицина",
          "construction and fortification": "будівництво, фортифікації", "vehicles, repair and transport": "транспорт, ремонт",
          "communications and IT": "зв'язок, ІТ", "clothing, kit and supplies": "одяг, спорядження, приладдя"}


def codes(text: str) -> list[str]:
    return sorted(set(re.findall(r"\b\d{8}(?:\d{2})?\b", text or "")))


def region_xy(region: str | None, salt: str = "") -> tuple[float, float] | None:
    if not isinstance(region, str):
        return None
    for k, v in REGIONS.items():
        if k in region:
            h = int(hashlib.md5((salt or region).encode()).hexdigest()[:8], 16)
            jx = ((h % 1000) / 1000 - .5) * (.6 if salt else 0)
            jy = (((h // 1000) % 1000) / 1000 - .5) * (.4 if salt else 0)
            return v[0] + jy, v[1] + jx
    return None


def region_name(region: str | None) -> str:
    """Clean region label: some buyers write their district into the region field."""
    for k in REGIONS:
        if isinstance(region, str) and k in region:
            return k if k.startswith("м.") or k in ("Крим", "Севастополь") else f"{k} обл."
    return str(region)


def fig_base(fig: go.Figure, h: int = 420) -> go.Figure:
    fig.update_layout(height=h, paper_bgcolor=SURF, plot_bgcolor=SURF, margin=dict(l=20, r=20, t=36, b=20),
                      font=dict(color=INK2, size=13), hoverlabel=dict(bgcolor=PAGE, bordercolor=LINE, font_color=INK),
                      legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=INK2)))
    fig.update_xaxes(gridcolor=LINE, zerolinecolor=LINE, linecolor=LINE)
    fig.update_yaxes(gridcolor=LINE, zerolinecolor=LINE, linecolor=LINE)
    return fig


def kpi(col, value: str, label: str, sub: str = ""):
    col.markdown(f'<div class="kpi"><div class="v">{value}</div><div class="l">{label}</div>'
                 f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


FORMS = [("ТОВАРИСТВО З ОБМЕЖЕНОЮ ВІДПОВІДАЛЬНІСТЮ", "ТОВ"), ("ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО", "ПрАТ"),
         ("АКЦІОНЕРНЕ ТОВАРИСТВО", "АТ"), ("ПРИВАТНЕ ПІДПРИЄМСТВО", "ПП"), ("ДЕРЖАВНЕ ПІДПРИЄМСТВО", "ДП"),
         ("КОМУНАЛЬНЕ ПІДПРИЄМСТВО", "КП"), ("ФІЗИЧНА ОСОБА-ПІДПРИЄМЕЦЬ", "ФОП"), ("ФІЗИЧНА ОСОБА - ПІДПРИЄМЕЦЬ", "ФОП")]


def short(name) -> str:
    s = str(name)
    for long_, abbr in FORMS:
        s = re.sub(long_, abbr, s, flags=re.I)
    return s.replace('"', "").replace("«", "").replace("»", "").strip()[:36]


def why(text: str):
    st.markdown(f'<div class="why">{text}</div>', unsafe_allow_html=True)


def lerp(c1: str, c2: str, x: float) -> list[int]:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return [int(a[i] + (b[i] - a[i]) * x) for i in range(3)]


def diverging(r: float) -> list[int]:
    """Over-representation ratio -> blue (under) / gray (normal) / red (over)."""
    x = float(np.clip(np.log2(max(r, 1e-6)) / 2, -1, 1))
    return lerp(DIV_MID, DIV_HI, x) if x >= 0 else lerp(DIV_MID, DIV_LO, -x)


def network(nodes: pd.DataFrame, edges: pd.DataFrame, kinds: dict, h: int = 560,
            min_comp: int = 1, max_nodes: int = 400) -> go.Figure:
    """nodes: id, label, person(bool), amcu(bool); edges: a, b, kind (keys of kinds -> (label, color)).
    min_comp keeps only clusters of at least that many nodes, largest first, up to max_nodes."""
    g = nx.Graph()
    g.add_nodes_from(nodes["id"])
    g.add_edges_from(zip(edges["a"], edges["b"]))
    if min_comp > 1:
        comps = sorted((c for c in nx.connected_components(g) if len(c) >= min_comp), key=len, reverse=True)
        keep, n = set(), 0
        for c in comps:
            if n + len(c) > max_nodes:
                break
            keep |= c
            n += len(c)
        if keep:
            g = g.subgraph(keep).copy()
            nodes = nodes[nodes["id"].isin(keep)]
            edges = edges[edges["a"].isin(keep) & edges["b"].isin(keep)]
    comps = sorted(nx.connected_components(g), key=len, reverse=True)
    if min_comp > 1 and len(comps) > 1:
        # a gallery: each cluster laid out on its own and placed in a grid cell, so no cluster
        # is squashed by the empty space between clusters
        ncol = int(np.ceil(np.sqrt(len(comps) * 1.8)))
        pos = {}
        for i, comp in enumerate(comps):
            sub = nx.spring_layout(g.subgraph(comp), seed=7, iterations=100)
            arr = np.array(list(sub.values()))
            span = max(np.ptp(arr, axis=0).max(), 1e-9)
            r_, c_ = divmod(i, ncol)
            for node, xy in sub.items():
                pos[node] = ((xy[0] - arr[:, 0].mean()) / span * .72 + c_, -(xy[1] - arr[:, 1].mean()) / span * .72 - r_ * 1.0)
    else:
        pos = nx.spring_layout(g, seed=7, k=1.6 / max(np.sqrt(len(g)), 1), iterations=80)
    fig = go.Figure()
    for k, (lab, col) in kinds.items():
        e = edges[edges["kind"] == k]
        xs, ys = [], []
        for a, b in zip(e["a"], e["b"]):
            if a in pos and b in pos:
                xs += [pos[a][0], pos[b][0], None]
                ys += [pos[a][1], pos[b][1], None]
        if xs:
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=col, width=2), name=lab,
                                     hoverinfo="skip", opacity=.9))
    deg = dict(g.degree())
    for person, sym, lab in ((False, "circle", t("компанія", "company")), (True, "diamond", t("фізична особа / ФОП", "person / sole trader"))):
        n = nodes[nodes["person"] == person]
        if not len(n):
            continue
        fig.add_trace(go.Scatter(
            x=[pos[i][0] for i in n["id"]], y=[pos[i][1] for i in n["id"]], mode="markers", name=lab,
            marker=dict(symbol=sym, size=[10 + 3 * min(deg.get(i, 1), 8) for i in n["id"]], color=INK,
                        line=dict(color=[CRIT if a else SURF for a in n["amcu"]], width=[3 if a else 2 for a in n["amcu"]])),
            text=n["label"], hovertemplate="%{text}<extra></extra>"))
    if nodes["amcu"].any():
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=t("рішення АМКУ", "AMCU decision"),
                                 marker=dict(size=11, color=SURF, line=dict(color=CRIT, width=3))))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig_base(fig, h)


# ---------------------------------------------------------------- shared data
ANCHOR = sql(f"SELECT MAX(event_date)::DATE::STRING AS d FROM {LB}").iloc[0]["d"]


def data_status() -> dict:
    """What the data really covers, read from disk: the last successful feed refresh (and the
    last run's status) from refresh_log.jsonl, the newest AMCU register snapshot, and when the
    company register was downloaded."""
    s = {"ok_at": None, "last_status": None, "amcu": None, "edr": None}
    try:
        runs = [json.loads(x) for x in (BRONZE / "prozorro_feed" / "refresh_log.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        ok = [r for r in runs if r.get("status") == "ok"]
        s["ok_at"] = ok[-1].get("finished") if ok else None
        s["last_status"] = runs[-1].get("status") if runs else None
    except (OSError, ValueError):
        pass
    try:
        man = json.loads((BRONZE / "amcu" / "manifest.json").read_text(encoding="utf-8"))
        ds = [dt.datetime.strptime(m.group(1), "%d.%m.%Y").date() for v in man.values()
              if v.get("status") == "ok" and (m := re.search(r"(\d{2}\.\d{2}\.\d{4})", v.get("name") or ""))]
        s["amcu"] = max(ds).isoformat() if ds else None
    except (OSError, ValueError):
        pass
    uo = BRONZE / "edr" / "UO.zip"
    if uo.exists():
        s["edr"] = dt.date.fromtimestamp(uo.stat().st_mtime).isoformat()
    for key, sub in (("amcu_run", "amcu"), ("edr_run", "edr")):   # last weekly-job result, if any
        try:
            last = (BRONZE / sub / "refresh_log.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1]
            s[key] = json.loads(last).get("status")
        except (OSError, ValueError, IndexError):
            s[key] = None
    return s


STATUS = data_status()
_OK_AT = STATUS["ok_at"]
_AGE = (dt.datetime.now() - dt.datetime.fromisoformat(_OK_AT)).days if _OK_AT else None
FRESH_OK = _AGE is not None and _AGE <= 1       # refreshed within the last day or so
_DOT_STYLE = "" if FRESH_OK else f' style="background:{WARN}; animation:none"'
DOT = f'<span class="dot"{_DOT_STYLE}></span>'


@st.cache_data(ttl=900, show_spinner=False)
def linked_pairs_values() -> str:
    """Contact-linked pairs (sole_traders.py) plus the 188 ownership pairs, as SQL VALUES."""
    lk = pd.read_csv(GOLD / "sole_trader_links.csv", dtype=str)
    return ", ".join(f"('{a}', '{b}', 'contact')" for a, b in zip(lk["ea"], lk["eb"]))


@st.cache_data(ttl=900, show_spinner=False)
def regional() -> tuple[pd.DataFrame, pd.DataFrame]:
    v = linked_pairs_values()
    q = f"""
    WITH cp AS (SELECT column1 AS a, column2 AS b FROM VALUES {v}
                UNION SELECT firm_a, firm_b FROM {PAIRS}),
    lots AS (SELECT DISTINCT x.tid, x.lot_id, x.buyer_region
             FROM {LB} x JOIN {LB} y ON y.tid = x.tid AND y.lot_id = x.lot_id AND x.edrpou <> y.edrpou
             JOIN cp ON cp.a = x.edrpou AND cp.b = y.edrpou),
    allr AS (SELECT buyer_region, COUNT(DISTINCT tid || lot_id) AS all_lots FROM {LB} GROUP BY 1)
    SELECT a.buyer_region, a.all_lots, COUNT(DISTINCT l.tid || l.lot_id) AS linked_lots
    FROM allr a LEFT JOIN lots l ON l.buyer_region = a.buyer_region GROUP BY 1, 2"""
    reg = sql(q)
    mon = sql(f"""
    WITH cp AS (SELECT column1 AS a, column2 AS b FROM VALUES {v}
                UNION SELECT firm_a, firm_b FROM {PAIRS})
    SELECT DATE_TRUNC('month', x.event_date)::DATE AS m, COUNT(DISTINCT x.tid || x.lot_id) AS lots
    FROM {LB} x JOIN {LB} y ON y.tid = x.tid AND y.lot_id = x.lot_id
    JOIN cp ON cp.a = x.edrpou AND cp.b = y.edrpou GROUP BY 1 ORDER BY 1""")
    return reg, mon


# ---------------------------------------------------------------- sidebar
_when = _OK_AT[:16].replace("T", " ") if _OK_AT else None
st.sidebar.markdown(f'<div class="live">{DOT}'
                    + (t(f"Оновлено {_when}", f"Refreshed {_when}") if _when else t("Ще не оновлювалося", "Not refreshed yet"))
                    + '</div>', unsafe_allow_html=True)
_na = t("невідомо", "unknown")
st.sidebar.caption(
    t(f"Найновіший тендер у даних: {ANCHOR}. Останнє успішне оновлення каналу Prozorro: {_when or _na}"
      + (f" ({_AGE} дн. тому)" if _AGE is not None else "") + ". "
      f"Реєстр АМКУ станом на {STATUS['amcu'] or _na}. Реєстр компаній (ЄДР) завантажено {STATUS['edr'] or _na}.",
      f"Newest tender in the data: {ANCHOR}. Last successful Prozorro feed refresh: {_when or _na}"
      + (f" ({_AGE} days ago)" if _AGE is not None else "") + ". "
      f"AMCU register as of {STATUS['amcu'] or _na}. Company register (EDR) downloaded {STATUS['edr'] or _na}."))
if STATUS["last_status"] and STATUS["last_status"] != "ok":
    st.sidebar.caption(t("Останній запуск оновлення завершився помилкою: ", "The last refresh run failed: ")
                       + html.escape(STATUS["last_status"][:160]))
for _k, _uk, _en in (("amcu_run", "Останнє оновлення реєстру АМКУ не вдалося: ", "The last AMCU register refresh failed: "),
                     ("edr_run", "Останнє оновлення ЄДР не вдалося: ", "The last EDR refresh failed: ")):
    if STATUS.get(_k) and STATUS[_k] != "ok":
        st.sidebar.caption(t(_uk, _en) + html.escape(STATUS[_k][:120]))
st.sidebar.markdown("---")
st.sidebar.markdown(f'<div style="color:{MUTED}; font-size:.75rem; margin-top:18px">© 2026 Mark Crisci. '
                    + t("Усі права захищено.", "All rights reserved.") + "</div>", unsafe_allow_html=True)
st.sidebar.caption(t("Кожен сигнал це привід придивитися, а не доказ вини. Імена подано як шаблони для перевірки.",
                     "Every flag is a reason to look closer, not proof of guilt. Names appear as patterns to review."))

# ---------------------------------------------------------------- hero
st.markdown(f"""
<div class="hero"><div class="flagbar"></div>
<div class="live">{DOT}{t(f'Дані Prozorro до {ANCHOR}', f'Prozorro data to {ANCHOR}')}</div>
<h1>{t('Прозорість під лупою', 'Transparency, under the lens')}</h1>
<p>{t('Сім інструментів, які показують, де конкуренція може бути інсценованою, хто кого обирає і куди йдуть гроші. '
      'Кожен перевірено незалежно рішеннями АМКУ та висновками ДАСУ.',
      'Seven tools that show where competition may be staged, who keeps choosing whom, and where the money goes. '
      'Each one is validated independently against AMCU decisions and DASU findings.')}</p>
</div>""", unsafe_allow_html=True)

with st.spinner(t("Збираємо картину по всій Україні...", "Assembling the national picture...")):
    reg, mon = regional()

k1, k2, k3, k4 = st.columns(4)
kpi(k1, f"{int(reg['linked_lots'].sum()):,}", t("лотів, де змагалися пов'язані учасники", "lots contested by linked bidders"),
    t("спільний власник, телефон або e-mail", "shared owner, phone or email"))
kpi(k2, '20.4%<small> vs 1.1%</small>', t("пари зі спільним телефоном: обидві покарані АМКУ", "shared-phone pairs: both sanctioned by AMCU"),
    t("незалежна перевірка, p = 3e-28", "independent validation, p = 3e-28"))
kpi(k3, "161", t("шаблонів «посадовець → постачальник»", "officer → supplier patterns"),
    t("перевірка наперед (2021–24): 50% проти 25% перевірок, лише 28 перевірок порушень", "out of time (2021-24): 50% vs 25% of audits, on only 28 audits violations"))
kpi(k4, "288", t("вироків із встановленими особами", "convictions with a named person"),
    t("реєстр НАЗК за номером справи", "NAZK register by case number"))
if len(mon):
    m = mon.copy()
    m["m"] = pd.to_datetime(m["m"])
    m = m[m["m"] >= "2020-01-01"]
    spark = go.Figure(go.Scatter(x=m["m"], y=m["lots"], mode="lines", line=dict(color=S1, width=2),
                                 fill="tozeroy", fillcolor="rgba(57,135,229,.12)",
                                 hovertemplate="%{x|%b %Y}: %{y} " + t("лотів", "lots") + "<extra></extra>"))
    fig_base(spark, 120).update_layout(margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    spark.update_xaxes(showgrid=False, tickfont=dict(size=10))
    spark.update_yaxes(visible=False)
    spark.add_vline(x=pd.Timestamp("2022-02-24").timestamp() * 1000, line=dict(color=MUTED, dash="dot", width=1),
                    annotation_text=t("вторгнення", "invasion"), annotation_font_color=MUTED)
    st.plotly_chart(spark, use_container_width=True, config={"displayModeBar": False})

# ---------------------------------------------------------------- the buyer's side
GOLD_T = "PROZORRO.GOLD.GOLD_FEATURE_ENRICHED_TENDERS"
AMT = "COALESCE(NULLIF(TOTAL_CONTRACT_AMOUNT, 0), WINNING_AWARD_AMOUNT)"
NATIONAL_HHI, NATIONAL_TOP1 = 2067, 0.35   # national medians from the buyer-side study (reported; real Dec-2021 UAH, 5+ awards)


@st.cache_data(ttl=3600, show_spinner=False)
def buyer_spend(buyer: str) -> pd.DataFrame:
    """One buyer's awarded money by supplier, 2018 to 2025, nominal UAH; direct = reporting or negotiation.
    Checked on 17 Nov 2026 against buyer 02142359: 419.58M, 84.7% direct, top supplier 55.6%, top two 66.0%."""
    if not re.fullmatch(r"\d{8}", str(buyer or "")):
        return pd.DataFrame(columns=["sup", "v", "d", "n", "share"])
    df = sql(f"""SELECT WINNING_SUPPLIER_EDRPOU AS sup, SUM({AMT}) AS v,
                        SUM(IFF(PROCUREMENT_METHOD_TYPE IN ('reporting', 'negotiation', 'negotiation.quick'), {AMT}, 0)) AS d,
                        COUNT(*) AS n
                 FROM {GOLD_T}
                 WHERE PROCURER_EDRPOU = '{buyer}' AND WINNING_SUPPLIER_EDRPOU IS NOT NULL
                   AND STATUS NOT IN ('cancelled', 'unsuccessful') AND YEAR(DATE_CREATED) BETWEEN 2018 AND 2025
                 GROUP BY 1""")
    for c in ("v", "d"):
        df[c] = pd.to_numeric(df[c]).fillna(0.0)
    df = df[df["v"] > 0].sort_values("v", ascending=False).reset_index(drop=True)
    tot = df["v"].sum()
    df["share"] = df["v"] / tot if tot else 0.0
    return df


def buyer_lens(cols, df: pd.DataFrame, winners=()):
    """The buyer's side as KPIs: concentration, largest supplier, direct awards, and where this winner ranks."""
    tot = df["v"].sum()
    hhi = float(((df["share"] * 100) ** 2).sum())
    top1 = float(df["share"].iloc[0]) if len(df) else 0.0
    direct = float(df["d"].sum() / tot) if tot else 0.0
    kpi(cols[0], f"{hhi:,.0f}<small> vs {NATIONAL_HHI:,}</small>", t("HHI замовника", "Buyer HHI"),
        t("медіана по Україні; понад 2 500 = висока концентрація",
          "national median; above 2,500 = highly concentrated"))
    kpi(cols[1], f"{top1:.0%}<small> vs {NATIONAL_TOP1:.0%}</small>", t("частка найбільшого постачальника", "largest supplier's share"),
        t("медіана по Україні", "national median"))
    kpi(cols[2], f"{direct:.0%}", t("без конкурентних торгів", "awarded without a competitive tender"),
        t(f"з {tot / 1e6:,.1f} млн ₴, 2018-2025, номінально", f"of {tot / 1e6:,.1f}M UAH, 2018 to 2025, nominal"))
    if len(cols) > 3:
        hit = df.index[df["sup"].isin(list(winners))]
        if len(hit):
            r = int(hit[0])
            sh = float(df.at[r, "share"])
            kpi(cols[3], f"#{r + 1}<small> · {sh:.0%}</small>" if sh >= 0.1 else f"#{r + 1}<small> · {sh:.1%}</small>",
                t("місце переможця серед постачальників замовника", "winner's rank among the buyer's suppliers"),
                t("за сумою, 2018-2025", "by money, 2018 to 2025"))
        else:
            kpi(cols[3], t("немає", "none"), t("місце переможця серед постачальників", "winner's rank among suppliers"),
                t("переможець не має договорів 2018-2025", "the winner has no contracts here, 2018 to 2025"))


tabs = st.tabs([
    "🗺️ " + t("Огляд", "Overview"),
    "🔗 " + t("1 Пов'язані учасники", "1 Linked bidders"),
    "⚖️ " + t("2 Перевірка АМКУ", "2 AMCU check"),
    "🌫️ " + t("3 Тихі ринки", "3 Quiet markets"),
    "📝 " + t("4 Коди ДАСУ", "4 DASU codes"),
    "🗂️ " + t("5 Реєстри", "5 Registers"),
    "🎯 " + t("6 Фаворитизм", "6 Favoritism"),
    "🧩 " + t("7 Субпідряд", "7 Subcontracting"),
    "🚩 " + t("8 Пріоритет перевірки", "8 Review priority"),
    "📊 " + t("9 Якість моделей", "9 Model performance"),
    "🔬 " + t("10 Рентген тендера", "10 Tender X-ray"),
    "💼 " + t("11 Для бізнесу", "11 For business"),
])

# ================================================================ overview
with tabs[0]:
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"#### {t('Де змагаються пов’язані учасники', 'Where linked bidders compete')}")
        r = reg.copy()
        r["xy"] = r["buyer_region"].map(region_xy)
        r = r.dropna(subset=["xy"])
        r["buyer_region"] = r["buyer_region"].map(region_name)
        r["buyer_region"] = [en_region(x) for x in r["buyer_region"]]
        r = r.groupby(r["xy"].astype(str)).agg(buyer_region=("buyer_region", "first"), xy=("xy", "first"),
                                                all_lots=("all_lots", "sum"), linked_lots=("linked_lots", "sum")).reset_index(drop=True)
        tot_l, tot_a = r["linked_lots"].sum(), r["all_lots"].sum()
        r["ratio"] = (r["linked_lots"] / max(tot_l, 1)) / (r["all_lots"] / max(tot_a, 1))
        r["lat"], r["lon"] = r["xy"].map(lambda p: p[0]), r["xy"].map(lambda p: p[1])
        r["color"] = r["ratio"].map(lambda x: diverging(x) + [230])
        r["ratio_s"] = r["ratio"].map(lambda x: f"· {x:.1f}x " + t("від норми", "of normal"))
        r["officer"], r["from"], r["to"] = "", "", ""
        arcs = pd.DataFrame()
        fc = GOLD / "officer_follow_cases.csv"
        if fc.exists():
            f = pd.read_csv(fc, dtype=str)
            f = f[f["same_phone"].str.lower() == "true"]
            ids = sorted(set(f["from_buyer"]) | set(f["to_buyer"]))
            if ids:
                b = sql(f"SELECT buyer_id, ANY_VALUE(buyer_region) AS region, ANY_VALUE(buyer_name) AS name FROM {LB} "
                        f"WHERE buyer_id IN ({', '.join(repr(i) for i in ids)}) GROUP BY 1")
                bi = b.set_index("buyer_id")
                bi["name"] = en_names(bi["name"])
                offn = dict(zip(f["officer_name"], en_people(f["officer_name"])))
                rows = []
                for _, x in f.iterrows():
                    if x["from_buyer"] in bi.index and x["to_buyer"] in bi.index:
                        a_ = region_xy(bi.at[x["from_buyer"], "region"], x["from_buyer"])
                        b_ = region_xy(bi.at[x["to_buyer"], "region"], x["to_buyer"])
                        if a_ and b_:
                            rows.append({"src": [a_[1], a_[0]], "dst": [b_[1], b_[0]], "officer": offn.get(x["officer_name"], x["officer_name"]),
                                         "from": bi.at[x["from_buyer"], "name"], "to": "→ " + str(bi.at[x["to_buyer"], "name"]),
                                         "buyer_region": "", "linked_lots": "", "ratio_s": ""})
                arcs = pd.DataFrame(rows)
        layers = [pdk.Layer("ColumnLayer", r, get_position=["lon", "lat"], get_elevation="linked_lots",
                            elevation_scale=110, radius=15000, get_fill_color="color", pickable=True, auto_highlight=True,
                            extruded=True)]
        if len(arcs):
            layers.append(pdk.Layer("ArcLayer", arcs, get_source_position="src", get_target_position="dst",
                                    get_source_color=lerp(S2, S2, 0) + [220], get_target_color=lerp(UA_YELLOW, UA_YELLOW, 0) + [230],
                                    get_width=2.2, pickable=True, auto_highlight=True))
        deck = pdk.Deck(layers=layers, map_provider="carto", map_style=pdk.map_styles.CARTO_DARK,
                        initial_view_state=pdk.ViewState(latitude=48.2, longitude=31.2, zoom=5.1, pitch=45, bearing=-4),
                        tooltip={"html": "<b>{buyer_region}{officer}</b><br/>{linked_lots} {ratio_s}<br/>{from} {to}",
                                 "style": {"backgroundColor": PAGE, "color": INK, "fontSize": "12px"}})
        st.pydeck_chart(deck, height=560)
        st.caption(t("Висота стовпця: лоти, де змагалися пов'язані учасники. Колір: частка регіону відносно його звичайної частки "
                     "(червоний = більше норми, синій = менше). Дуги: постачальники, що «пішли» за посадовцем до нового замовника "
                     "(той самий ПІБ і телефон).",
                     "Column height: lots contested by linked bidders. Color: the region's share against its normal share "
                     "(red = over, blue = under). Arcs: suppliers that followed an officer to a new buyer (same name and phone)."))
    with right:
        st.markdown(f"#### {t('Регіони понад норму', 'Regions above their weight')}")
        top = r.sort_values("ratio", ascending=True).tail(12)
        bar = go.Figure(go.Bar(x=top["ratio"], y=top["buyer_region"], orientation="h",
                               marker=dict(color=[f"rgb{tuple(c[:3])}" for c in top["color"]], line=dict(color=SURF, width=2)),
                               text=top["ratio"].map(lambda v: f"{v:.1f}x"), textposition="outside", textfont=dict(color=INK2),
                               hovertemplate="%{y}: %{x:.2f}x<extra></extra>"))
        bar.add_vline(x=1, line=dict(color=MUTED, dash="dot"))
        st.plotly_chart(fig_base(bar, 330).update_layout(showlegend=False), use_container_width=True,
                        config={"displayModeBar": False})
        st.markdown(f"#### {t('Що виграє: ціна чи знайомство?', 'What wins: price or familiarity?')}")
        cells = pd.read_csv(GOLD / "buyer_favouritism_cells.csv", dtype={"known": str})
        hm = go.Figure()
        order = ["0", "1-2", "3-9", "10+"]
        z, txt = [], []
        for per in ("prewar", "war"):
            for low in (1, 0):
                g = cells[(cells["period"] == per) & (cells["lowest"] == low)].groupby("known")[["bids", "wins"]].sum()
                row = [(g.loc[k, "wins"] / g.loc[k, "bids"]) if k in g.index else np.nan for k in order]
                z.append(row)
                txt.append([f"{v:.0%}" for v in row])
        ylab = [t("до війни · найдешевший", "pre-war · cheapest"), t("до війни · не найдешевший", "pre-war · not cheapest"),
                t("війна · найдешевший", "war · cheapest"), t("війна · не найдешевший", "war · not cheapest")]
        hm.add_trace(go.Heatmap(z=z, x=[t("новачок", "newcomer"), "1-2", "3-9", "10+"], y=ylab, colorscale=[[i / 6, c] for i, c in enumerate(SEQ[::-1])], zmin=0, zmax=1,
                                xgap=2, ygap=2, colorbar=dict(title=t("виграш", "win rate"), tickformat=".0%"),
                                hovertemplate="%{y}, %{x}: %{z:.1%}<extra></extra>"))
        xl = [t("новачок", "newcomer"), "1-2", "3-9", "10+"]
        for i_, row in enumerate(z):
            for j_, v in enumerate(row):
                if not np.isnan(v):
                    hm.add_annotation(x=xl[j_], y=ylab[i_], text=f"{v:.0%}", showarrow=False,
                                      font=dict(color=PAGE if v > .55 else INK, size=13))
        hm.update_xaxes(title=t("попередні перемоги в цього замовника", "earlier wins from this buyer"))
        st.plotly_chart(fig_base(hm, 300), use_container_width=True, config={"displayModeBar": False})
        why(t("Найдешевший новачок програє приблизно кожен третій раз; найдешевший знайомий: лише 5-7%.",
              "The cheapest newcomer loses about one time in three; the cheapest familiar firm only 5-7%."))

    st.markdown(f"#### {t('Воєнні галузі: де зосереджені сигнали', 'War-critical industries: where the signals concentrate')}")
    ci = pd.read_csv(GOLD / "critical_industries.csv")
    CAT_UK = {"clothing, kit and supplies": "одяг, спорядження, приладдя", "food and agriculture": "продукти, агро",
              "medical": "медицина", "defence and security": "оборона і безпека", "fuel and energy": "пальне, енергія",
              "construction and fortification": "будівництво, фортифікації", "vehicles, repair and transport": "транспорт, ремонт",
              "communications and IT": "зв'язок, ІТ", "other": "інше"}
    ci["vis"] = ci["lots"] - ci["masked"]
    ci["linked_k"] = 1000 * ci["linked"] / ci["vis"].clip(lower=1)
    ci = ci[ci["cat"] != "other"]
    order_c = ci[ci["period"] == "war"].sort_values("linked_k")["cat"].tolist()
    figc = go.Figure()
    for per, col, lab in (("prewar", MUTED, t("до війни", "pre-war")), ("war", S2, t("війна", "wartime"))):
        g = ci[ci["period"] == per].set_index("cat").reindex(order_c)
        figc.add_trace(go.Bar(y=[t(CAT_UK.get(c, c), IND_EN.get(c, c)) for c in order_c], x=g["linked_k"], orientation="h", name=lab,
                              marker=dict(color=col, line=dict(color=SURF, width=2)),
                              hovertemplate="%{y}: %{x:.1f} " + t("на 1000 лотів", "per 1,000 lots") + "<extra></extra>"))
    figc.update_xaxes(title=t("лоти, де змагалися пов'язані учасники, на 1000 лотів", "lots contested by linked bidders, per 1,000 lots"))
    st.plotly_chart(fig_base(figc, 380).update_layout(barmode="group", legend=dict(orientation="h", y=1.08)),
                    use_container_width=True, config={"displayModeBar": False})
    why(t("У війну пов'язані учасники зосереджені в постачанні для армії: одяг і спорядження (3,4x норми) та продукти (2,2x). "
          "Санкціоновані фірми найчастіше виграють у межах заборони в обороні (2,6x). Результати стосуються лише "
          "оприлюдненого: секретні оборонні закупівлі воєнного часу в Prozorro не публікуються.",
          "In wartime, linked bidders concentrate in army supply: clothing and kit (3.4x normal) and food (2.2x). "
          "Sanctioned firms win inside their ban most often in defense (2.6x). Results cover only what is published: "
          "secret wartime defense purchases do not appear in Prozorro."))

# ================================================================ 1 linked bidders
with tabs[1]:
    st.markdown(f"### {t('Автоматична перевірка: спільний власник, телефон або e-mail на одному лоті', 'Automatic review: shared owner, phone or email on one lot')}")
    why(t("Пари зі спільним телефоном/e-mail, що зустрілися на 3+ лотах: обидві фірми покарані АМКУ у 20,4% випадків проти 1,1%. "
          "Контакти, якими користуються понад 5 учасників (тендерні агенти, бухгалтери), не враховуються.",
          "Pairs sharing a phone/email that met on 3+ lots: both firms sanctioned by AMCU in 20.4% of cases vs 1.1%. "
          "Contacts used by more than 5 bidders (tender agents, accountants) are ignored."))
    days = st.select_slider(t("Період", "Window"), options=[30, 60, 90, 180, 365, 730], value=180,
                            format_func=lambda d: t(f"останні {d} днів", f"last {d} days"))
    ind = st.selectbox(t("Галузь", "Industry"), ["all"] + list(IND_SQL),
                       format_func=lambda k: t("усі галузі", "all industries") if k == "all" else t(IND_UK[k], IND_EN.get(k, k)))
    ind_where = "" if ind == "all" else f" AND {IND_SQL[ind]}"
    q = f"""
    WITH l AS (SELECT * FROM {LB} WHERE event_date >= DATEADD('day', -{days}, '{ANCHOR}'::DATE){ind_where}),
    svc_p AS (SELECT phone9 FROM {CON} WHERE phone9 IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > 5),
    svc_e AS (SELECT email FROM {CON} WHERE email IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > 5),
    c AS (SELECT c.tid, c.edrpou, IFF(p.phone9 IS NULL, c.phone9, NULL) AS phone9, IFF(e.email IS NULL, c.email, NULL) AS email
          FROM {CON} c LEFT JOIN svc_p p ON p.phone9 = c.phone9 LEFT JOIN svc_e e ON e.email = c.email
          WHERE c.tid IN (SELECT tid FROM l)),
    o AS (SELECT DISTINCT edrpou, {PKEY} AS k FROM {OWN} WHERE edrpou IN (SELECT edrpou FROM l)),
    common AS (SELECT {PKEY} AS k FROM {OWN} GROUP BY 1 HAVING COUNT(DISTINCT edrpou) > 10),
    p AS (SELECT a.tid, a.lot_id, a.event_date::DATE AS date, a.buyer_name, a.buyer_region, a.winner, a.award_amount,
                 a.edrpou AS code_a, a.bidder_name AS name_a, b.edrpou AS code_b, b.bidder_name AS name_b,
                 COALESCE(ca.phone9 = cb.phone9, FALSE) AS same_phone, COALESCE(ca.email = cb.email, FALSE) AS same_email
          FROM l a JOIN l b ON b.tid = a.tid AND b.lot_id = a.lot_id AND a.edrpou < b.edrpou
          LEFT JOIN c ca ON ca.tid = a.tid AND ca.edrpou = a.edrpou LEFT JOIN c cb ON cb.tid = b.tid AND cb.edrpou = b.edrpou),
    so AS (SELECT DISTINCT oa.edrpou AS code_a, ob.edrpou AS code_b FROM o oa JOIN o ob ON ob.k = oa.k AND oa.edrpou < ob.edrpou
           WHERE LENGTH(oa.k) > 12 AND oa.k NOT IN (SELECT k FROM common))
    SELECT p.*, (so.code_a IS NOT NULL) AS shared_owner,
           (fa.edrpou IS NOT NULL) AS amcu_a, (fb.edrpou IS NOT NULL) AS amcu_b
    FROM p LEFT JOIN so ON so.code_a = p.code_a AND so.code_b = p.code_b
    LEFT JOIN {AMCU_F} fa ON fa.edrpou = p.code_a LEFT JOIN {AMCU_F} fb ON fb.edrpou = p.code_b
    WHERE p.same_phone OR p.same_email OR so.code_a IS NOT NULL
    ORDER BY p.date DESC LIMIT 3000"""
    with st.spinner(t("Перевіряємо кожну пару учасників...", "Checking every pair of bidders...")):
        df = sql(q)
    if EN_DATA and len(df):
        df = df.copy()
        for col in ("buyer_name", "name_a", "name_b"):
            df[col] = en_names(df[col])
        df["buyer_region"] = [en_region(x) for x in df["buyer_region"]]
    a, b, c_, d_ = st.columns(4)
    kpi(a, f"{df[['tid', 'lot_id']].drop_duplicates().shape[0]:,}" if len(df) else "0", t("лотів на перевірку", "lots to review"))
    kpi(b, f"{int(df['shared_owner'].sum()) if len(df) else 0:,}", t("спільний власник", "shared owner"))
    kpi(c_, f"{int((df['same_phone'] | df['same_email']).sum()) if len(df) else 0:,}", t("спільний телефон/e-mail", "shared phone/email"))
    kpi(d_, f"{int((df['amcu_a'] & df['amcu_b']).sum()) if len(df) else 0:,}", t("обидва з рішенням АМКУ", "both with an AMCU decision"))
    if len(df):
        df["why"] = np.select([df["shared_owner"], df["same_phone"], df["same_email"]], ["owner", "phone", "email"], "")
        fp = df.drop_duplicates(["code_a", "code_b"])
        nodes = pd.concat([fp[["code_a", "name_a", "amcu_a"]].set_axis(["id", "label", "amcu"], axis=1),
                           fp[["code_b", "name_b", "amcu_b"]].set_axis(["id", "label", "amcu"], axis=1)]).drop_duplicates("id")
        nodes["person"] = nodes["id"].str.len() == 10
        nodes["label"] = nodes["label"].astype(str) + " · " + nodes["id"]
        edges = fp.rename(columns={"code_a": "a", "code_b": "b", "why": "kind"})[["a", "b", "kind"]]
        st.markdown(f"#### {t('Кластери пов’язаних учасників (3+ учасники)', 'Clusters of linked bidders (3 or more)')}")
        st.plotly_chart(network(nodes, edges, {"owner": (t("спільний власник", "shared owner"), S1),
                                               "phone": (t("спільний телефон", "shared phone"), S2),
                                               "email": (t("спільний e-mail", "shared email"), S3)}, 620, min_comp=3),
                        use_container_width=True)
        df["prozorro"] = API + df["tid"]
        st.markdown(f"#### {t('Черга перевірки', 'Review queue')}")
        st.dataframe(df[["date", "buyer_name", "buyer_region", "name_a", "code_a", "name_b", "code_b", "why", "winner",
                         "award_amount", "amcu_a", "amcu_b", "prozorro"]], use_container_width=True, hide_index=True,
                     column_config={"prozorro": st.column_config.LinkColumn("Prozorro", display_text="↗"),
                                    "award_amount": st.column_config.NumberColumn(format="%.0f ₴")})
        st.download_button("⬇ CSV", df.to_csv(index=False).encode("utf-8"), "review_queue.csv")

# ================================================================ 2 AMCU
with tabs[2]:
    st.markdown(f"### {t('Повна історія АМКУ для кожного учасника (ст. 17)', 'Full AMCU history for every bidder (Article 17)')}")
    why(t("221 санкціонована фірма виграла 1 700 лотів упродовж трьох років після власного рішення АМКУ. Це список для перевірки "
          "(фірма могла довести «самоочищення»), а не перелік порушень.",
          "221 sanctioned firms won 1,700 lots within three years of their own AMCU decision. A list to check (a firm may "
          "have shown it 'self-cleaned'), not a list of breaches."))
    txt = st.text_area(t("Коди ЄДРПОУ / РНОКПП учасників", "Bidder EDRPOU / RNOKPP codes"), "",
                       placeholder=t("вставте коди учасників тендеру", "paste the tender's bidder codes"))
    cs = codes(txt)
    if not cs:
        top = sql(f"""SELECT l.edrpou, ANY_VALUE(l.bidder_name) AS name, COUNT(*) AS wins
                      FROM {LB} l JOIN {AMCU} d ON d.code = l.edrpou
                      WHERE l.winner = l.edrpou AND l.event_date BETWEEN d.decision_date AND DATEADD('year', 3, d.decision_date)
                      GROUP BY 1 ORDER BY 3 DESC LIMIT 8""")
        cs = list(top["edrpou"]) or ["00000000"]
        st.caption(t("Приклад: фірми з найбільшою кількістю перемог у межах свого трирічного строку.",
                     "Example: firms with the most wins inside their own three-year window."))
    vals = ", ".join(f"'{c}'" for c in cs)
    dd = sql(f"""SELECT code AS edrpou, ANY_VALUE(firm_name) AS firm, decision_number, decision_date::DATE AS decision_date,
                        DATEADD('year', 3, decision_date)::DATE AS until, ANY_VALUE(court_outcome) AS court
                 FROM {AMCU} WHERE code IN ({vals}) GROUP BY 1, 3, 4, 5 ORDER BY 4""")
    ww = sql(f"""SELECT edrpou, event_date::DATE AS date, award_amount, buyer_name FROM {LB}
                 WHERE winner = edrpou AND edrpou IN ({vals}) AND event_date >= '2018-01-01'""")
    if EN_DATA:
        dd = dd.assign(firm=en_names(dd["firm"])) if len(dd) else dd
        ww = ww.assign(buyer_name=en_names(ww["buyer_name"])) if len(ww) else ww
    if len(dd):
        names = dd.groupby("edrpou")["firm"].first()
        fig = go.Figure()
        for i, (code, g) in enumerate(dd.groupby("edrpou")):
            lab = f"{str(names.get(code, ''))[:38]} · {code}"
            for _, x in g.iterrows():
                fig.add_trace(go.Scatter(x=[x["decision_date"], x["until"]], y=[lab, lab], mode="lines",
                                         line=dict(color="rgba(208,59,59,.55)", width=14), showlegend=False,
                                         hovertemplate=f"{t('рішення', 'decision')} {x['decision_number']}<br>"
                                                       f"{x['decision_date']} → {x['until']}<extra></extra>"))
            w = ww[ww["edrpou"] == code]
            if len(w):
                inside = w["date"].apply(lambda d_: any((g["decision_date"] <= d_) & (d_ <= g["until"])))
                fig.add_trace(go.Scatter(x=w["date"], y=[lab] * len(w), mode="markers", showlegend=False,
                                         marker=dict(size=8, color=np.where(inside, WARN, S1), line=dict(color=SURF, width=1)),
                                         text=w["buyer_name"], customdata=w["award_amount"],
                                         hovertemplate="%{x}<br>%{text}<br>%{customdata:,.0f} ₴<extra></extra>"))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color="rgba(208,59,59,.55)", width=10),
                                 name=t("трирічний строк після рішення АМКУ", "three-year window after an AMCU decision")))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color=WARN, size=9),
                                 name=t("перемога в межах строку", "win inside the window")))
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color=S1, size=9),
                                 name=t("інша перемога", "other win")))
        fig.add_vline(x=pd.Timestamp(ANCHOR).timestamp() * 1000, line=dict(color=MUTED, dash="dot"))
        fig_base(fig, 120 + 46 * dd["edrpou"].nunique()).update_layout(legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig, use_container_width=True)
        inside_now = dd[pd.to_datetime(dd["until"]) >= pd.Timestamp(ANCHOR)]
        st.markdown("".join(f'<span class="badge crit">⚠ {html.escape(str(x["firm"])[:40])} · {t("до", "until")} {x["until"]}</span>'
                            for _, x in inside_now.iterrows()), unsafe_allow_html=True)
        with st.expander(t("Таблиця рішень", "Decisions table")):
            st.dataframe(dd, hide_index=True, use_container_width=True)
    else:
        st.success(t("✓ Рішень АМКУ щодо цих кодів не знайдено.", "✓ No AMCU decisions for these codes."))

    if codes(txt):
        st.markdown(f"#### {t('Люди та контакти за учасниками', 'The people and contacts behind the bidders')}")
        vals2 = ", ".join(f"'{c}'" for c in codes(txt))
        with st.spinner(t("Перевіряємо засновників, керівників і контакти...", "Checking founders, directors and contacts...")):
            ppl = sql(f"""
            WITH allown AS (SELECT DISTINCT edrpou, {PKEY} AS k FROM {OWN}),
            ok AS (SELECT k FROM allown WHERE LENGTH(k) > 12 GROUP BY k HAVING COUNT(DISTINCT edrpou) <= 25),
            byown AS (SELECT DISTINCT m.edrpou AS bidder, o.edrpou AS linked, 'founder/director' AS via
                      FROM allown m JOIN allown o ON o.k = m.k AND o.edrpou <> m.edrpou
                      WHERE m.edrpou IN ({vals2}) AND m.k IN (SELECT k FROM ok)),
            cv AS (SELECT DISTINCT edrpou, phone9 AS v FROM {CON} WHERE phone9 IS NOT NULL
                   UNION SELECT DISTINCT edrpou, email FROM {CON} WHERE email IS NOT NULL),
            cvok AS (SELECT v FROM cv GROUP BY 1 HAVING COUNT(DISTINCT edrpou) BETWEEN 2 AND 5),
            bycon AS (SELECT DISTINCT a.edrpou AS bidder, b.edrpou AS linked, 'phone/email' AS via
                      FROM cv a JOIN cv b ON b.v = a.v AND b.edrpou <> a.edrpou
                      WHERE a.edrpou IN ({vals2}) AND a.v IN (SELECT v FROM cvok)),
            bypair AS (SELECT firm_a AS bidder, firm_b AS linked, 'shared-owner pair' AS via FROM {PAIRS} WHERE firm_a IN ({vals2})
                       UNION ALL SELECT firm_b, firm_a, 'shared-owner pair' FROM {PAIRS} WHERE firm_b IN ({vals2})),
            k AS (SELECT * FROM byown UNION ALL SELECT * FROM bycon UNION ALL SELECT * FROM bypair)
            SELECT k.bidder, k.linked, ANY_VALUE(e.name) AS linked_name, LISTAGG(DISTINCT k.via, ', ') AS via,
                   MAX(d.decision_date)::DATE AS last_decision, DATEADD('year', 3, MAX(d.decision_date))::DATE AS until
            FROM k JOIN {AMCU} d ON d.code = k.linked LEFT JOIN {ENT} e ON e.edrpou = k.linked
            GROUP BY 1, 2 ORDER BY last_decision DESC""")
        if len(ppl):
            ppl["inside_window"] = pd.to_datetime(ppl["until"]) >= pd.Timestamp(ANCHOR)
            if EN_DATA:
                ppl = ppl.assign(linked_name=en_names(ppl["linked_name"]))
            n_in = int(ppl.loc[ppl["inside_window"], "bidder"].nunique())
            st.markdown(f'<span class="badge crit">⚠ ' + t(f"{ppl['bidder'].nunique()} учасник(и) пов'язані з покараними фірмами; "
                        f"{n_in} — з фірмою, що ще в межах заборони", f"{ppl['bidder'].nunique()} bidder(s) linked to sanctioned firms; "
                        f"{n_in} to a firm still inside its ban") + '</span>', unsafe_allow_html=True)
            st.dataframe(ppl, use_container_width=True, hide_index=True)
        else:
            st.success(t("✓ Жодного зв'язку з покараними фірмами через засновників, керівників чи контакти.",
                         "✓ No link to a sanctioned firm through founders, directors or contacts."))
        st.caption(t("Як радить C19 E: перевірка за ст. 17 має охоплювати людей і контакти, а не лише код. Зв'язок не є доказом.",
                     "As C19 E recommends: the Article 17 check should cover people and contacts, not only the code. "
                     "A link is not proof."))

    st.markdown("---")
    st.markdown(f"#### {t('Чи працюють санкції?', 'Do sanctions work?')}")
    se = pd.read_csv(GOLD / "sanction_effect_cells.csv")
    order_s = ["never sanctioned", "before its decision", "within 3 years after", "over 3 years after"]
    lab_s = {"never sanctioned": t("ніколи не покарана", "never sanctioned"),
             "before its decision": t("до рішення АМКУ", "before its decision"),
             "within 3 years after": t("до 3 років після рішення", "within 3 years after"),
             "over 3 years after": t("понад 3 роки після", "over 3 years after")}
    g = se[se["lowest"] == 1].groupby("status")[["bids", "wins"]].sum().reindex(order_s)
    figs = go.Figure(go.Bar(x=[lab_s[s] for s in order_s], y=g["wins"] / g["bids"],
                            marker=dict(color=[MUTED, MUTED, CRIT, MUTED], line=dict(color=SURF, width=2)),
                            text=[f"{v:.0%}" for v in g["wins"] / g["bids"]], textposition="outside", textfont=dict(color=INK2),
                            hovertemplate="%{x}: %{y:.1%}<extra></extra>"))
    figs.update_yaxes(tickformat=".0%", range=[0, 1], title=t("виграш, коли пропозиція найдешевша", "win rate when the cheapest bid"))
    sl, sr = st.columns([3, 2])
    sl.plotly_chart(fig_base(figs, 320).update_layout(showlegend=False), use_container_width=True, config={"displayModeBar": False})
    with sr:
        kpi(st, "0.76", t("шанси виграти в межах заборони", "odds of winning inside the ban"),
            t("проти схожої непокараної фірми", "vs a similar unsanctioned firm"))
        kpi(st, "−94%", t("перемог через рік після рішення", "wins in the year after the decision"),
            t("797 фірм; 29% ще подають заявки", "797 firms; 29% still bid"))
        kpi(st, "2.6x", t("перемоги в межах заборони в обороні", "wins inside the ban in defense"),
            t("порівняно з усіма галузями", "vs all industries"))

    st.markdown(f"#### {t('Чи повертаються під новим кодом?', 'Do they come back under a new code?')}")
    sc_path = GOLD / "successor_comparison.csv"
    if sc_path.exists():
        sc = pd.read_csv(sc_path)
        size_lab = {"smallest": t("найменші", "smallest"), "small": t("малі", "small"),
                    "large": t("великі", "large"), "largest": t("найбільші", "largest")}
        figu = go.Figure()
        for grp, col, lab in (("never sanctioned", MUTED, t("ніколи не покарані", "never sanctioned")),
                              ("sanctioned at exit", CRIT, t("покарані", "sanctioned"))):
            g = sc[sc["grp"] == grp].set_index("size").reindex(list(size_lab))
            figu.add_trace(go.Bar(x=[size_lab[s] for s in size_lab], y=g["with_successor"], name=lab,
                                  marker=dict(color=col, line=dict(color=SURF, width=2)), customdata=g["firms"],
                                  text=[f"{v:.0%}" for v in g["with_successor"]], textposition="outside",
                                  textfont=dict(color=INK2),
                                  hovertemplate="%{x}: %{y:.1%} (%{customdata:,} " + t("фірм", "firms") + ")<extra></extra>"))
        figu.update_yaxes(tickformat=".0%", range=[0, .3],
                          title=t("фірм, що припинили участь, мають наступника", "firms that stopped bidding with a successor"))
        figu.update_xaxes(title=t("розмір фірми (перемоги за останній рік)", "firm size (wins in its last year)"))
        ul, ur = st.columns([3, 2])
        ul.plotly_chart(fig_base(figu, 330).update_layout(barmode="group", legend=dict(orientation="h", y=1.1)),
                        use_container_width=True, config={"displayModeBar": False})
        with ur:
            kpi(st, "2.4x", t("наступник у покараних фірм частіше", "more often a successor for sanctioned firms"),
                t("19,3% проти 8,2%; 19,3% проти 9,0% за розміром", "19.3% vs 8.2%; 19.3% vs 9.0% at equal size"))
            kpi(st, "14%", t("покараних фірм мають наступника", "of sanctioned firms have a successor"),
                t("той самий засновник, телефон або назва", "same founder, phone or name"))
            kpi(st, "23.5%", t("перемог повернуто з наступниками", "of wins recovered with successors"),
                t("проти 5,6% власними силами", "vs 5.6% on their own"))
        why(t("Наступник: нова в Prozorro фірма, пов'язана з покараною тим самим засновником чи керівником, телефоном/e-mail "
              "або назвою. Це узгоджується з обходом заборони, але не доводить його. Тому перевірка за ст. 17 має "
              "охоплювати засновників, керівників і контакти, а не лише код. Це нижня межа: номінальні власники невидимі.",
              "A successor: a firm new to Prozorro linked to the sanctioned one by the same founder or director, phone or "
              "email, or name. Consistent with evading the ban, not proof of it. So the Article 17 check should cover "
              "founders, directors and contacts, not only the code. A floor: nominee owners are invisible."))
        sfl = successors()
        if len(sfl):
            sfl = sfl[sfl["successors"].fillna("").str.strip().ne("") & sfl["successors"].ne("nan")]
            with st.expander(t(f"Список: {len(sfl)} покараних фірм і їхні наступники", f"The list: {len(sfl)} sanctioned firms and their successors")):
                q2 = st.text_input(t("Пошук (назва або код)", "Search (name or code)"), key="succ_q")
                view = sfl[["edrpou", "name", "anchor", "wins_before", "wins_after", "n_succ", "successors",
                            "succ_wins_after", "succ_wins_old_buyers", "by_owner", "by_contact", "by_name"]].copy()
                if EN_DATA:
                    view["name"] = en_names(view["name"])
                if q2:
                    view = view[view.astype(str).apply(lambda r: r.str.contains(q2, case=False)).any(axis=1)]
                st.dataframe(view, use_container_width=True, hide_index=True)
                st.download_button("⬇ CSV", view.to_csv(index=False).encode("utf-8"), "successor_firms.csv")

# ================================================================ 3 quiet markets
with tabs[3]:
    st.markdown(f"### {t('Тихі ринки: інсценована конкуренція без жодної скарги', 'Quiet markets: staged competition nobody complains about')}")
    why(t("У фіктивній конкуренції переможений належить тому самому власнику, тож скаржитися нікому. Правило, а не модель на "
          "минулих справах: не повторює упередженості скарг. Перевіряйте разом із випадковою вибіркою.",
          "In staged competition the loser belongs to the same owner, so nobody complains. A rule, not a model trained on past "
          "cases, so it does not repeat complaint bias. Investigate alongside a random sample."))
    mn = st.slider(t("Мінімум спільних лотів", "Minimum shared lots"), 3, 30, 5)
    qm = sql(f"""SELECT c.firm_a, ea.name AS name_a, c.firm_b, eb.name AS name_b, c.n_shared, c.share_just_two, c.asymmetry,
                        c.wins_a, c.wins_b, (sp.firm_a IS NOT NULL) AS shared_owner,
                        (fa.edrpou IS NOT NULL AND fb.edrpou IS NOT NULL) AS both_amcu
                 FROM {DEV}.MC_COVER_BIDDING_V20261029 c
                 LEFT JOIN {ENT} ea ON ea.edrpou = c.firm_a LEFT JOIN {ENT} eb ON eb.edrpou = c.firm_b
                 LEFT JOIN {PAIRS} sp ON (sp.firm_a = c.firm_a AND sp.firm_b = c.firm_b) OR (sp.firm_a = c.firm_b AND sp.firm_b = c.firm_a)
                 LEFT JOIN {AMCU_F} fa ON fa.edrpou = c.firm_a LEFT JOIN {AMCU_F} fb ON fb.edrpou = c.firm_b
                 WHERE c.n_shared >= {mn} ORDER BY c.n_shared DESC LIMIT 6000""")
    lk = pd.read_csv(GOLD / "sole_trader_links.csv", dtype=str)
    lset = set(zip(lk["ea"], lk["eb"])) | set(zip(lk["eb"], lk["ea"]))
    qm["shared_contact"] = [(x, y) in lset for x, y in zip(qm["firm_a"], qm["firm_b"])]
    for col in ("share_just_two", "asymmetry", "n_shared"):
        qm[col] = pd.to_numeric(qm[col])
    qm["group"] = np.select([qm["shared_owner"], qm["shared_contact"]],
                            [t("спільний власник", "shared owner"), t("спільний телефон/e-mail", "shared phone/email")],
                            t("без відомого зв'язку", "no known tie"))
    fig = go.Figure()
    fig.add_shape(type="rect", x0=.6, x1=1.02, y0=.8, y1=1.02, fillcolor="rgba(208,59,59,.08)", line=dict(color=CRIT, dash="dot"))
    fig.add_annotation(x=.81, y=1.045, text=t("зона інсценованої конкуренції", "staged-competition zone"),
                       showarrow=False, font=dict(color="#f3b0b0", size=12))
    bg = qm[qm["group"] == t("без відомого зв'язку", "no known tie")]
    fig.add_trace(go.Histogram2dContour(
        x=bg["share_just_two"], y=bg["asymmetry"], ncontours=14, showscale=False, hoverinfo="skip",
        colorscale=[[0, "rgba(26,26,25,0)"], [.25, "rgba(195,194,183,.07)"], [1, "rgba(195,194,183,.42)"]],
        contours=dict(coloring="fill", showlines=False), name=t("усі інші пари (щільність)", "all other pairs (density)"),
        showlegend=True))
    tied = sql(f"""WITH k AS (SELECT column1 AS a, column2 AS b, 'contact' AS why FROM VALUES {linked_pairs_values().replace(", 'contact')", ")")}
                   UNION SELECT column2, column1, 'contact' FROM VALUES {linked_pairs_values().replace(", 'contact')", ")")}
                   UNION SELECT firm_a, firm_b, 'owner' FROM {PAIRS} UNION SELECT firm_b, firm_a, 'owner' FROM {PAIRS})
                   SELECT c.firm_a, ea.name AS name_a, c.firm_b, eb.name AS name_b, c.n_shared, c.share_just_two,
                          c.asymmetry, MAX(IFF(k.why = 'owner', 1, 0)) AS owner,
                          MAX(IFF(fa.edrpou IS NOT NULL AND fb.edrpou IS NOT NULL, 1, 0)) AS both_amcu
                   FROM {DEV}.MC_COVER_BIDDING_V20261029 c JOIN k ON k.a = c.firm_a AND k.b = c.firm_b
                   LEFT JOIN {ENT} ea ON ea.edrpou = c.firm_a LEFT JOIN {ENT} eb ON eb.edrpou = c.firm_b
                   LEFT JOIN {AMCU_F} fa ON fa.edrpou = c.firm_a LEFT JOIN {AMCU_F} fb ON fb.edrpou = c.firm_b
                   WHERE c.n_shared >= {mn} GROUP BY 1, 2, 3, 4, 5, 6, 7""")
    for col in ("share_just_two", "asymmetry", "n_shared", "owner", "both_amcu"):
        tied[col] = pd.to_numeric(tied[col])
    if EN_DATA and len(tied):
        tied = tied.assign(name_a=en_names(tied["name_a"]), name_b=en_names(tied["name_b"]))
    for own_, col, lab in ((0, S2, t("спільний телефон/e-mail", "shared phone/email")), (1, S1, t("спільний власник", "shared owner"))):
        g = tied[tied["owner"] == own_]
        fig.add_trace(go.Scatter(
            x=g["share_just_two"], y=g["asymmetry"], mode="markers", name=f"{lab} ({len(g)})",
            marker=dict(size=np.clip(np.sqrt(g["n_shared"]) * 3, 8, 30), color=col, opacity=.92,
                        line=dict(color=np.where(g["both_amcu"] == 1, CRIT, SURF), width=np.where(g["both_amcu"] == 1, 3, 1.2))),
            text=g["name_a"].astype(str) + " ↔ " + g["name_b"].astype(str), customdata=g["n_shared"],
            hovertemplate="%{text}<br>" + t("спільних лотів", "shared lots") + ": %{customdata}<br>"
                          + t("лише вдвох", "only the two") + ": %{x:.0%} · " + t("асиметрія", "asymmetry") + ": %{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=t("обидві з рішенням АМКУ", "both with AMCU decision"),
                             marker=dict(size=11, color=SURF, line=dict(color=CRIT, width=2.5))))
    fig.update_xaxes(title=t("частка спільних лотів, де були лише вони двоє", "share of shared lots with only these two bidders"), tickformat=".0%")
    fig.update_yaxes(title=t("наскільки один завжди виграє", "how much one side always wins"))
    st.plotly_chart(fig_base(fig, 560).update_layout(legend=dict(orientation="h", y=-.15)), use_container_width=True)
    zone = tied[(tied["share_just_two"] >= .6) & (tied["asymmetry"] >= .8)].sort_values(["owner", "n_shared"], ascending=False)
    a, b, c_ = st.columns(3)
    inzone_all = qm[(qm["share_just_two"] >= .6) & (qm["asymmetry"] >= .8)]
    kpi(a, f"{len(zone):,}", t("пов'язаних пар у зоні", "tied pairs in the zone"), t("пріоритет для перевірки", "priority for review"))
    kpi(b, f"{zone['both_amcu'].mean():.0%}" if len(zone) else "–", t("з них обидві вже покарані АМКУ", "of them both already sanctioned"))
    kpi(c_, f"{inzone_all['both_amcu'].mean():.0%}" if len(inzone_all) else "–", t("серед решти пар у зоні", "among other pairs in the zone"))
    zone = zone.assign(tier=np.where(zone["n_shared"] >= 10, t("перевірити першими", "investigate first"),
                                     t("перевірити", "investigate")))
    st.dataframe(zone, use_container_width=True, hide_index=True)
    st.download_button("⬇ CSV", zone.to_csv(index=False).encode("utf-8"), "quiet_markets.csv")
    st.markdown(f"#### {t('Де провести межу: перевірені правила', 'Where to draw the line: calibrated rules')}")
    a3, b3, c3 = st.columns(3)
    kpi(a3, "10.3x", t("ПЕРЕВІРИТИ ПЕРШИМИ", "INVESTIGATE FIRST"),
        t("10+ спільних лотів і спільний власник, телефон або e-mail: 105 пар, 12,4% обидві покарані",
          "10+ shared lots and a shared owner, phone or email: 105 pairs, 12.4% both sanctioned"))
    kpi(b3, "8.6x", t("ПЕРЕВІРИТИ", "INVESTIGATE"),
        t("будь-який такий зв'язок: 492 пари, 10,4%", "any such tie: 492 pairs, 10.4%"))
    kpi(c3, "2.5x", t("СТЕЖИТИ", "WATCH"),
        t("10+ лотів і вдвох на 40%+ із них: 5 706 пар", "10+ lots, alone together on 40%+ of them: 5,706 pairs"))
    why(t("Форма точки сама по собі слабка: часті зустрічі, лише вдвох чи однобокі перемоги дають щонайбільше 1,7x. "
          "Сигнал дає зв'язок. Тож правило не «будь-яка велика точка», а «будь-яка точка зі зв'язком, і спершу великі».",
          "The shape of a dot alone is weak: meeting often, being alone together or lopsided wins give at most 1.7x. "
          "The tie is the signal. So the rule is not 'any big dot', but 'any dot with a tie, and the big ones first'."))

# ================================================================ 4 DASU codes
with tabs[4]:
    st.markdown(f"### {t('Помічник кодування висновків ДАСУ', 'A coding assistant for DASU conclusions')}")

    @st.cache_data(show_spinner=False)
    def coding_series() -> pd.DataFrame:
        a_ = pd.read_csv(SILVER / "train_redacted.csv", usecols=["conclusion_date"]).assign(coded=1)
        b_ = pd.read_csv(SILVER / "target_redacted.csv", usecols=["conclusion_date"]).assign(coded=0)
        s = pd.concat([a_, b_])
        s["q"] = pd.to_datetime(s["conclusion_date"], errors="coerce").dt.to_period("Q").dt.start_time
        return s.dropna().groupby("q")["coded"].agg(["mean", "size"]).reset_index()

    cs_ = coding_series()
    l_, r_ = st.columns([2, 3])
    with l_:
        fig = go.Figure(go.Scatter(x=cs_["q"], y=cs_["mean"], mode="lines+markers", line=dict(color=S1, width=2),
                                   marker=dict(size=8, color=S1, line=dict(color=SURF, width=2)),
                                   customdata=cs_["size"], hovertemplate="%{x|%Y Q%q}: %{y:.0%} "
                                   + t("закодовано", "coded") + " (%{customdata})<extra></extra>"))
        fig.update_yaxes(tickformat=".0%", range=[0, 1.05], title=t("висновків з кодом порушення", "conclusions with a violation code"))
        fig.add_annotation(x=cs_["q"].iloc[-1], y=cs_["mean"].iloc[-1], text=t("коди зникли", "codes vanish"),
                           showarrow=True, arrowcolor=CRIT, font=dict(color="#f3b0b0"), ax=-60, ay=-50)
        st.plotly_chart(fig_base(fig, 380).update_layout(showlegend=False), use_container_width=True, config={"displayModeBar": False})
        why(t("Наприкінці 2024 частка закодованих висновків впала з 81% до 3%, потім до нуля. Модель повертає код 87% із 10 736 "
              "незакодованих висновків (micro F1 0,836 на новіших документах).",
              "At the end of 2024 the share of coded conclusions fell from 81% to 3%, then to zero. The model restores a code to "
              "87% of the 10,736 uncoded conclusions (micro F1 0.836 on later documents)."))

    @st.cache_resource(show_spinner=False)
    def code_model():
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.multiclass import OneVsRestClassifier
        from sklearn.preprocessing import MultiLabelBinarizer
        tr = pd.read_csv(SILVER / "train_redacted.csv", usecols=["finding_redacted", "code_list"]).dropna()
        y = tr["code_list"].map(lambda s: [c for c in re.split(r"[;,|\s]+", str(s)) if c])
        mlb = MultiLabelBinarizer()
        Y = mlb.fit_transform(y)
        keep = Y.sum(0) >= 20
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=50000, sublinear_tf=True)
        X = vec.fit_transform(tr["finding_redacted"])
        clf = OneVsRestClassifier(LogisticRegression(solver="liblinear", class_weight="balanced")).fit(X, Y[:, keep])
        return vec, clf, mlb.classes_[keep]

    with r_:
        sample = ("Замовник не відхилив тендерну пропозицію учасника, яка не відповідала вимогам тендерної документації "
                  "щодо досвіду виконання аналогічного договору, та визначив його переможцем.")
        txt4 = st.text_area(t("Текст висновку", "Conclusion text"), sample, height=130)
        if txt4.strip():
            with st.spinner(t("Перше використання: модель навчається (≈40 с)...", "First use: training the model (≈40 s)...")):
                vec, clf, names = code_model()
            x = vec.transform([txt4])
            p = clf.predict_proba(x)[0]
            o = np.argsort(p)[::-1][:6]
            bar = go.Figure(go.Bar(x=p[o][::-1], y=list(names[o][::-1]), orientation="h",
                                   marker=dict(color=[S1 if i == 0 else "#256abf" for i in range(len(o))][::-1], line=dict(color=SURF, width=2)),
                                   text=[f"{v:.2f}" for v in p[o][::-1]], textposition="outside", textfont=dict(color=INK2),
                                   hovertemplate="%{y}: %{x:.2f}<extra></extra>"))
            bar.update_xaxes(range=[0, 1.12], title=t("відповідність тексту коду (не ймовірність корупції)", "text-to-code match (not a corruption probability)"))
            st.plotly_chart(fig_base(bar, 260).update_layout(showlegend=False, margin=dict(t=10)), use_container_width=True,
                            config={"displayModeBar": False})
            est = clf.estimators_[o[0]]
            coef = est.coef_[0]
            vocab = {i: w for w, i in vec.vocabulary_.items()}
            contrib = {vocab[i]: coef[i] * v for i, v in zip(x.indices, x.data) if " " not in vocab[i] and coef[i] > 0}
            hot = sorted(contrib, key=contrib.get, reverse=True)[:8]
            tiers = {w: ("k1" if r_i < 3 else "k2") for r_i, w in enumerate(hot)}
            out = re.sub(r"\w+", lambda m: f'<mark class="{tiers[m.group(0).lower()]}">{html.escape(m.group(0))}</mark>'
                         if m.group(0).lower() in tiers else html.escape(m.group(0)), txt4)
            st.markdown(f"**{t('Слова, що підказують', 'Words behind the suggestion')} `{names[o[0]]}`**", unsafe_allow_html=True)
            st.markdown(f'<div class="textbox">{out}</div>', unsafe_allow_html=True)
            if EN_DATA:
                tr_ = translator().text([txt4])
                st.markdown(f'<div class="textbox" style="margin-top:10px"><b>English</b> <span style="color:{MUTED}; font-size:.8rem">(machine translation)</span><br>{html.escape(tr_[txt4])}</div>', unsafe_allow_html=True)
            st.caption(t("Аудитор підтверджує код. Словник 2018 року не має кодів для 6 з 14 типів порушень, зокрема Ukraine Facility.",
                         "The auditor confirms the code. The 2018 dictionary has no code for 6 of 14 violation types, including the Ukraine Facility."))

    # ---------- batch coding: the backlog, or an uploaded file
    st.markdown("---")
    st.markdown(f"#### {t('Закодувати пакет висновків', 'Code a batch of conclusions')}")
    why(t("Без завантаження інструмент кодує всі висновки ДАСУ без коду порушення (після кінця 2024). Або завантажте CSV зі "
          "стовпцем тексту. Поріг 0,5, як у перевірці: точність 77,7%, повнота 86,5% на новіших висновках.",
          "With no upload, the tool codes every DASU conclusion that has no violation code (since the end of 2024). Or upload a CSV "
          "with a text column. Threshold 0.5, as tested: precision 77.7%, recall 86.5% on later conclusions."))
    up = st.file_uploader(t("CSV з текстами висновків", "CSV of conclusion texts"), type=["csv"])
    if up is not None:
        src = pd.read_csv(up)
        txt_col = st.selectbox(t("Стовпець з текстом", "Text column"), list(src.columns))
    else:
        src = pd.read_csv(SILVER / "target_redacted.csv",
                          usecols=["monitoring_id", "tender_id", "conclusion_date", "audit_office", "finding_redacted"])
        txt_col = "finding_redacted"
    st.caption(t(f"{len(src):,} висновків готові до кодування.", f"{len(src):,} conclusions ready to code."))
    if st.button(t("Закодувати", "Code them"), type="primary"):
        with st.spinner(t("Кодуємо...", "Coding...")):
            vec, clf, names = code_model()
            texts = src[txt_col].fillna("").astype(str)
            P = clf.predict_proba(vec.transform(texts))
        top = P.argmax(1)
        out = src.drop(columns=[txt_col]).copy()
        out["top_code"] = names[top]
        out["top_score"] = P.max(1).round(3)
        out["codes_at_0.5"] = [", ".join(names[np.where(r_ >= .5)[0]]) for r_ in P]
        out["text_start"] = texts.str[:160]
        n_any = int((P >= .5).any(1).sum())
        cnt = pd.Series([c for r_ in out["codes_at_0.5"] for c in r_.split(", ") if c]).value_counts().head(12)
        a, b = st.columns([2, 3])
        kpi(a, f"{n_any:,}<small> / {len(out):,}</small>", t("отримали хоча б один код", "got at least one code"),
            t("решта: жоден код не досяг 0,5", "the rest: no code reached 0.5"))
        if len(cnt):
            bar = go.Figure(go.Bar(x=cnt.values[::-1], y=list(cnt.index[::-1]), orientation="h",
                                   marker=dict(color=S1, line=dict(color=SURF, width=2)),
                                   hovertemplate="%{y}: %{x}<extra></extra>"))
            b.plotly_chart(fig_base(bar, 60 + 24 * len(cnt)).update_layout(showlegend=False, margin=dict(t=10)),
                           use_container_width=True, config={"displayModeBar": False})
        st.dataframe(out.head(500), hide_index=True, use_container_width=True)
        st.download_button(t("Завантажити всі коди (CSV)", "Download every code (CSV)"),
                           out.to_csv(index=False).encode("utf-8-sig"), "dasu_suggested_codes.csv", "text/csv")
        st.caption(t("Пропозиції для аудитора, не висновок. Оцінка = відповідність тексту коду, не ймовірність корупції.",
                     "Suggestions for an auditor, not findings. The score is a text-to-code match, not a corruption probability."))

# ================================================================ 5 registers
with tabs[5]:
    st.markdown(f"### {t('Одна особа, усі реєстри', 'One entity, every register')}")
    why(t("Реєстри поки не пов'язані кодами. Тут вони з'єднані: компанії, засновники, тендери, де особа була уповноваженою, "
          "рішення АМКУ та вироки, названі реєстром НАЗК.",
          "The registers are not yet connected by code. Here they are: companies, founders, tenders the person ran as an officer, "
          "AMCU decisions and convictions named by the NAZK register."))
    qtxt = st.text_input(t("ЄДРПОУ або повне ПІБ", "EDRPOU or full name"), placeholder="ЄДРПОУ / ПРІЗВИЩЕ ІМ'Я ПО БАТЬКОВІ")
    if qtxt.strip():
        cs = codes(qtxt)
        if cs:
            c = cs[0]
            ent = sql(f"SELECT name, reg_date::STRING AS reg_date, stan FROM {ENT} WHERE edrpou = '{c}'")
            own = sql(f"SELECT DISTINCT role, party_norm, {PKEY} AS k FROM {OWN} WHERE edrpou = '{c}'")
            keys = [k for k in own["k"].unique() if len(k) > 12]
            others = sql(f"""SELECT DISTINCT o.edrpou, e.name, {PKEY.replace('party_norm', 'o.party_norm')} AS k,
                                    (f.edrpou IS NOT NULL) AS amcu
                             FROM {OWN} o LEFT JOIN {ENT} e ON e.edrpou = o.edrpou LEFT JOIN {AMCU_F} f ON f.edrpou = o.edrpou
                             WHERE {PKEY.replace('party_norm', 'o.party_norm')} IN ({', '.join(repr(k) for k in keys) or "''"})
                             LIMIT 80""") if keys else pd.DataFrame(columns=["edrpou", "name", "k", "amcu"])
            am = sql(f"SELECT COUNT(*) AS n, MAX(decision_date)::STRING AS last FROM {AMCU} WHERE code = '{c}'").iloc[0]
            bids = sql(f"""SELECT COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins, SUM(IFF(winner = edrpou, award_amount, 0)) AS won,
                                  COUNT(DISTINCT buyer_id) AS buyers FROM {LB} WHERE edrpou = '{c}'""").iloc[0]
            name = en_name(ent["name"].iloc[0]) if len(ent) else c
            if EN_DATA and len(others):
                others = others.assign(name=en_names(others["name"]))
            st.markdown(f"#### {html.escape(str(name))} · {c}")
            badges = [f'<span class="badge">{t("зареєстровано", "registered")} {ent["reg_date"].iloc[0][:10] if len(ent) else "?"}</span>',
                      f'<span class="badge">{ent["stan"].iloc[0] if len(ent) else ""}</span>']
            if int(am["n"]):
                badges.append(f'<span class="badge crit">⚠ АМКУ: {int(am["n"])} · {str(am["last"])[:10]}</span>')
            sf = successors()
            if len(sf):
                mine = sf[sf["edrpou"] == c]
                if len(mine) and str(mine.iloc[0]["successors"]).strip() not in ("", "nan", "None"):
                    codes_ = [x for x in str(mine.iloc[0]["successors"]).split(",") if x]
                    badges.append(f'<span class="badge crit">↪ ' + t(f"наступники після рішення АМКУ: {len(codes_)}",
                                  f"successor firms after its AMCU decision: {len(codes_)}") + f' · {", ".join(codes_[:4])}</span>')
                parents = sf[sf["successors"].fillna("").str.split(",").apply(lambda xs: c in xs)]
                if len(parents):
                    badges.append(f'<span class="badge crit">↩ ' + t("наступник покараної фірми", "successor of a sanctioned firm")
                                  + f' · {", ".join(parents["edrpou"].head(4))}</span>')
            rs = review_scores()
            if c in rs.index:
                ties = int(round(rs.at[c, "score"] / 25))
                badges.append(f'<span class="badge {"crit" if ties >= 2 else "warn" if ties else ""}">🚩 '
                              + t(f"пріоритет перевірки: {ties} з 4 зв'язків", f"review priority: {ties} of 4 ties") + '</span>')
            st.markdown("".join(badges), unsafe_allow_html=True)
            a, b, c_, d_ = st.columns(4)
            kpi(a, f"{int(bids['bids'] or 0):,}", t("заявок", "bids"))
            kpi(b, f"{int(bids['wins'] or 0):,}", t("перемог", "wins"))
            kpi(c_, f"{float(bids['won'] or 0) / 1e6:,.1f}<small> млн ₴</small>", t("сума перемог", "value won"))
            kpi(d_, f"{int(bids['buyers'] or 0):,}", t("замовників", "buyers"))
            nodes = [{"id": c, "label": f"{name} · {c}", "person": False, "amcu": bool(int(am["n"]))}]
            edges = []
            for _, x in own.drop_duplicates("k").iterrows():
                nodes.append({"id": "p:" + x["k"], "label": en_people([x["party_norm"].replace(" КЕРІВНИК", "")])[0], "person": True, "amcu": False})
                edges.append({"a": c, "b": "p:" + x["k"], "kind": "role"})
            for _, x in others.iterrows():
                if x["edrpou"] != c:
                    nodes.append({"id": x["edrpou"], "label": f"{x['name']} · {x['edrpou']}", "person": False, "amcu": bool(x["amcu"])})
                    edges.append({"a": "p:" + x["k"], "b": x["edrpou"], "kind": "other"})
            nd = pd.DataFrame(nodes).drop_duplicates("id")
            st.plotly_chart(network(nd, pd.DataFrame(edges), {"role": (t("засновник / керівник", "founder / director"), S1),
                                                                "other": (t("інші компанії цієї особи", "the person's other companies"), S3)}, 480),
                            use_container_width=True)
        else:
            k = re.sub(r"[^А-ЯІЇЄҐA-Z]", "", qtxt.upper())
            comp = sql(f"""SELECT DISTINCT o.edrpou, e.name, (f.edrpou IS NOT NULL) AS amcu FROM {OWN} o
                           LEFT JOIN {ENT} e ON e.edrpou = o.edrpou LEFT JOIN {AMCU_F} f ON f.edrpou = o.edrpou
                           WHERE {PKEY.replace('party_norm', 'o.party_norm')} = '{k}' LIMIT 60""")
            offi = sql(f"""SELECT o.buyer_id, ANY_VALUE(l.buyer_name) AS buyer, COUNT(DISTINCT o.tid) AS tenders,
                                  MIN(o.tender_date)::DATE AS first, MAX(o.tender_date)::DATE AS last
                           FROM {OFF} o LEFT JOIN (SELECT DISTINCT buyer_id, buyer_name FROM {LB}) l ON l.buyer_id = o.buyer_id
                           WHERE o.officer_key = '{k}' GROUP BY 1 ORDER BY 3 DESC""")
            conv = pd.DataFrame()
            if (GOLD / "court_named_convictions.csv").exists():
                cc = pd.read_csv(GOLD / "court_named_convictions.csv", dtype=str)
                conv = cc[cc["person"].fillna("").map(lambda s: re.sub(r"[^А-ЯІЇЄҐA-Z]", "", s.upper())) == k]
            if EN_DATA:
                comp = comp.assign(name=en_names(comp["name"])) if len(comp) else comp
                offi = offi.assign(buyer=en_names(offi["buyer"])) if len(offi) else offi
                if len(conv):
                    conv = conv.assign(person=en_people(conv["person"]),
                                       offenseName=[translator().text([x])[x] if isinstance(x, str) else x for x in conv["offenseName"]])
            st.markdown(f"#### {html.escape(en_people([qtxt.upper()])[0])}")
            badges = [f'<span class="badge">{len(comp)} {t("компаній", "companies")}</span>',
                      f'<span class="badge">{int(offi["tenders"].sum()) if len(offi) else 0} {t("тендерів як уповноважена особа", "tenders as officer")}</span>']
            if len(conv):
                badges.append(f'<span class="badge crit">⚖ {len(conv)} {t("вирок(и), реєстр НАЗК", "conviction(s), NAZK register")}</span>')
            st.markdown("".join(badges), unsafe_allow_html=True)
            nodes = [{"id": "me", "label": en_people([qtxt.upper()])[0], "person": True, "amcu": bool(len(conv))}]
            edges = []
            for _, x in comp.iterrows():
                nodes.append({"id": x["edrpou"], "label": f"{x['name']} · {x['edrpou']}", "person": False, "amcu": bool(x["amcu"])})
                edges.append({"a": "me", "b": x["edrpou"], "kind": "owns"})
            for _, x in offi.head(25).iterrows():
                nodes.append({"id": "b:" + str(x["buyer_id"]), "label": f"{x['buyer']} ({x['tenders']})", "person": False, "amcu": False})
                edges.append({"a": "me", "b": "b:" + str(x["buyer_id"]), "kind": "officer"})
            if len(nodes) > 1:
                st.plotly_chart(network(pd.DataFrame(nodes), pd.DataFrame(edges),
                                        {"owns": (t("засновник / керівник", "founder / director"), S1),
                                         "officer": (t("уповноважена особа замовника", "contact officer for buyer"), S2)}, 460),
                                use_container_width=True)
            if len(conv):
                st.dataframe(conv, hide_index=True, use_container_width=True)
    st.markdown("---")
    st.markdown(f"#### {t('Журнал передачі справ ДАСУ → АМКУ → НАБУ', 'Referral log DASU → AMCU → NABU')}")
    log = GOLD / "referral_log.csv"
    with st.form("ref", clear_on_submit=True):
        a, b, c3, d3 = st.columns([1, 1, 2, 3])
        frm = a.selectbox(t("Від", "From"), ["ДАСУ/DASU", "АМКУ/AMCU", "НАБУ/NABU", "НАЗК/NAZK", "Prozorro"])
        to = b.selectbox(t("Кому", "To"), ["АМКУ/AMCU", "НАБУ/NABU", "ДАСУ/DASU", "НАЗК/NAZK", "Прокуратура/Prosecutor"])
        tid = c3.text_input(t("ID тендера / справи", "Tender / case ID"))
        note = d3.text_input(t("Коди учасників і примітка", "Bidder codes and note"))
        if st.form_submit_button(t("Записати передачу", "Record referral")) and tid:
            pd.DataFrame([{"date": dt.date.today().isoformat(), "from": frm, "to": to, "id": tid, "note": note,
                           "outcome": ""}]).to_csv(log, mode="a", header=not log.exists(), index=False)
    if log.exists():
        rl = pd.read_csv(log)
        sk = rl.groupby(["from", "to"]).size().reset_index(name="n")
        labels = sorted(set(sk["from"]) | set(sk["to"]))
        sank = go.Figure(go.Sankey(node=dict(label=labels, color=S1, pad=18, line=dict(color=SURF)),
                                   link=dict(source=[labels.index(x) for x in sk["from"]], target=[labels.index(x) for x in sk["to"]],
                                             value=sk["n"], color="rgba(57,135,229,.35)")))
        st.plotly_chart(fig_base(sank, 240), use_container_width=True, config={"displayModeBar": False})
        st.dataframe(rl, hide_index=True, use_container_width=True)

# ================================================================ 6 favoritism
with tabs[6]:
    st.markdown(f"### {t('Хто кого обирає понад очікування', 'Who keeps choosing whom, beyond expectation')}")
    why(t("Очікування: результат постачальника в інших замовників/посадовців із поправкою на кількість учасників. Позначено, якщо "
          "перемог щонайменше вдвічі більше (FDR < 1%). ДАСУ знаходить, що слід було відхилити пропозицію, у 54,5% таких тендерів "
          "проти 41,7%. Це шаблони для перевірки, а не звинувачення.",
          "Expected: the supplier's record at other buyers/officers, adjusted for crowding. Flagged at twice the expected wins "
          "(FDR < 1%). DASU finds a bid that should have been rejected in 54.5% of such tenders vs 41.7%. Patterns to review, not accusations."))
    lvl = st.radio(t("Рівень", "Level"), [t("Уповноважена особа", "Officer"), t("Замовник", "Buyer")], horizontal=True)
    officer = lvl in ("Officer", "Уповноважена особа")
    if officer:
        f = pd.read_csv(GOLD / "officer_favoured.csv", dtype={"edrpou": str, "main_buyer": str})
        f["who"] = [f"{o} · {b_[:40]}" for o, b_ in zip(en_people(f["officer_name"].astype(str)),
                                                         en_names(f["main_buyer_name"].astype(str)))]
    else:
        bsf = pd.read_csv(GOLD / "buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str})
        f = bsf[bsf["favoured"].astype(str).str.lower() == "true"].copy()
        f["who"] = [x[:60] for x in en_names(f["buyer_name"].astype(str))]
    s = st.text_input(t("Пошук (ПІБ, замовник, код)", "Search (name, buyer, code)"))
    if s:
        f = f[f.astype(str).apply(lambda r: r.str.contains(s, case=False)).any(axis=1)]
    f["excess"] = f["wins"] - f["expected"]
    top = f.sort_values("excess", ascending=False).head(22)
    if len(top):
        sup = sql(f"SELECT edrpou, ANY_VALUE(bidder_name) AS supplier FROM {LB} WHERE edrpou IN "
                  f"({', '.join(repr(x) for x in top['edrpou'])}) GROUP BY 1")
        top = top.merge(sup, on="edrpou", how="left")
        top["supplier"] = en_names(top["supplier"].astype(str))
        top["row"] = top["who"].map(short).str[:58] + " → " + top["supplier"].map(short)
        top = top.iloc[::-1]
        fig = go.Figure()
        for _, x in top.iterrows():
            fig.add_trace(go.Scatter(x=[x["expected"], x["wins"]], y=[x["row"], x["row"]], mode="lines",
                                     line=dict(color=LINE, width=4), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=top["expected"], y=top["row"], mode="markers", name=t("очікувано", "expected"),
                                 marker=dict(size=11, color=MUTED, line=dict(color=SURF, width=2)),
                                 hovertemplate="%{x:.1f}<extra></extra>"))
        fig.add_trace(go.Scatter(x=top["wins"], y=top["row"], mode="markers", name=t("фактично", "actual"),
                                 marker=dict(size=13, color=S2, line=dict(color=SURF, width=2)),
                                 customdata=np.stack([top["ratio"], top["bids"]], axis=1),
                                 hovertemplate="%{x} " + t("перемог", "wins") + " · %{customdata[0]:.1f}x · %{customdata[1]} "
                                               + t("заявок", "bids") + "<extra></extra>"))
        fig.update_xaxes(title=t("перемог", "wins"))
        st.plotly_chart(fig_base(fig, 140 + 30 * len(top)).update_layout(legend=dict(orientation="h", y=1.04)),
                        use_container_width=True)
    a, b, c_ = st.columns(3)
    kpi(a, "54.5%<small> vs 41.7%</small>", t("ДАСУ: пропозицію слід було відхилити", "DASU: bid should have been rejected"),
        t("тендери обраного постачальника vs інші", "favored supplier's tenders vs others"))
    kpi(b, "17.7%<small> vs 12.5%</small>", t("постачальники «йдуть» за посадовцем", "suppliers follow the officer"),
        t("той самий ПІБ і телефон, p = 3e-4", "same name and phone, p = 3e-4"))
    kpi(c_, "43%", t("видно лише на рівні посадовця", "visible only at officer level"), t("70 з 161 шаблону", "70 of 161 patterns"))
    with st.expander(t("Усі позначені зв'язки", "All flagged relationships")):
        st.dataframe(f, use_container_width=True, hide_index=True)

    # ---- the buyer's side, with our checks alongside
    st.markdown("---")
    st.markdown("### " + t("Бік замовника: концентрація понад регіональних колег",
                           "The buyer's side: concentration beyond regional peers"))
    why(t("Тут погляд з іншого боку: чи віддає замовник значно більше грошей одному постачальнику, ніж "
          "сусідні замовники того ж сектору, з поправкою на обсяг закупівель. Фаворит: щонайменше 5x частки серед колег "
          "(FDR q < 0,05). Цифри дослідження подано як повідомлені; де ми перевірили їх у сховищі, це зазначено.",
          "This looks from the other side: does a buyer send far more money to one supplier than neighboring "
          "buyers in the same sector, after adjusting for how much it buys? Favored = at least 5x the peer market share "
          "(FDR q < 0.05). The study's figures are shown as reported; where we checked them in the warehouse, it says so."))
    a, b, c_ = st.columns(3)
    kpi(a, "2,067", t("медіана HHI замовника", "median buyer HHI"), t("усі канали", "all channels"))
    kpi(b, "39.5%", t("замовнико-років понад 2 500", "of buyer-years above 2,500"),
        t("поріг антимонопольних органів США", "the US antitrust line"))
    kpi(c_, "279 / 290", t("замовників з фаворитом не сконцентровані", "buyers with a favored supplier are not concentrated"),
        t("тому концентрація сама по собі не сигнал", "so concentration alone is not the signal"))
    if True:   # stacked: the bar labels need the full width
        gx = [365, 1181, 1228]
        fig = go.Figure(go.Bar(x=gx, y=[t("Центральні міністерства", "Central ministries"),
                                        t("Комунальні підприємства, лікарні", "Municipal enterprises, hospitals"),
                                        t("Міські ради, департаменти", "City councils, municipal depts")],
                               orientation="h", marker_color=[MUTED, S2, S2],
                               text=[f"+{v:,}" for v in gx], textposition="outside", hoverinfo="skip"))
        fig.update_xaxes(title=t("надлишковий HHI понад колег", "excess HHI above peers"), range=[0, 1500])
        st.plotly_chart(fig_base(fig, 220), use_container_width=True)
        st.dataframe(pd.DataFrame([
            [t("відхилити дешевшого суперника", "reject a cheaper rival"), "10.35%", "12.24%",
             t("відхилено, 0,85x", "rejected, 0.85x"),
             t("Погоджуємось. Але ДАСУ: пропозицію фаворита слід було відхилити, 54,6% проти 37,7%",
               "Agree. But DASU: the favorite's own bid should have been rejected, 54.6% vs 37.7%")],
            [t("пряма закупівля понад 200 тис.", "direct award over 200k"), "38.73%", "26.16%",
             t("підтверджено, 1,48x", "confirmed, 1.48x"),
             t("Розрив відтворено (1,49x), але в межах замовника 1,22x, а з комунальними послугами 0,86x (перший прохід)",
               "Gap reproduced (1.49x), but 1.22x within the same buyer and 0.86x with utilities included (first pass)")],
            [t("пов'язаний суперник", "linked losing rival"), "0.110%", "0.064%",
             t("підтверджено, 1,73x", "confirmed, 1.73x"),
             t("Напрям тримається, але рідко і переважно до вторгнення. Спільні власники: обидві покарані АМКУ 10,1% проти 1,2%",
               "Holds in direction, but rare and mostly pre-war. Shared owners: both sanctioned by AMCU 10.1% vs 1.2%")]],
            columns=[t("Канал", "Channel"), t("фаворит", "favored"), t("звичайний", "ordinary"),
                     t("Висновок дослідження", "The study's verdict"), t("Наша перевірка", "Our check")]),
            use_container_width=True, hide_index=True)
    st.markdown("#### " + t("Профіль замовника", "Buyer profile"))
    bq = st.text_input(t("ЄДРПОУ замовника", "Buyer EDRPOU"), key="study_a_buyer",
                       placeholder=t("напр. 02142359 або 04348409", "e.g. 02142359 or 04348409"))
    if bq.strip():
        bdf = buyer_spend(bq.strip())
        if not len(bdf):
            st.info(t("Немає договорів 2018-2025 для цього коду (потрібно 8 цифр ЄДРПОУ).",
                      "No contracts in 2018 to 2025 for this code (it needs an 8-digit EDRPOU)."))
        else:
            buyer_lens(st.columns(3), bdf)
            top = bdf.head(8).copy()
            nm = sql(f"SELECT edrpou, ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou IN "
                     f"({', '.join(repr(x) for x in top['sup'])}) GROUP BY 1")
            top = top.merge(nm, left_on="sup", right_on="edrpou", how="left")
            nme = top["name"].fillna("").astype(str)
            nme = pd.Series(en_names(nme) if EN_DATA else nme, index=top.index)
            st.dataframe(pd.DataFrame({
                t("Постачальник", "Supplier"): nme.where(nme.str.len() > 0, top["sup"]),
                "EDRPOU": top["sup"],
                t("млн ₴", "M UAH"): (top["v"] / 1e6).round(1),
                t("частка, %", "share, %"): (top["share"] * 100).round(1),
                t("без торгів, %", "direct, %"): (top["d"] / top["v"] * 100).round(0),
                t("договорів", "contracts"): top["n"]}), use_container_width=True, hide_index=True)
            why(t("Висока частка може бути природною монополією (тепло, вода) або малими закупівлями. Дивіться, чи частка "
                  "тримається на одному договорі і чи постачальник фаворит і за нашим тестом.",
                  "A high share can be a natural monopoly (heat, water) or a small buyer. Check whether it rests on one "
                  "contract, and whether the supplier is also favored on our test above."))
    with st.expander(t("Два приклади, з виправленими цифрами", "Two case studies, with corrected figures")):
        st.markdown(t(
            "**02142359.** Це управління освіти Марганецької міської ради (Дніпропетровська обл.), а не Миколаєва. "
            "Без торгів 84,7% з 419,6 млн ₴ (2018-2025), що відтворює заявлені 82%. Але один прямий договір, 233,2 млн ₴ у грудні "
            "2023 на капремонт ліцею № 11 з ТОВ «БК Профіжитлобуд» (42459279), становить 55,6% усіх витрат; та сама фірма отримала "
            "190,1 млн ₴ аварійних договорів 2023 від міського водоканалу. ДАСУ знайшла порушення в ціні, згодом виправлене.\n\n"
            "**04348409.** Оліївська сільська рада. Не 100% відкритих торгів: 92% процедур без торгів або переговорні. "
            "Сигнал дає одна пара зі спільною уповноваженою особою (ВКФ «Урарту» 13577250 і ПП «Євробуд-9» 36427918): 7 з 90 "
            "конкурентних лотів, приблизно 24x від середнього по країні, а не 100x. Пара подавалась разом у 17 замовників, 16 з них "
            "у Житомирській області.",
            "**02142359.** The buyer is the education department of Marhanets (Dnipropetrovsk region), not Mykolaiv. "
            "84.7% of 419.6M UAH (2018 to 2025) was awarded without a tender, which reproduces the reported 82%. But one direct "
            "contract, 233.2M UAH in December 2023 for the repair of Lyceum No. 11 to BK Profizhytlobud (42459279), is 55.6% "
            "of all spend, and the same firm got 190.1M in 2023 emergency contracts from the town's water utility. DASU found "
            "a pricing violation, since corrected.\n\n"
            "**04348409.** Oliivka village council (Zhytomyr district). Not 100% open tenders: 92% of procedures were "
            "direct or negotiated. The signal is one pair sharing a signatory (VKF Urartu 13577250 and PP Yevrobud-9 36427918): "
            "7 of 90 contested lots, about 24x the national rate, not 100x. The pair bid together at 17 buyers, 16 of them in "
            "Zhytomyr region."))

# ================================================================ 7 subcontracting
with tabs[7]:
    st.markdown(f"### {t('Куди йде робота після перемоги', 'Where the work goes after the win')}")
    why(t("ОЕСР: «переможець передає роботу тим, хто програв» це класична ознака змови. Prozorro бачить лише заявлених субпідрядників; "
          "фактичний субпідряд після договору не фіксується. Ось що видно вже зараз.",
          "OECD: 'the winner subcontracts to the losers' is a classic collusion sign. Prozorro sees only declared subcontractors; "
          "actual post-award subcontracting is not recorded. This is what is visible already."))
    ed = sql(f"""WITH w AS (SELECT DISTINCT tid, lot_id, edrpou AS w, sub_details FROM {LB}
                            WHERE winner = edrpou AND sub_details IS NOT NULL),
                 e AS (SELECT w.tid, w.lot_id, w.w, f.value::STRING AS s FROM w,
                              LATERAL FLATTEN(input => REGEXP_SUBSTR_ALL(w.sub_details, '[0-9]+')) f
                       WHERE LENGTH(f.value::STRING) IN (8, 10) AND f.value::STRING <> w.w
                         AND (f.value::STRING IN (SELECT edrpou FROM {ENT}) OR f.value::STRING IN (SELECT DISTINCT edrpou FROM {LB})))
                 SELECT e.w, e.s, COUNT(DISTINCT e.tid || e.lot_id) AS lots,
                        MAX(IFF(r.edrpou IS NOT NULL, 1, 0)) AS rival_same_lot
                 FROM e LEFT JOIN {LB} r ON r.tid = e.tid AND r.lot_id = e.lot_id AND r.edrpou = e.s
                 GROUP BY 1, 2""")
    ed["lots"] = pd.to_numeric(ed["lots"])
    mids = set(ed["w"]) & set(ed["s"])
    chain = ed[ed["s"].isin(mids) | ed["w"].isin(mids)]
    chain = chain.sort_values("lots", ascending=False).head(36)
    allc = sorted(set(chain["w"]) | set(chain["s"]))
    if allc:
        nm = sql(f"SELECT edrpou, ANY_VALUE(bidder_name) AS n FROM {LB} WHERE edrpou IN ({', '.join(repr(x) for x in allc)}) GROUP BY 1")
        nmd = dict(zip(nm["edrpou"], nm["n"]))
        miss = [x for x in allc if x not in nmd]
        if miss:
            en = sql(f"SELECT edrpou, name FROM {ENT} WHERE edrpou IN ({', '.join(repr(x) for x in miss)})")
            nmd.update(dict(zip(en["edrpou"], en["name"])))
        if EN_DATA:
            nmd = dict(zip(nmd, en_names(list(nmd.values()))))
        lab = [short(nmd.get(x, x)) + ("" if ("ФОП" in str(nmd.get(x, "")) or "Sole trader" in str(nmd.get(x, "")))
               else (t(" (ФОП)", " (sole trader)") if len(x) == 10 else "")) for x in allc]
        idx = {x: i for i, x in enumerate(allc)}
        sank = go.Figure(go.Sankey(
            arrangement="snap",
            node=dict(label=lab, pad=14, thickness=14, line=dict(color=SURF, width=1),
                      color=[S3 if x in mids else (S2 if len(x) == 10 else S1) for x in allc]),
            link=dict(source=[idx[x] for x in chain["w"]], target=[idx[x] for x in chain["s"]], value=chain["lots"],
                      color=["rgba(208,59,59,.55)" if r_ else "rgba(57,135,229,.28)" for r_ in chain["rival_same_lot"]])))
        st.markdown(f"#### {t('Ланцюги субпідряду: переможець → субпідрядник → далі', 'Subcontract chains: winner → subcontractor → onward')}")
        st.plotly_chart(fig_base(sank, 620), use_container_width=True, config={"displayModeBar": False})
        st.caption(t("Зелені вузли: посередники, які самі передають роботу далі. Червоні потоки: субпідрядник змагався на тому ж лоті.",
                     "Green nodes: middle firms that pass work on again. Red flows: the subcontractor bid on the same lot."))
    a, b, c_, d_ = st.columns(4)
    kpi(a, f"{len(ed):,}", t("зв'язків «переможець → субпідрядник»", "winner → subcontractor links"))
    kpi(b, f"{int((ed['s'].str.len() == 10).sum()):,}", t("субпідрядник ФОП", "subcontractor is a sole trader"))
    kpi(c_, f"{len(mids):,}", t("посередників у ланцюгах", "middle firms in chains"))
    kpi(d_, f"{int(pd.to_numeric(ed['rival_same_lot']).sum()):,}", t("названо конкурента з того ж лота", "named a rival from the same lot"))
    st.markdown(f"""<div class="card" style="margin-top:14px; border-color:{UA_YELLOW};">
    <b>{t('Малий бізнес бачить посередника першим.', 'Small firms see the middleman first.')}</b><br>
    {t('Повідомити анонімно, вказавши ID тендера Prozorro:', 'Report anonymously, citing the Prozorro tender ID:')}
    <a href="https://whistleblowers.nazk.gov.ua/" target="_blank">{t('Портал викривачів НАЗК', 'NAZK whistleblower portal')}</a> ·
    <a href="https://amcu.gov.ua/" target="_blank">{t('АМКУ: звільнення від відповідальності', 'AMCU leniency program')}</a>
    </div>""", unsafe_allow_html=True)


# ================================================================ 8 review priority
with tabs[8]:
    st.markdown(f"### {t('Наскільки незвичайна компанія? Пріоритет перевірки', 'How unusual is a company? Review priority')}")
    why(t("Не ймовірність корупції. Позначка рахує зв'язки: спільний власник, спільний телефон/e-mail з конкурентом, "
          "«тиха пара», обраний постачальник. Перевірено наперед: ознаки до 2023 р., рішення АМКУ з 2023 р. "
          "Перша версія (з «силою» і часткою перемог без конкурентів) не пройшла перевірку й показана в C19.",
          "Not a probability of corruption. The flag counts ties: a shared owner, a shared phone or email with a rival, "
          "a quiet pair, a favored supplier. Tested forward: signals before 2023, AMCU decisions from 2023. A first "
          "version (with strength and the share of wins without a rival) failed the test and is reported in C19."))
    a8, b8, c8 = st.columns(3)
    kpi(a8, "2.6x", t("1+ зв'язок: пізніше покарані", "1+ tie: later sanctioned"), "7.12% vs 2.77%")
    kpi(b8, "3.9x", t("2+ зв'язки: пізніше покарані", "2+ ties: later sanctioned"), "13.21% vs 3.42%")
    kpi(c8, "6.5%<small> vs 3.0%</small>", t("за однакового розміру фірми", "at the same firm size"),
        t("не просто великі фірми", "not just big firms"))
    rs = review_scores().reset_index()
    rs["ties"] = (rs["score"] / 25).round().astype(int)
    mt = st.select_slider(t("Мінімум зв'язків", "Minimum ties"), options=[1, 2, 3], value=2)
    show = rs[rs["ties"] >= mt].sort_values(["ties", "bids"], ascending=False)
    cnt = rs["ties"].value_counts().reindex([1, 2, 3, 4], fill_value=0)
    figr = go.Figure(go.Bar(x=[f"{k} " + t("зв.", "ties") for k in cnt.index], y=cnt.values,
                            marker=dict(color=[WARN, SERIOUS, CRIT, CRIT], line=dict(color=SURF, width=2)),
                            text=[f"{v:,}" for v in cnt.values], textposition="outside", textfont=dict(color=INK2)))
    figr.update_yaxes(type="log", title=t("компаній (лог. шкала)", "companies (log scale)"))
    l8, r8 = st.columns([2, 3])
    l8.plotly_chart(fig_base(figr, 300).update_layout(showlegend=False), use_container_width=True,
                    config={"displayModeBar": False})
    with r8:
        if EN_DATA and len(show):
            show = show.assign(name=en_names(show["name"]))
        st.dataframe(show[["ties", "name", "edrpou", "bids", "wins", "buyers", "contact_partners", "owner_tie",
                           "quiet_pair", "favoured", "first_d"]].rename(columns={"favoured": "favored"}).head(1000), use_container_width=True, hide_index=True, height=300)
    st.download_button("⬇ CSV", show.to_csv(index=False).encode("utf-8"), "review_priority.csv")
    st.caption(t("Версію 2 обрано після невдачі версії 1 на тій самій перевірці, тож її цифри оптимістичні; чиста перевірка "
                 "потребує рішень АМКУ 2027 року. «Обраний постачальник» не входив до перевірки наперед.",
                 "Version 2 was chosen after version 1 failed the same test, so its numbers are optimistic; a clean check "
                 "needs AMCU decisions from 2027. 'Favored supplier' was not part of the forward test."))


# ================================================================ 9 model performance
with tabs[9]:
    st.markdown(f"### {t('Наскільки добре працюють моделі', 'How well the models work')}")
    why(t("Кожну модель і правило перевірено на даних, яких вони не бачили: пізніший період, інші фірми або незалежна "
          "мітка (рішення АМКУ, висновки ДАСУ). Нижче всі показники: точність, повнота (частка істинно позитивних), F1, "
          "частка хибно позитивних, ROC AUC, PR AUC, калібрування.",
          "Every model and rule is tested on data it did not see: a later period, other firms, or an outside label "
          "(AMCU decisions, DASU findings). Below are all the measures: precision, recall (true positive rate), F1, "
          "false positive rate, ROC AUC, PR AUC, calibration."))
    mc_path = GOLD / "model_cards.csv"
    if not mc_path.exists():
        st.warning("model_cards.csv missing: run py -3.12 analysis/run.py model_diagnostics")
    else:
        mc = pd.read_csv(mc_path)
        mth = pd.read_csv(GOLD / "model_thresholds.csv")
        mcv = pd.read_csv(GOLD / "model_curves.csv")

        st.markdown(f"#### {t('Які це моделі', 'What kind of models these are')}")
        f1c, f2c, f3c, f4c = st.columns(4)
        kpi(f1c, "GLM", t("логістична регресія (біноміальна, логіт)", "logistic regression (binomial, logit link)"),
            t("коди ДАСУ, прогноз АМКУ, хто виграє. Метод максимальної правдоподібності, L2.",
              "DASU codes, AMCU forecast, who wins. Maximum likelihood, L2 penalty."))
        kpi(f2c, "Poisson", t("тест Пуассона + контроль FDR", "Poisson test + false-discovery control"),
            t("фаворитизм: очікувані перемоги з поведінки постачальника деінде", "favoritism: expected wins from the supplier's record elsewhere"))
        kpi(f3c, t("Правила", "Rules"), t("без навчених параметрів", "no fitted parameters"),
            t("рівні перевірки, позначка пріоритету: прозорі, легко пояснити", "review tiers, priority flag: transparent, easy to explain"))
        kpi(f4c, t("Порівняно", "Compared"), t("ліс, бустинг, нейромережі", "forest, boosting, neural nets"),
            t("перевірено в C12: не кращі за логістичну регресію; у дашборді не використовуються",
              "tested in C12: no better than logistic regression; not used in the dashboard"))

        main = mc[~mc["key"].str.startswith("amcu_cmp_")].copy()
        st.markdown(f"#### {t('Усі показники', 'All the measures')}")
        tbl = main[["name", "family", "test_design", "n_test", "base_rate", "roc_auc", "pr_auc", "operating_point",
                    "precision", "recall_tpr", "f1", "fpr", "specificity", "mcc", "brier", "on_dashboard"]]
        st.dataframe(tbl, use_container_width=True, hide_index=True, column_config={
            "n_test": st.column_config.NumberColumn(t("тест, n", "test n"), format="%d"),
            "base_rate": st.column_config.NumberColumn(t("частка позитивних", "base rate"), format="percent"),
            "roc_auc": st.column_config.NumberColumn("ROC AUC", format="%.3f"),
            "pr_auc": st.column_config.NumberColumn("PR AUC", format="%.3f"),
            "precision": st.column_config.NumberColumn(t("точність", "precision"), format="percent"),
            "recall_tpr": st.column_config.NumberColumn(t("повнота (TPR)", "recall (TPR)"), format="percent"),
            "f1": st.column_config.NumberColumn("F1", format="%.3f"),
            "fpr": st.column_config.NumberColumn("FPR", format="percent"),
            "specificity": st.column_config.NumberColumn(t("специфічність", "specificity"), format="percent"),
            "mcc": st.column_config.NumberColumn("MCC", format="%.3f"),
            "brier": st.column_config.NumberColumn("Brier", format="%.3f")})
        st.download_button("⬇ CSV", main.to_csv(index=False).encode("utf-8"), "model_cards.csv")

        st.markdown(f"#### {t('Розібрати одну модель', 'Inspect one model')}")
        pick = st.selectbox(t("Модель", "Model"), main["key"].tolist(),
                            format_func=lambda k: main.set_index("key").at[k, "name"])
        row = main.set_index("key").loc[pick]
        st.caption(f"{row['family']} · {row.get('fitting', '') if isinstance(row.get('fitting', ''), str) else ''} · "
                   f"{t('мітка', 'label')}: {row['label']} · {row['test_design']}")
        th = mth[mth["model"] == pick].sort_values("threshold")
        if len(th):
            opts = th["threshold"].round(6).tolist()
            default = min(opts, key=lambda v: abs(v - float(row["threshold"]))) if row["threshold"] == row["threshold"] else opts[len(opts) // 2]
            thr = st.select_slider(t("Поріг (вище порогу = позначено)", "Threshold (at or above = flagged)"), options=opts,
                                   value=default, format_func=lambda v: f"{v:.3g}")
            m = th[th["threshold"].round(6) == thr].iloc[0]
        else:
            m = row
            st.caption(t("Правило без порогу: показано один стан.", "A rule with no threshold: one operating point shown."))
        k1, k2, k3, k4, k5 = st.columns(5)
        kpi(k1, f"{m['precision']:.1%}", t("точність", "precision"), t("з позначених, справді позитивні", "of those flagged, truly positive"))
        kpi(k2, f"{m['recall_tpr']:.1%}", t("повнота / TPR", "recall / TPR"), t("з усіх позитивних, знайдено", "of all positives, found"))
        kpi(k3, f"{m['f1']:.3f}", "F1", t("баланс точності й повноти", "balance of precision and recall"))
        kpi(k4, f"{m['fpr']:.2%}", "FPR", t("з негативних, хибно позначено", "of negatives, wrongly flagged"))
        kpi(k5, f"{m['lift']:.1f}x" if m['lift'] == m['lift'] else "-", t("підйом", "lift"), t("точність / базова частка", "precision / base rate"))
        c1, c2, c3 = st.columns(3)
        cm = go.Figure(go.Heatmap(
            z=[[m["tp"], m["fn"]], [m["fp"], m["tn"]]],
            x=[t("позначено", "flagged"), t("не позначено", "not flagged")],
            y=[t("справді позитивні", "actually positive"), t("справді негативні", "actually negative")],
            colorscale=[[0, "#1f2a38"], [1, S1]], showscale=False, xgap=3, ygap=3,
            text=[[f"TP<br>{m['tp']:,.0f}", f"FN<br>{m['fn']:,.0f}"], [f"FP<br>{m['fp']:,.0f}", f"TN<br>{m['tn']:,.0f}"]],
            texttemplate="%{text}", textfont=dict(color=INK, size=15), hoverinfo="skip"))
        cm.update_yaxes(autorange="reversed")
        c1.markdown(f"**{t('Матриця помилок', 'Confusion matrix')}**")
        c1.plotly_chart(fig_base(cm, 300), use_container_width=True, config={"displayModeBar": False})
        roc = mcv[(mcv["model"] == pick) & (mcv["curve"] == "roc")]
        prc = mcv[(mcv["model"] == pick) & (mcv["curve"] == "pr")]
        cal = mcv[(mcv["model"] == pick) & (mcv["curve"] == "calibration")]
        if len(roc):
            fr = go.Figure()
            fr.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=MUTED, dash="dot"), name=t("випадково", "chance")))
            fr.add_trace(go.Scatter(x=roc["x"], y=roc["y"], mode="lines", line=dict(color=S1, width=2),
                                    name=f"AUC {row['roc_auc']:.3f}"))
            fr.add_trace(go.Scatter(x=[m["fpr"]], y=[m["recall_tpr"]], mode="markers", marker=dict(size=11, color=S2),
                                    name=t("обраний поріг", "chosen threshold")))
            fr.update_xaxes(title="FPR", range=[0, 1]); fr.update_yaxes(title="TPR", range=[0, 1])
            c2.markdown(f"**ROC**")
            c2.plotly_chart(fig_base(fr, 300).update_layout(legend=dict(orientation="h", y=-.25)), use_container_width=True,
                            config={"displayModeBar": False})
            fp_ = go.Figure()
            fp_.add_trace(go.Scatter(x=[0, 1], y=[row["base_rate"]] * 2, mode="lines", line=dict(color=MUTED, dash="dot"),
                                     name=t("базова частка", "base rate")))
            fp_.add_trace(go.Scatter(x=prc["x"], y=prc["y"], mode="lines", line=dict(color=S3, width=2),
                                     name=f"PR AUC {row['pr_auc']:.3f}"))
            fp_.add_trace(go.Scatter(x=[m["recall_tpr"]], y=[m["precision"]], mode="markers", marker=dict(size=11, color=S2),
                                     name=t("обраний поріг", "chosen threshold")))
            fp_.update_xaxes(title=t("повнота", "recall"), range=[0, 1]); fp_.update_yaxes(title=t("точність", "precision"), range=[0, 1])
            c3.markdown(f"**{t('Точність-повнота', 'Precision-recall')}**")
            c3.plotly_chart(fig_base(fp_, 300).update_layout(legend=dict(orientation="h", y=-.25)), use_container_width=True,
                            config={"displayModeBar": False})
        else:
            c2.info(t("Для правил немає кривих: є лише одна точка (вище).", "Rules have no curves: they have one operating point (above)."))
        if len(cal):
            fc = go.Figure()
            fc.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=MUTED, dash="dot"), name=t("ідеально", "perfect")))
            fc.add_trace(go.Scatter(x=cal["x"], y=cal["y"], mode="lines+markers", line=dict(color=S1, width=2),
                                    marker=dict(size=8), name=f"Brier {row['brier']:.3f}"))
            fc.update_xaxes(title=t("передбачена ймовірність", "predicted probability"), range=[0, 1])
            fc.update_yaxes(title=t("фактична частка", "observed rate"), range=[0, 1])
            st.markdown(f"**{t('Калібрування: чи відповідають ймовірності дійсності', 'Calibration: do the probabilities match reality')}**")
            st.plotly_chart(fig_base(fc, 300), use_container_width=True, config={"displayModeBar": False})
        st.caption(f"{t('Примітка', 'Note')}: {row['notes']}")

        dcm_path = GOLD / "dasu_code_metrics.csv"
        if dcm_path.exists():
            st.markdown(f"#### {t('Коди ДАСУ, кожен окремо', 'DASU codes, one by one')}")
            dcm = pd.read_csv(dcm_path)
            var = st.radio(t("Версія", "Version"), ["dasu_dashboard", "dasu_full"], horizontal=True,
                           format_func=lambda k: t("у дашборді", "in the dashboard") if k == "dasu_dashboard" else t("повна (C6)", "full (C6)"))
            st.dataframe(dcm[dcm["model"] == var][["code", "n_test", "prevalence", "roc_auc", "pr_auc", "precision",
                                                     "recall_tpr", "f1", "fpr"]].sort_values("n_test", ascending=False),
                         use_container_width=True, hide_index=True, column_config={
                             "prevalence": st.column_config.NumberColumn(format="percent"),
                             "precision": st.column_config.NumberColumn(format="percent"),
                             "recall_tpr": st.column_config.NumberColumn(format="percent"),
                             "fpr": st.column_config.NumberColumn(format="percent"),
                             "roc_auc": st.column_config.NumberColumn(format="%.3f"),
                             "pr_auc": st.column_config.NumberColumn(format="%.3f"),
                             "f1": st.column_config.NumberColumn(format="%.3f")})

        cmp_ = mc[mc["key"].str.startswith("amcu_cmp_")]
        if len(cmp_):
            st.markdown(f"#### {t('Сім алгоритмів на одній задачі (C12)', 'Seven learners on one task (C12)')}")
            figm = go.Figure(go.Bar(x=cmp_["roc_auc"], y=cmp_["name"].str.replace("AMCU forecast comparison: ", ""),
                                    orientation="h", marker=dict(color=S1, line=dict(color=SURF, width=2)),
                                    text=[f"{v:.3f}" for v in cmp_["roc_auc"]], textposition="outside", textfont=dict(color=INK2),
                                    customdata=cmp_["family"], hovertemplate="%{y}<br>%{customdata}<br>firm AUC %{x:.3f}<extra></extra>"))
            figm.update_xaxes(range=[.5, .85], title=t("AUC на рівні фірми (тест)", "firm-level AUC (test)"))
            st.plotly_chart(fig_base(figm, 320).update_layout(showlegend=False), use_container_width=True,
                            config={"displayModeBar": False})
            why(t("Найкращий алгоритм, випадковий ліс (0,762), лише на 0,010 AUC кращий за логістичну регресію (0,752); нейромережі на рівні регресії, градієнтний бустинг гірший (0,730 і 0,662). "
                  "Обмеження не в алгоритмі, а в мітці: рішення АМКУ значною мірою передбачає розмір фірми.",
                  "The best learner, a random forest (0.762), beats logistic regression (0.752) by only 0.010 AUC; the neural networks match the regression and gradient boosting does worse (0.730 and 0.662). "
                  "The limit is not the algorithm but the label: AMCU decisions are largely predicted by firm size."))

        with st.expander(t("Що означає кожен показник", "What each measure means")):
            st.markdown(t(
                "- **Точність (precision)**: з позначених випадків яка частка справді позитивна.\n"
                "- **Повнота (recall) = частка істинно позитивних (TPR)**: з усіх справжніх позитивних яку частку знайдено.\n"
                "- **F1**: середнє гармонійне точності й повноти (0 до 1).\n"
                "- **Частка хибно позитивних (FPR)**: з усіх негативних яку частку помилково позначено.\n"
                "- **Специфічність** = 1 − FPR.\n"
                "- **ROC AUC**: імовірність, що випадковий позитивний отримає вищу оцінку, ніж випадковий негативний (0,5 = випадково).\n"
                "- **PR AUC (середня точність)**: площа під кривою точність-повнота; порівнювати з базовою часткою.\n"
                "- **Brier**: середня квадратична помилка ймовірності (менше = краще); лише для моделей, що дають ймовірності.\n"
                "- **MCC**: кореляція між позначками й мітками (−1 до 1), стійка до рідкісних позитивних.\n"
                "- **Підйом (lift)**: у скільки разів точність вища за базову частку.\n"
                "- **Поріг**: оцінка, від якої випадок позначається. Вищий поріг = вища точність, нижча повнота.\n"
                "- **Позначка «найкращий F1 на тесті»** обрана на тих самих даних, тому оптимістична.",
                "- **Precision**: of the cases flagged, the share that are truly positive.\n"
                "- **Recall = true positive rate (TPR)**: of all the true positives, the share found.\n"
                "- **F1**: the harmonic mean of precision and recall (0 to 1).\n"
                "- **False positive rate (FPR)**: of all the negatives, the share wrongly flagged.\n"
                "- **Specificity** = 1 − FPR.\n"
                "- **ROC AUC**: the chance a random positive gets a higher score than a random negative (0.5 = chance).\n"
                "- **PR AUC (average precision)**: area under the precision-recall curve; compare it with the base rate.\n"
                "- **Brier score**: mean squared error of the probabilities (lower is better); only for models that output probabilities.\n"
                "- **MCC**: correlation between flags and labels (−1 to 1), robust when positives are rare.\n"
                "- **Lift**: how many times the precision exceeds the base rate.\n"
                "- **Threshold**: the score at which a case is flagged. Higher threshold = higher precision, lower recall.\n"
                "- **'Best F1 on test'** is chosen on the same data it is scored on, so it is optimistic."))


# ================================================================ 10 tender x-ray
def lit(v) -> str:
    return "'" + str(v).replace("'", "''") + "'"


def name_key(s) -> str:
    return re.sub(r"[^А-ЯІЇЄҐA-Z]", "", str(s).upper().replace(" КЕРІВНИК", ""))


def tile(col, state: str, title: str, detail: str, evidence: str):
    color = {"raised": CRIT, "watch": WARN, "clear": GOOD, "none": MUTED}[state]
    word = {"raised": t("сигнал", "raised"), "watch": t("до уваги", "watch"), "clear": t("чисто", "clear"),
            "none": t("немає даних", "no record")}[state]
    col.markdown(f'<div class="chk" style="border-top:3px solid {color}"><div class="h">{title}</div>'
                 f'<div class="st" style="color:{color}">{word}</div><div class="d">{detail}</div>'
                 f'<div class="e">{evidence}</div></div>', unsafe_allow_html=True)


@st.cache_data(ttl=900, show_spinner=False)
def cheapest_lost_queue(days: int, ind: str) -> tuple[pd.DataFrame, pd.Series]:
    flt = f"AND {IND_SQL[ind]}" if ind in IND_SQL else ""
    base = f"""
    WITH l AS (
      SELECT tid, lot_id, ANY_VALUE(event_date)::DATE AS d, ANY_VALUE(buyer_name) AS buyer, ANY_VALUE(buyer_region) AS region,
             ANY_VALUE(cpv) AS cpv, ANY_VALUE(n_bidders) AS nb, ANY_VALUE(winner) AS winner,
             MAX(IFF(edrpou = winner, bidder_name, NULL)) AS winner_name, MAX(IFF(edrpou = winner, amount, NULL)) AS w,
             MIN(amount) AS m, MIN_BY(bidder_name, amount) AS cheapest_name, MIN_BY(edrpou, amount) AS cheapest,
             COUNT(amount) AS na
      FROM {LB} WHERE event_date >= DATEADD(day, -{int(days)}, '{ANCHOR}'::DATE) AND n_bidders >= 2
           AND winner IS NOT NULL {flt}
      GROUP BY 1, 2 HAVING na = nb)"""
    q = sql(base + " SELECT *, w - m AS gap, w / NULLIF(m, 0) - 1 AS prem FROM l WHERE w > m ORDER BY gap DESC LIMIT 400")
    tot = sql(base + " SELECT COUNT(*) AS lots, COUNT_IF(w > m) AS lost, SUM(IFF(w > m, w - m, 0)) AS gap FROM l").iloc[0]
    return q, tot


with tabs[10]:
    st.markdown(f"### {t('Рентген тендера: усі перевірки на одному тендері', 'Tender X-ray: every check on one tender')}")
    why(t("Дев'ять інструментів консолі працюють по одному. Тут вони працюють разом на одному тендері: ціни, зв'язки між "
          "учасниками, історія АМКУ, фірми-наступники, фаворитизм замовника й уповноваженої особи, пріоритет перевірки та "
          "результат моніторингу ДАСУ. Під кожною перевіркою подано, наскільки вона підтвердилась на незалежних даних.",
          "The console's nine tools each answer one question. Here they run together on one tender: prices, links between the "
          "bidders, AMCU history, successor firms, buyer and officer favoritism, review priority and the DASU monitoring "
          "result. Under every check is how well it held up on independent data."))

    # ---------- the queue: where the cheapest bid lost
    st.markdown(f"#### {t('Черга: лоти, де найдешевша пропозиція програла', 'Queue: lots where the cheapest bid lost')}")
    a, b = st.columns([1, 2])
    days = a.select_slider(t("За останні днів", "Last days"), [30, 60, 90, 180], value=60)
    ind_opts = ["all"] + list(IND_SQL)
    ind = b.selectbox(t("Галузь", "Industry"), ind_opts,
                      format_func=lambda x: t("усі", "all") if x == "all" else t(IND_UK.get(x, x), IND_EN.get(x, x)))
    with st.spinner(t("Шукаємо лоти...", "Finding lots...")):
        qd, tot = cheapest_lost_queue(days, ind)
    k1, k2, k3 = st.columns(3)
    kpi(k1, f"{int(tot['lost'] or 0):,}<small> / {int(tot['lots'] or 0):,}</small>",
        t("лотів, де переміг не найдешевший", "lots won by a bid that was not the cheapest"),
        t("лише лоти з цінами всіх учасників", "only lots with every bid priced"))
    kpi(k2, f"{float(tot['gap'] or 0) / 1e6:,.0f}<small> {t('млн ₴', 'M ₴')}</small>",
        t("різниця з найдешевшою пропозицією", "difference to the cheapest bid"),
        t("не збиток і не крадіжка: часто дешевшу відхилено законно", "not a loss or theft: the cheaper bid is often lawfully rejected"))
    kpi(k3, "6.4%", t("завершених перевірок з цією ознакою виявили незаконне відхилення", "of concluded audits with this sign found an unlawful rejection"),
        t("проти 0,07% без неї · ДАСУ, перевірки 2020–24 рр.", "vs 0.07% without · DASU, 2020-24 audits"))
    if len(qd):
        qd = qd.copy()
        qd["gap"] = pd.to_numeric(qd["gap"]); qd["prem"] = pd.to_numeric(qd["prem"])
        qd["d"] = pd.to_datetime(qd["d"])
        if EN_DATA:
            qd["buyer"] = en_names(qd["buyer"].astype(str))
            qd["winner_name"] = en_names(qd["winner_name"].astype(str))
            qd["cheapest_name"] = en_names(qd["cheapest_name"].astype(str))
        line_ = st.slider(t("«Будь-яка точка, більша за цю, варта перевірки»: поріг різниці, тис. ₴",
                            "'Any dot bigger than this, look into': difference threshold, thousand ₴"),
                          0, int(max(qd["gap"].quantile(.95) / 1e3, 10)), int(max(qd["gap"].quantile(.5) / 1e3, 1)))
        over = qd["gap"] >= line_ * 1e3
        fig = go.Figure()
        for flag, col_, nm in ((False, "#4a4a46", t("нижче порогу", "below the line")), (True, S2, t("варто перевірити", "look into"))):
            s_ = qd[over == flag]
            fig.add_trace(go.Scatter(
                x=s_["d"], y=s_["gap"], mode="markers", name=nm,
                marker=dict(size=np.clip(6 + 3 * s_["nb"].astype(float), 8, 26), color=col_, opacity=.85,
                            line=dict(color=SURF, width=1)),
                customdata=np.stack([s_["buyer"].map(short), s_["winner_name"].map(short), s_["cheapest_name"].map(short),
                                     s_["prem"] * 100, s_["nb"]], axis=1),
                hovertemplate="%{customdata[0]}<br>" + t("переможець", "winner") + ": %{customdata[1]}<br>"
                              + t("найдешевша", "cheapest") + ": %{customdata[2]}<br>+%{y:,.0f} ₴ (+%{customdata[3]:.1f}%) · "
                              + "%{customdata[4]} " + t("учасників", "bidders") + "<extra></extra>"))
        fig.add_hline(y=line_ * 1e3, line=dict(color=S2, dash="dot", width=1))
        fig.update_yaxes(type="log", title=t("переможна ціна мінус найдешевша, ₴", "winning price minus cheapest, ₴"))
        st.plotly_chart(fig_base(fig, 380).update_layout(legend=dict(orientation="h", y=1.08)), use_container_width=True)
        st.caption(t(f"{int(over.sum())} з {len(qd)} найбільших лотів вище порогу. Розмір точки = кількість учасників. "
                     "Ранжування за сумою показує, де більше грошей, а не де ймовірніше порушення: усередині черги ні сума, ні модель "
                     "переможця не відрізняють знахідки ДАСУ (AUC 0,47 і 0,53).",
                     f"{int(over.sum())} of the {len(qd)} largest lots are above the line. Dot size = number of bidders. "
                     "Ranking by amount shows where the money is, not where a violation is likelier: within the queue neither the "
                     "amount nor the winner model separates DASU findings (AUC 0.47 and 0.53)."))
        pick_rows = qd[over].head(60)
        labels = {r.tid: f"{r.d:%Y-%m-%d} · {short(r.buyer)} · +{r.gap / 1e3:,.0f}k ₴" for r in pick_rows.itertuples()}
        pick = st.selectbox(t("Відкрити тендер із черги", "Open a tender from the queue"), [""] + list(labels),
                            format_func=lambda x: labels.get(x, "—"))
    else:
        pick = ""

    # ---------- the x-ray of one tender
    st.markdown("---")
    tid_in = st.text_input(t("ID тендера (32 символи з адреси API Prozorro)", "Tender ID (the 32-character id in the Prozorro API address)"),
                           value=pick or "")
    tid = (re.search(r"[0-9a-f]{32}", tid_in.lower()) or [None])[0] if tid_in else None
    if tid_in and not tid:
        st.warning(t("Потрібен 32-символьний ID (напр. з адреси public-api.prozorro.gov.ua/api/2.5/tenders/...).",
                     "Needs the 32-character id (e.g. from public-api.prozorro.gov.ua/api/2.5/tenders/...)."))
    if tid:
        with st.spinner(t("Робимо рентген...", "Running every check...")):
            bids = sql(f"""SELECT lot_id, event_date::DATE::STRING AS d, method, buyer_id, buyer_name, buyer_region, cpv,
                                  edrpou, bidder_name, amount, n_bidders, winner, award_amount
                           FROM {LB} WHERE tid = '{tid}' ORDER BY lot_id, amount""")
        if not len(bids):
            st.info(t("Цього тендера немає в даних про конкурентні лоти (можливо, без пропозицій або ще не оновлено).",
                      "This tender is not in the competitive-lot data (it may have no bids, or not be refreshed yet)."))
        else:
            bids["amount"] = pd.to_numeric(bids["amount"])
            firms = sorted(set(bids["edrpou"].dropna()))
            inl = ", ".join(repr(x) for x in firms) or "''"
            hd = bids.iloc[0]
            buyer_lbl = en_name(hd["buyer_name"]) if EN_DATA else hd["buyer_name"]
            st.markdown(f"#### {html.escape(str(buyer_lbl))}")
            st.markdown("".join([
                f'<span class="badge">{hd["d"]}</span>',
                f'<span class="badge">{html.escape(en_region(hd["buyer_region"]) if EN_DATA else str(hd["buyer_region"]))}</span>',
                f'<span class="badge">CPV {hd["cpv"]}</span>', f'<span class="badge">{hd["method"]}</span>',
                f'<span class="badge">{bids["lot_id"].nunique()} {t("лот(и)", "lot(s)")} · {len(firms)} {t("учасників", "bidders")}</span>',
                f'<a class="badge" href="{API}{tid}" target="_blank">Prozorro API ↗</a>']), unsafe_allow_html=True)

            # every lookup, bounded to this tender's bidders
            am = sql(f"SELECT code AS edrpou, COUNT(*) AS n, MAX(decision_date)::DATE::STRING AS last FROM {AMCU} "
                     f"WHERE code IN ({inl}) GROUP BY 1")
            own = sql(f"SELECT DISTINCT edrpou, party_norm, {PKEY} AS k FROM {OWN} WHERE edrpou IN ({inl})")
            own = own[own["k"].str.len() > 12] if len(own) else own
            kc = sql(f"SELECT {PKEY} AS k, COUNT(DISTINCT edrpou) AS n FROM {OWN} WHERE {PKEY} IN "
                     f"({', '.join(repr(k) for k in own['k'].unique()) or repr('')}) GROUP BY 1") if len(own) else pd.DataFrame(columns=["k", "n"])
            con = sql(f"SELECT DISTINCT edrpou, phone9, LOWER(email) AS email FROM {CON} WHERE tid = '{tid}'")
            vals = [v for v in set(con["phone9"].dropna()) | set(con["email"].dropna()) if str(v).strip()] if len(con) else []
            cu = sql(f"""SELECT v, COUNT(DISTINCT edrpou) AS n FROM (
                           SELECT phone9 AS v, edrpou FROM {CON} WHERE phone9 IN ({', '.join(lit(v) for v in vals)})
                           UNION ALL SELECT LOWER(email), edrpou FROM {CON} WHERE LOWER(email) IN ({', '.join(lit(v) for v in vals)}))
                         GROUP BY 1""") if vals else pd.DataFrame(columns=["v", "n"])
            pr = sql(f"SELECT firm_a, firm_b FROM {PAIRS} WHERE firm_a IN ({inl}) AND firm_b IN ({inl})")
            offi = sql(f"SELECT DISTINCT officer_name, officer_key FROM {OFF} WHERE tid = '{tid}'")
            mon = sql(f"""SELECT RAW_DATA:status::STRING AS status, RAW_DATA:dateCreated::DATE::STRING AS d,
                                 ARRAY_TO_STRING(COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()), ', ') AS codes
                          FROM PROZORRO.BRONZE.INCOMPLETE_RAW_DOZORRO_MONITORINGS WHERE RAW_DATA:tender_id::STRING = '{tid}'""")

            # links between bidders on this tender
            links = []
            kn = dict(zip(kc["k"], pd.to_numeric(kc["n"]))) if len(kc) else {}
            if len(own):
                for k, g in own.groupby("k"):
                    fs = sorted(set(g["edrpou"]))
                    if len(fs) >= 2 and kn.get(k, 99) <= 25:
                        links += [(x, y, "owner", g["party_norm"].iloc[0]) for i, x in enumerate(fs) for y in fs[i + 1:]]
            agents = set(cu.loc[pd.to_numeric(cu["n"]) > 5, "v"]) if len(cu) else set()
            if len(con):
                long_ = pd.concat([con[["edrpou", "phone9"]].rename(columns={"phone9": "v"}),
                                   con[["edrpou", "email"]].rename(columns={"email": "v"})]).dropna()
                long_ = long_[(long_["v"].astype(str).str.strip() != "") & ~long_["v"].isin(agents)]
                for v, g in long_.groupby("v"):
                    fs = sorted(set(g["edrpou"]))
                    links += [(x, y, "contact", v) for i, x in enumerate(fs) for y in fs[i + 1:]]
            for x, y in zip(pr["firm_a"], pr["firm_b"]):
                links.append((x, y, "pair", ""))
            stl = pd.read_csv(GOLD / "sole_trader_links.csv", dtype=str)
            stl = stl[stl["ea"].isin(firms) & stl["eb"].isin(firms)]
            links += [(x, y, "contact", "C17") for x, y in zip(stl["ea"], stl["eb"])]
            pairs_linked = {tuple(sorted((x, y))) for x, y, *_ in links}

            # successors, review priority, favoritism
            sf = successors()
            succ_of = {}
            if len(sf):
                for _, r_ in sf[sf["has_succ"].astype(str).str.lower() == "true"].iterrows():
                    for s_ in str(r_["successors"]).split(","):
                        if s_ in firms:
                            succ_of[s_] = r_["edrpou"]
            rs = review_scores()
            ties = {f_: int(round(rs.at[f_, "score"] / 25)) for f_ in firms if f_ in rs.index}
            bsf = pd.read_csv(GOLD / "buyer_supplier_favouritism.csv", dtype={"buyer_id": str, "edrpou": str},
                              usecols=["buyer_id", "edrpou", "favoured", "wins", "expected"])
            fav_b = bsf[(bsf["buyer_id"] == str(hd["buyer_id"])) & bsf["edrpou"].isin(firms)
                        & (bsf["favoured"].astype(str).str.lower() == "true")]
            ofv = pd.read_csv(GOLD / "officer_favoured.csv", dtype={"edrpou": str})
            okeys = {name_key(x) for x in offi["officer_name"]} if len(offi) else set()
            fav_o = ofv[ofv["officer_name"].map(name_key).isin(okeys) & ofv["edrpou"].isin(firms)]

            # cheapest bid lost, lot by lot (only lots where every bid is priced)
            lot_rows = []
            for lot, g in bids.groupby("lot_id"):
                w = g["winner"].dropna().iloc[0] if g["winner"].notna().any() else None
                priced = g["amount"].notna().sum() == len(g) and len(g) >= 2
                if w and priced and w in set(g["edrpou"]):
                    wa = float(g.loc[g["edrpou"] == w, "amount"].iloc[0]); mn = float(g["amount"].min())
                    lot_rows.append((lot, w, wa, mn, wa > mn))
            lost = [r_ for r_ in lot_rows if r_[4]]
            single = int((bids.groupby("lot_id")["n_bidders"].max() == 1).sum())

            c1, c2, c3, c4 = st.columns(4)
            tile(c1, "raised" if lost else ("clear" if lot_rows else "none"), t("Найдешевша програла", "Cheapest bid lost"),
                 t(f"{len(lost)} з {len(lot_rows)} лотів; +{sum(r_[2] - r_[3] for r_ in lost):,.0f} ₴",
                   f"{len(lost)} of {len(lot_rows)} lots; +{sum(r_[2] - r_[3] for r_ in lost):,.0f} ₴") if lot_rows
                 else t("немає лотів з цінами всіх учасників", "no lot with every bid priced"),
                 t("ДАСУ, перевірки 2020–24 рр.: незаконне відхилення у 6,4% завершених перевірок з цією ознакою (295 з 4 604) проти 0,07% без неї (3 з 4 518)",
                   "DASU, 2020-24 audits: unlawful rejection found in 6.4% of concluded audits with this sign (295 of 4,604) vs 0.07% without (3 of 4,518)"))
            tile(c2, "raised" if pairs_linked else "clear", t("Пов'язані учасники", "Linked bidders"),
                 t(f"{len(pairs_linked)} пар(и): спільний власник, телефон або e-mail",
                   f"{len(pairs_linked)} pair(s): shared owner, phone or email") if pairs_linked
                 else t("спільних власників і контактів немає", "no shared owner or contact"),
                 t("перевірка наперед: фірми зі спільним контактом із суперником до 2023 р. уперше покарані АМКУ з 2023 р. у 9,8% проти 3,3% (3,0x)", "forward test: firms sharing a contact with a rival before 2023 were first sanctioned by AMCU from 2023 at 9.8% vs 3.3% (3.0x)"))
            tile(c3, "raised" if len(am) else "clear", t("Історія АМКУ", "AMCU history"),
                 t(f"{len(am)} учасник(и) з рішеннями АМКУ", f"{len(am)} bidder(s) with AMCU decisions") if len(am)
                 else t("рішень АМКУ щодо учасників немає", "no AMCU decision against any bidder"),
                 t("після рішення перемоги падають на 94%; 29% продовжують подаватися",
                   "after a decision wins fall 94%; 29% keep bidding"))
            tile(c4, "raised" if succ_of else "clear", t("Фірма-наступник", "Successor firm"),
                 t(f"{len(succ_of)} учасник(и) пов'язані з покараною фірмою", f"{len(succ_of)} bidder(s) linked to a sanctioned firm")
                 if succ_of else t("наступників покараних фірм немає", "no successor of a sanctioned firm"),
                 t("покарані фірми відкривають нову 19,3% проти 8,2% (2,4x)", "sanctioned firms reopen under a new code 19.3% vs 8.2% (2.4x)"))
            c5, c6, c7, c8 = st.columns(4)
            tile(c5, "raised" if len(fav_b) else "clear", t("Фаворит замовника", "Buyer's favored supplier"),
                 t(f"{len(fav_b)} учасник(и) виграють у цього замовника понад очікування", f"{len(fav_b)} bidder(s) win here beyond expectation")
                 if len(fav_b) else t("немає", "none"),
                 t("перевірка наперед (2021–24): ДАСУ — переможця слід було відхилити у 28% проти 18% перевірок; незначуще з урахуванням кластерів замовників", "out of time (2021-24): DASU said the winner should have been rejected in 28% vs 18% of audits; not significant once buyers are clustered"))
            tile(c6, "raised" if len(fav_o) else ("clear" if len(offi) else "none"), t("Фаворит уповноваженої особи", "Officer's favored supplier"),
                 (t(f"{len(fav_o)} учасник(и)", f"{len(fav_o)} bidder(s)") if len(fav_o) else t("немає", "none"))
                 + f" · {', '.join(en_people(offi['officer_name'].astype(str))[:2]) if len(offi) else t('особу не вказано', 'no officer listed')}",
                 t("перевірка наперед (2021–24): 50% проти 25% перевірок, лише 28 перевірок", "out of time (2021-24): 50% vs 25% of audits, on only 28 audits"))
            mt = max(ties.values()) if ties else 0
            tile(c7, "raised" if mt >= 2 else ("watch" if mt == 1 else "clear"), t("Пріоритет перевірки", "Review priority"),
                 t(f"найвищий: {mt} з 4 зв'язків", f"highest: {mt} of 4 ties"),
                 t("2+ зв'язки: згодом покарані 13,2% проти 3,4% (3,9x)", "2+ ties: later sanctioned 13.2% vs 3.4% (3.9x)"))
            if len(mon):
                cod = ", ".join(x for x in mon["codes"] if x)
                st0 = str(mon['status'].iloc[0])
                done_clean = (not cod) and st0 in ("declined", "closed")      # concluded, no violation (P11 part 2, S2)
                tile(c8, "raised" if cod else ("clear" if done_clean else "watch"), t("Моніторинг ДАСУ", "DASU monitoring"),
                     f"{mon['d'].iloc[0]} · " + (t("завершено, порушень не виявлено", "concluded, no violation found") if done_clean else st0)
                     + (f" · {cod}" if cod else ""),
                     t("встановлено ДАСУ, не вирок", "found by DASU, not a conviction") if cod else
                     (t("лише перевірені ДАСУ етапи; не підтвердження чистоти", "covers only the stages DASU examined; not a clearance")
                      if done_clean else t("перевірку не завершено", "audit not concluded")))
            else:
                tile(c8, "none", t("Моніторинг ДАСУ", "DASU monitoring"), t("не перевірявся", "not audited"),
                     t("неперевірене не означає чисте", "unaudited is not the same as clean"))
            n_raised = sum([bool(lost), bool(pairs_linked), bool(len(am)), bool(succ_of), bool(len(fav_b)), bool(len(fav_o)), mt >= 2,
                            bool(len(mon) and any(mon["codes"]))])
            why(t(f"Сигналів: {n_raised} з 8. Це перелік причин придивитися, а не ймовірність корупції. "
                  + (f"{single} лот(и) з однією пропозицією: обмежена участь, а не доказ." if single else ""),
                  f"Checks raised: {n_raised} of 8. A list of reasons to look closer, not a probability of corruption. "
                  + (f"{single} lot(s) had a single bid: restricted participation, not proof." if single else "")))


            # the buyer's side: context, not a check, because concentration alone is not a red flag
            bdf = buyer_spend(str(hd["buyer_id"]))
            if len(bdf):
                lbl = t("Бік замовника", "The buyer's side")
                st.markdown(f"##### {lbl}")
                buyer_lens(st.columns(4), bdf, set(bids["winner"].dropna()))
                st.caption(t("Контекст, а не перевірка: концентрація буває природною монополією чи малими закупівлями. "
                             "Повний профіль замовника: вкладка 6.",
                             "Context, not a check: concentration can be a natural monopoly or a small buyer. "
                             "Full buyer profile: tab 6."))

            # bids, lot by lot
            bb = bids.copy()
            bb["name"] = en_names(bb["bidder_name"].astype(str)) if EN_DATA else bb["bidder_name"].astype(str)
            bb["lowest"] = bb.groupby("lot_id")["amount"].transform("min") == bb["amount"]
            bb["won"] = bb["edrpou"] == bb["winner"]
            lots_ = list(dict.fromkeys(bb["lot_id"]))[:8]
            bb = bb[bb["lot_id"].isin(lots_)]
            bb["row"] = [f"{short(n)} · {e}" + (f"  [{t('лот', 'lot')} {lots_.index(l_) + 1}]" if len(lots_) > 1 else "")
                         for n, e, l_ in zip(bb["name"], bb["edrpou"], bb["lot_id"])]
            colr = [S1 if w_ else (S2 if lo else "#4a4a46") for w_, lo in zip(bb["won"], bb["lowest"])]
            tags = [", ".join(x for x in [t("переможець", "winner") if w_ else "", t("найдешевша", "cheapest") if lo else "",
                                          t("АМКУ", "AMCU") if e in set(am["edrpou"]) else "", t("наступник", "successor") if e in succ_of else "",
                                          t("ФОП", "sole trader") if len(str(e)) == 10 else ""] if x)
                    for w_, lo, e in zip(bb["won"], bb["lowest"], bb["edrpou"])]
            fig = go.Figure(go.Bar(x=bb["amount"], y=bb["row"], orientation="h", marker=dict(color=colr, line=dict(color=SURF, width=2)),
                                   text=tags, textposition="outside", textfont=dict(color=INK2, size=11),
                                   hovertemplate="%{y}<br>%{x:,.0f} ₴<extra></extra>"))
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(title=t("пропозиція, ₴ (синій = переможець, помаранчевий = найдешевша, що програла)",
                                     "bid, ₴ (blue = winner, orange = cheapest that lost)"))
            st.plotly_chart(fig_base(fig, 120 + 34 * len(bb)).update_layout(showlegend=False), use_container_width=True,
                            config={"displayModeBar": False})

            # the links as a graph
            if links:
                nm = dict(zip(bids["edrpou"], bids["bidder_name"])) | dict(zip(bb["edrpou"], bb["name"]))
                nodes = [{"id": f_, "label": f"{short(nm.get(f_, f_))} · {f_}", "person": len(str(f_)) == 10,
                          "amcu": f_ in set(am["edrpou"])} for f_ in firms]
                edges = []
                for x, y, kind, via in links:
                    if kind == "owner":
                        pid = "p:" + name_key(via)
                        nodes.append({"id": pid, "label": en_people([str(via).replace(" КЕРІВНИК", "")])[0], "person": True, "amcu": False})
                        edges += [{"a": x, "b": pid, "kind": "owner"}, {"a": y, "b": pid, "kind": "owner"}]
                    else:
                        edges.append({"a": x, "b": y, "kind": kind})
                st.plotly_chart(network(pd.DataFrame(nodes).drop_duplicates("id"), pd.DataFrame(edges).drop_duplicates(),
                                        {"owner": (t("спільний засновник / керівник", "shared founder / director"), S1),
                                         "contact": (t("спільний телефон / e-mail", "shared phone / email"), S2),
                                         "pair": (t("пара з однією особою за реєстром", "register pair"), S3)}, 420),
                                use_container_width=True)
            with st.expander(t("Усі пропозиції", "Every bid")):
                en_b = dict(zip(bb["edrpou"], bb["name"]))
                st.dataframe(bids.assign(bidder_name=[en_b.get(e, n) for e, n in zip(bids["edrpou"], bids["bidder_name"])]
                                         if EN_DATA else bids["bidder_name"]), hide_index=True, use_container_width=True)


# ---------------------------------------------------------------- footer (every page)
# ================================================================ 11 for business
@st.cache_data(ttl=3600, show_spinner=False)
def money_scores() -> pd.DataFrame:
    f = GOLD / "money" / "collapse_scores_2025.csv"
    return pd.read_csv(f, dtype={"firm": str}).set_index("firm") if f.exists() else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def money_panel() -> pd.DataFrame:
    f = GOLD / "money" / "firm_year_panel.csv.gz"
    return pd.read_csv(f, dtype={"firm": str}, usecols=["firm", "y", "rev"]) if f.exists() else pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def money_results() -> dict:
    f = GOLD / "money" / "revenue_collapse_results.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


NEWCOMER_SQL = """
WITH l AS (SELECT buyer_id, lot_id, edrpou, amount, winner, event_date FROM {LB} {where}),
lots AS (SELECT lot_id, ANY_VALUE(buyer_id) AS b, MIN(amount) AS mn, COUNT(*) AS n, COUNT(amount) AS np,
                ANY_VALUE(winner) AS w, MIN(event_date) AS d
         FROM l GROUP BY 1 HAVING n >= 2 AND n = np AND ANY_VALUE(winner) IS NOT NULL),
ch AS (SELECT lots.lot_id, lots.b, l.edrpou AS c, lots.w, lots.d FROM l JOIN lots ON lots.lot_id = l.lot_id AND l.amount = lots.mn
       QUALIFY ROW_NUMBER() OVER (PARTITION BY lots.lot_id ORDER BY l.edrpou) = 1),
fw AS (SELECT buyer_id AS b, winner AS f, MIN(event_date) AS fw FROM {LB} {where} {and_} winner IS NOT NULL GROUP BY 1, 2)
SELECT IFF(fw.fw < ch.d, 'familiar', 'new') AS kind, COUNT(*) AS lots, AVG(IFF(ch.c <> ch.w, 1, 0)) AS lost
FROM ch LEFT JOIN fw ON fw.b = ch.b AND fw.f = ch.c GROUP BY 1
"""


@st.cache_data(ttl=86400, show_spinner=False)
def newcomer_penalty(buyer: str) -> pd.DataFrame:
    """How often the cheapest bid lost at this buyer (or nationally), by whether the cheapest firm had won there before."""
    if buyer and not re.fullmatch(r"\d{8}", buyer):
        return pd.DataFrame(columns=["kind", "lots", "lost"])
    where = f"WHERE buyer_id = '{buyer}'" if buyer else ""
    df = sql(NEWCOMER_SQL.format(LB=LB, where=where, and_="AND" if buyer else "WHERE"))
    for c_ in ("lots", "lost"):
        df[c_] = pd.to_numeric(df[c_])
    return df.set_index("kind")


@st.cache_data(ttl=3600, show_spinner=False)
def firm_buyers(firm: str) -> pd.DataFrame:
    """A company's public-contract money by buyer, 2023-2025."""
    if not re.fullmatch(r"\d{8}", firm or ""):
        return pd.DataFrame(columns=["b", "v", "d", "n"])
    df = sql(f"""SELECT PROCURER_EDRPOU AS b, SUM({AMT}) AS v,
                        SUM(IFF(PROCUREMENT_METHOD_TYPE IN ('reporting', 'negotiation', 'negotiation.quick'), {AMT}, 0)) AS d,
                        COUNT(*) AS n
                 FROM {GOLD_T}
                 WHERE WINNING_SUPPLIER_EDRPOU = '{firm}' AND STATUS NOT IN ('cancelled', 'unsuccessful')
                   AND YEAR(DATE_CREATED) BETWEEN 2023 AND 2025
                 GROUP BY 1 ORDER BY v DESC LIMIT 10""")
    for c_ in ("v", "d"):
        df[c_] = pd.to_numeric(df[c_]).fillna(0.0)
    return df


def company_code(label: str, key: str) -> str:
    v = st.text_input(label, key=key, placeholder=t("8 цифр ЄДРПОУ компанії", "the company's 8-digit EDRPOU")).strip()
    if v and not re.fullmatch(r"\d{8}", v):
        st.info(t("Лише компанії (8 цифр). Фізичні особи-підприємці є людьми, тож цей інструмент їх не оцінює.",
                  "Companies only (8 digits). Sole traders are people, so this tool does not score them."))
        return ""
    return v


SIG_TEXT = {
    "amcu_known": (t("Рішення АМКУ щодо змови", "AMCU bid-rigging decision"),
                   t("наступного року доходи впали на 80%+ у 55% таких компаній проти 29%", "next year's public revenue fell 80%+ for 55% of such firms vs 29%")),
    "owner_link": (t("Спільний власник із суперником", "Shares an owner with a rival"),
                   t("правовий ризик: обидві фірми згодом покарані АМКУ у 8,4 раза частіше", "legal risk: both firms later sanctioned by AMCU 8.4x as often")),
    "contact_link": (t("Спільний телефон або e-mail із суперником", "Shares a phone or email with a rival"),
                     t("правовий ризик: обидві покарані 20,4% проти 1,1%", "legal risk: both sanctioned 20.4% vs 1.1%")),
    "dasu_violation": (t("ДАСУ знайшла порушення у виграному тендері", "DASU found a violation on a tender it won"),
                       t("договір можуть змінити або розірвати", "the contract can be changed or terminated")),
}


with tabs[11]:
    st.markdown("### " + t("Для бізнесу: кредитори, гаранти, інвестори, страховики, учасники торгів",
                           "For business: lenders, guarantors, investors, insurers and bidders"))
    why(t("Ті самі дані, виміряні в грошах. Кожна перевірка стосується компанії, ніколи людини, і є приводом придивитися, "
          "а не кредитним рейтингом чи доказом порушення.",
          "The same data, measured in money. Every check is about a company, never a person, and is a reason to look, "
          "not a credit rating or proof of wrongdoing."))
    mr, sc = money_results(), money_scores()
    tool = st.radio(t("Інструмент", "Tool"), [t("Перевірка контрагента", "Counterparty check"),
                                             t("Брати участь чи ні", "Bid or no bid"),
                                             t("Ціна пропозиції", "Bid pricing"),
                                             t("Звіт due diligence", "Due-diligence report")], horizontal=True, key="biz_tool")

    if tool in ("Counterparty check", "Перевірка контрагента"):
        st.caption(t("Для кредиторів, гарантів і страховиків: чи може дохід компанії від публічних договорів обвалитися наступного року?",
                     "For lenders, guarantors and insurers: could this company's public-contract revenue collapse next year?"))
        firm = company_code(t("ЄДРПОУ компанії", "Company EDRPOU"), "biz_cp")
        if firm:
            if firm not in sc.index:
                st.info(t("Менше 1 млн ₴ публічних договорів у 2025 році, або коду немає в даних.",
                          "Under 1M UAH of public contracts in 2025, or the code is not in the data."))
            else:
                r_ = sc.loc[firm]
                nm = sql(f"SELECT ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou = '{firm}'")
                st.markdown(f"#### {html.escape(en_name(nm['name'].iloc[0]) if len(nm) and nm['name'].iloc[0] else firm)}")
                band = str(r_["band"])
                brate = mr.get("bands", {}).get(band, {}).get("collapse_rate", float("nan"))
                bword = {"high": t("високий (верхні 10%)", "high (top 10%)"), "elevated": t("підвищений (наступні 15%)", "elevated (next 15%)"),
                         "normal": t("звичайний", "normal")}[band]
                a, b, c_, d_ = st.columns(4)
                kpi(a, bword, t("рівень ризику", "risk band"),
                    t(f"у цьому рівні дохід падав на 80%+ у {brate:.0%} випадків", f"firms in this band lost 80%+ of public revenue {brate:.0%} of the time"))
                kpi(b, f"{r_['rev'] / 1e6:,.1f}M", t("дохід від публічних договорів, 2025", "public-contract revenue, 2025"),
                    (t(f"{(r_['rev'] / r_['rev_prev'] - 1):+.0%} до 2024", f"{(r_['rev'] / r_['rev_prev'] - 1):+.0%} vs 2024") if r_["rev_prev"] > 0
                     else t("нова у 2025", "new in 2025")))
                kpi(c_, f"{r_['top_share']:.0%}", t("частка найбільшого замовника", "largest buyer's share"),
                    t("залежність від одного замовника підвищує ризик", "dependence on one buyer raises the risk"))
                kpi(d_, f"{int(r_['n_contracts'])}", t("договорів у 2025", "contracts in 2025"), t("менше договорів, вищий ризик", "fewer contracts, higher risk"))
                hist = money_panel()
                hist = hist[hist["firm"] == firm]
                if len(hist):
                    fig = go.Figure(go.Bar(x=hist["y"], y=hist["rev"] / 1e6, marker_color=S1, hovertemplate="%{y:,.1f}M<extra></extra>"))
                    fig.update_yaxes(title=t("млн ₴", "M UAH")); fig.update_xaxes(dtick=1)
                    st.plotly_chart(fig_base(fig, 240), use_container_width=True)
                flags = [k for k in SIG_TEXT if int(r_[k]) == 1]
                if flags:
                    for k in flags:
                        st.markdown(f"- **{SIG_TEXT[k][0]}**: {SIG_TEXT[k][1]}")
                else:
                    st.markdown(t("Сигналів цілісності немає.", "No integrity signals."))
        bt = mr.get("backtest", {})
        if bt:
            with st.expander(t("Наскільки це працює", "How well this works")):
                f_ = bt["full"]; tt = f_["top10"]
                st.markdown(t(
                    f"Навчено на 2017-2022, перевірено на 2023-2024 ({bt['test_rows']:,} компанія-років). ROC AUC {f_['roc_auc']:.3f}. "
                    f"Верхні 10%: влучність {tt['precision']:.0%} проти {bt['test_base_rate']:.0%} загалом ({tt['lift']:.1f}x), "
                    f"повнота {tt['recall_tpr']:.0%}, F1 {tt['f1']:.3f}, хибні тривоги {tt['fpr']:.1%}. Сигнали цілісності додають лише "
                    f"{bt['auc_gain_full_vs_baseline']['mean']:+.3f} AUC: ризик доходу передусім бізнесовий.",
                    f"Trained on 2017-2022, tested once on 2023-2024 ({bt['test_rows']:,} company-years). ROC AUC {f_['roc_auc']:.3f}. "
                    f"Top 10%: precision {tt['precision']:.0%} against {bt['test_base_rate']:.0%} overall ({tt['lift']:.1f}x), recall "
                    f"{tt['recall_tpr']:.0%}, F1 {tt['f1']:.3f}, false positive rate {tt['fpr']:.1%}. The integrity signals add only "
                    f"{bt['auc_gain_full_vs_baseline']['mean']:+.3f} AUC: revenue risk is mostly a business risk; the links are a legal risk."))

    elif tool in ("Bid or no bid", "Брати участь чи ні"):
        st.caption(t("Для учасників торгів: чи варто готувати пропозицію цьому замовнику, якщо ви для нього нова фірма?",
                     "For bidders: is it worth preparing a bid for this buyer if it has never used you?"))
        bq = st.text_input(t("ЄДРПОУ замовника", "Buyer EDRPOU"), key="biz_buyer",
                           placeholder=t("напр. 02142359", "e.g. 02142359")).strip()
        if bq:
            nat = newcomer_penalty("")
            here = newcomer_penalty(bq)
            if not len(here):
                st.info(t("Немає конкурентних лотів з цінами всіх учасників для цього замовника.",
                          "No competitive lots with every bid priced for this buyer."))
            else:
                def rate(df, k):
                    return (float(df.at[k, "lost"]), int(df.at[k, "lots"])) if k in df.index else (float("nan"), 0)
                hn, hf, nn, nf = rate(here, "new"), rate(here, "familiar"), rate(nat, "new"), rate(nat, "familiar")
                a, b, c_ = st.columns(3)
                kpi(a, f"{hn[0]:.0%}<small> vs {hf[0]:.0%}</small>",
                    t("найдешевша пропозиція програла: нова фірма vs знайома", "cheapest bid lost: new firm vs familiar firm"),
                    t(f"{hn[1]:,} і {hf[1]:,} лотів у цього замовника", f"{hn[1]:,} and {hf[1]:,} lots at this buyer"))
                kpi(b, f"{nn[0]:.0%}<small> vs {nf[0]:.0%}</small>", t("те саме по Україні", "the same, nationally"),
                    t("усі конкурентні лоти з цінами", "all competitive lots with every bid priced"))
                gap_here, gap_nat = hn[0] - hf[0], nn[0] - nf[0]
                verdict = (t("штрафує нових більше за середнє", "penalizes newcomers more than average") if gap_here > gap_nat + 0.05
                           else t("приблизно як середнє", "about average") if gap_here > gap_nat - 0.05
                           else t("штрафує нових менше за середнє", "penalizes newcomers less than average"))
                kpi(c_, verdict, t("цей замовник", "this buyer"),
                    t("мало лотів: обережно з висновком", "few lots: treat with care") if min(hn[1], hf[1]) < 20 else "")
                bdf = buyer_spend(bq)
                if len(bdf):
                    buyer_lens(st.columns(3), bdf)
                why(t("Як читати: якщо ви нова фірма для цього замовника, закладайте нижчий шанс, ніж обіцяє сама ціна. "
                      "Ціна вирішує більшість перемог, але найдешевша нова фірма програє частіше. Шанс за кожної ціни і "
                      "найкращу ціну для вашої собівартості показує інструмент «Ціна пропозиції».",
                      "How to read it: if this buyer has never used you, budget for a lower chance than your price alone "
                      "suggests. Price decides most awards, but a cheapest newcomer loses more often. For the chance at each "
                      "price and the best price for your cost, use Bid pricing."))

    elif tool in ("Bid pricing", "Ціна пропозиції"):
        import bid_tool
        bid_tool.render(t, kpi, why, fig_base, lambda: conn().cursor(), GOLD / "bid" / "models",
                        {"S1": S1, "S2": S2, "MUTED": MUTED})

    else:
        st.caption(t("Для інвесторів: на чому тримається дохід компанії від публічних договорів?",
                     "For investors: what does this company's public-contract revenue rest on?"))
        firm = company_code(t("ЄДРПОУ компанії", "Company EDRPOU"), "biz_dd")
        if firm:
            nm = sql(f"SELECT ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou = '{firm}'")
            name_ = en_name(nm["name"].iloc[0]) if len(nm) and nm["name"].iloc[0] else firm
            st.markdown(f"#### {html.escape(str(name_))}")
            fb = firm_buyers(firm)
            hist = money_panel()
            hist = hist[hist["firm"] == firm]
            am = sql(f"SELECT COUNT(*) AS n, MAX(decision_date)::STRING AS last FROM {AMCU} WHERE code = '{firm}'").iloc[0]
            r_ = sc.loc[firm] if firm in sc.index else None
            lines = [f"# Due-diligence summary: {name_} ({firm})", "",
                     "A reason to look, not a credit rating or proof of wrongdoing. Public Prozorro, EDR, AMCU and DASU data.", ""]
            if len(fb):
                tot = fb["v"].sum()
                nmb = sql(f"SELECT edrpou, ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou IN ({', '.join(repr(x) for x in fb['b'])}) GROUP BY 1")
                fb = fb.merge(nmb, left_on="b", right_on="edrpou", how="left")
                bn = pd.Series(en_names(fb["name"].fillna("").astype(str)), index=fb.index)
                show = pd.DataFrame({t("Замовник", "Buyer"): bn.where(bn.str.len() > 0, fb["b"]), "EDRPOU": fb["b"],
                                     t("млн ₴", "M UAH"): (fb["v"] / 1e6).round(1),
                                     t("частка, %", "share, %"): (fb["v"] / tot * 100).round(1),
                                     t("без торгів, %", "direct, %"): (fb["d"] / fb["v"] * 100).round(0)})
                st.markdown(t("**Найбільші замовники, 2023-2025** (до 10)", "**Largest buyers, 2023-2025** (up to 10)"))
                st.dataframe(show, use_container_width=True, hide_index=True)
                lines += ["## Largest buyers, 2023-2025", "", "| Buyer | EDRPOU | M UAH | share % | direct % |", "|---|---|---|---|---|"]
                lines += [f"| {a_} | {b_} | {c2:,.1f} | {d2:.1f} | {e2:.0f} |" for a_, b_, c2, d2, e2 in show.itertuples(index=False)]
                lines += [""]
            if len(hist):
                lines += ["## Public-contract revenue by year (M UAH)", ""] + [f"- {int(y_)}: {v_ / 1e6:,.1f}" for y_, v_ in zip(hist["y"], hist["rev"])] + [""]
            lines += ["## Checks", "", f"- AMCU decisions naming the company: {int(am['n'])}" + (f" (latest {am['last']})" if int(am["n"]) else "")]
            if r_ is not None:
                lines += [f"- Revenue-collapse risk band for 2026: {r_['band']} (percentile {r_['percentile']:.0%})"]
                lines += [f"- {SIG_TEXT[k][0]}: {'yes' if int(r_[k]) else 'no'}" for k in SIG_TEXT]
            else:
                lines += ["- Under 1M UAH of public contracts in 2025: no risk band."]
            st.markdown("\n".join(lines[lines.index("## Checks"):]))
            st.download_button(t("Завантажити звіт (Markdown)", "Download the report (Markdown)"), "\n".join(lines),
                               file_name=f"due_diligence_{firm}.md", mime="text/markdown")


PAGE_FOOTER = t(
    "© 2026 Марк Крісчі (Mark Crisci). Усі права захищено. Власність автора, конфіденційно. Методи, код, аналіз і "
    "візуалізації не можна копіювати, поширювати, показувати чи використовувати без письмового дозволу автора. "
    "Публічні дані Prozorro, ЄДР, АМКУ, ДАСУ, НАЗК і судового реєстру залишаються під власними умовами.",
    "© 2026 Mark Crisci. All rights reserved. Proprietary and confidential. The methods, code, analysis and "
    "visualizations may not be copied, distributed, presented or used without the author's written permission. "
    "Public data from Prozorro, the EDR, AMCU, DASU, NAZK and the court register remains under its own terms.")
st.markdown(f'<div style="margin-top:40px;padding-top:12px;border-top:1px solid {LINE};color:{MUTED};'
            f'font-size:.76rem;line-height:1.5">{PAGE_FOOTER}</div>', unsafe_allow_html=True)

