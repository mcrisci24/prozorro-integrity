"""Overview: where linked bidders compete, price vs familiarity, war-critical industries (console tab 0 + hero)."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import IND_UK, LB, PAIRS, region_name, region_xy
from app.i18n import translate as tr
from app.warehouse.snowflake import in_list, wh

_DIGITS = re.compile(r"^\d{8,10}$")


def contact_pairs_values() -> str:
    """Contact-linked pairs from data/gold/sole_trader_links.csv as a SQL VALUES list.
    Codes are validated as 8-10 digit strings before they are inlined (they come from our own gold file)."""
    lk = gold.sole_trader_links()
    rows = [(a, b) for a, b in zip(lk["ea"], lk["eb"]) if _DIGITS.match(str(a)) and _DIGITS.match(str(b))]
    return ", ".join(f"('{a}', '{b}')" for a, b in rows)


def regional() -> tuple[pd.DataFrame, pd.DataFrame]:
    v = contact_pairs_values()
    reg = wh().cached(f"""
    WITH cp AS (SELECT column1 AS a, column2 AS b FROM VALUES {v}
                UNION SELECT firm_a, firm_b FROM {PAIRS}),
    lots AS (SELECT DISTINCT x.tid, x.lot_id, x.buyer_region
             FROM {LB} x JOIN {LB} y ON y.tid = x.tid AND y.lot_id = x.lot_id AND x.edrpou <> y.edrpou
             JOIN cp ON cp.a = x.edrpou AND cp.b = y.edrpou),
    allr AS (SELECT buyer_region, COUNT(DISTINCT tid || lot_id) AS all_lots FROM {LB} GROUP BY 1)
    SELECT a.buyer_region, a.all_lots, COUNT(DISTINCT l.tid || l.lot_id) AS linked_lots
    FROM allr a LEFT JOIN lots l ON l.buyer_region = a.buyer_region GROUP BY 1, 2""", tag="overview_regional")
    mon = wh().cached(f"""
    WITH cp AS (SELECT column1 AS a, column2 AS b FROM VALUES {v}
                UNION SELECT firm_a, firm_b FROM {PAIRS})
    SELECT DATE_TRUNC('month', x.event_date)::DATE AS m, COUNT(DISTINCT x.tid || x.lot_id) AS lots
    FROM {LB} x JOIN {LB} y ON y.tid = x.tid AND y.lot_id = x.lot_id
    JOIN cp ON cp.a = x.edrpou AND cp.b = y.edrpou GROUP BY 1 ORDER BY 1""", tag="overview_monthly")
    for c in ("all_lots", "linked_lots"):
        reg[c] = pd.to_numeric(reg[c])
    mon["lots"] = pd.to_numeric(mon["lots"])
    return reg, mon


def overview(viewer: Viewer) -> dict:
    reg, mon = regional()
    r = reg.copy()
    r["xy"] = r["buyer_region"].map(region_xy)
    r = r.dropna(subset=["xy"])
    r["region"] = r["buyer_region"].map(region_name)
    r = r.groupby(r["xy"].astype(str)).agg(region=("region", "first"), xy=("xy", "first"),
                                           all_lots=("all_lots", "sum"), linked_lots=("linked_lots", "sum")).reset_index(drop=True)
    tot_l, tot_a = r["linked_lots"].sum(), r["all_lots"].sum()
    r["ratio"] = (r["linked_lots"] / max(tot_l, 1)) / (r["all_lots"] / max(tot_a, 1))
    regions = [{"region": x.region, "region_en": tr.region(x.region, True), "lat": x.xy[0], "lon": x.xy[1],
                "all_lots": int(x.all_lots), "linked_lots": int(x.linked_lots), "ratio": float(x.ratio)}
               for x in r.itertuples(index=False)]

    arcs = []
    if gold.exists("officer_follow_cases.csv"):
        f = gold.read("officer_follow_cases.csv", dtype=str)
        f = f[f["same_phone"].str.lower() == "true"]
        ids = sorted(set(f["from_buyer"]) | set(f["to_buyer"]))
        if ids:
            p: dict = {}
            b = wh().cached(f"SELECT buyer_id, ANY_VALUE(buyer_region) AS region, ANY_VALUE(buyer_name) AS name FROM {LB} "
                            f"WHERE buyer_id IN ({in_list('b', ids, p)}) GROUP BY 1", p, tag="overview_arc_buyers")
            bi = b.set_index("buyer_id")
            names = dict(zip(bi.index, tr.names(bi["name"], viewer.en)))
            for _, x in f.iterrows():
                if x["from_buyer"] in bi.index and x["to_buyer"] in bi.index:
                    a_ = region_xy(bi.at[x["from_buyer"], "region"], x["from_buyer"])
                    b_ = region_xy(bi.at[x["to_buyer"], "region"], x["to_buyer"])
                    if a_ and b_:
                        arcs.append({"src": [a_[1], a_[0]], "dst": [b_[1], b_[0]],
                                     "officer": person(tr.people([x["officer_name"]], viewer.en)[0], viewer),
                                     "from": names.get(x["from_buyer"]), "to": names.get(x["to_buyer"]),
                                     "from_id": x["from_buyer"], "to_id": x["to_buyer"]})

    cells = gold.read("buyer_favouritism_cells.csv", dtype={"known": str})
    order = ["0", "1-2", "3-9", "10+"]
    heat = []
    for per in ("prewar", "war"):
        for low in (1, 0):
            g = cells[(cells["period"] == per) & (cells["lowest"] == low)].groupby("known")[["bids", "wins"]].sum()
            heat.append({"period": per, "lowest": low,
                         "values": [float(g.loc[k, "wins"] / g.loc[k, "bids"]) if k in g.index else None for k in order],
                         "bids": [int(g.loc[k, "bids"]) if k in g.index else 0 for k in order]})

    ci = gold.read("critical_industries.csv").copy()
    ci["cat"] = ci["cat"].replace({"defence and security": "defense and security"})   # the file's British key
    ci["vis"] = ci["lots"] - ci["masked"]
    ci["linked_k"] = 1000 * ci["linked"] / ci["vis"].clip(lower=1)
    ci = ci[ci["cat"] != "other"]
    order_c = ci[ci["period"] == "war"].sort_values("linked_k")["cat"].tolist()
    inds = []
    for c in order_c:
        row = {"cat": c, "cat_uk": IND_UK.get(c, c)}
        for per in ("prewar", "war"):
            g = ci[(ci["period"] == per) & (ci["cat"] == c)]
            row[per] = float(g["linked_k"].iloc[0]) if len(g) else None
        inds.append(row)

    m = mon.copy()
    m["m"] = pd.to_datetime(m["m"])
    m = m[m["m"] >= "2020-01-01"]
    return {
        "kpis": {"linked_lots": int(reg["linked_lots"].sum())},
        "regions": regions, "arcs": arcs,
        "monthly": [{"m": d.strftime("%Y-%m-%d"), "lots": int(v)} for d, v in zip(m["m"], m["lots"])],
        "heatmap": {"known": order, "rows": heat},
        "industries": inds,
    }


def _np(o):
    return o.item() if isinstance(o, np.generic) else o
