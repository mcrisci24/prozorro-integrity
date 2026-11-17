"""5 Registers: one entity, every register (console tab 5). Companies by EDRPOU, people by full name."""
from __future__ import annotations

import re

import pandas as pd

from app.core.jsonx import BadInput
from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import AMCU, AMCU_F, ENT, LB, OFF, OWN, PKEY, is_person_code
from app.data.sources import codes as parse_codes
from app.i18n import translate as tr
from app.warehouse.snowflake import in_list, wh


def entity(c: str, viewer: Viewer) -> dict:
    W = wh()
    ent = W.cached(f"SELECT name, reg_date::STRING AS reg_date, stan FROM {ENT} WHERE edrpou = %(c)s", {"c": c}, tag="reg_entity")
    own = W.cached(f"SELECT DISTINCT role, party_norm, {PKEY} AS k FROM {OWN} WHERE edrpou = %(c)s", {"c": c}, tag="reg_owners")
    keys = [k for k in own["k"].unique() if len(k) > 12]
    if keys:
        p: dict = {}
        okey = PKEY.replace("party_norm", "o.party_norm")
        others = W.cached(f"""SELECT DISTINCT o.edrpou, e.name, {okey} AS k, (f.edrpou IS NOT NULL) AS amcu
                             FROM {OWN} o LEFT JOIN {ENT} e ON e.edrpou = o.edrpou LEFT JOIN {AMCU_F} f ON f.edrpou = o.edrpou
                             WHERE {okey} IN ({in_list('k', keys, p)}) LIMIT 80""", p, tag="reg_other_companies")
    else:
        others = pd.DataFrame(columns=["edrpou", "name", "k", "amcu"])
    am = W.cached(f"SELECT COUNT(*) AS n, MAX(decision_date)::STRING AS last FROM {AMCU} WHERE code = %(c)s", {"c": c},
                  tag="reg_amcu").iloc[0]
    bids = W.cached(f"""SELECT COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins, SUM(IFF(winner = edrpou, award_amount, 0)) AS won,
                                  COUNT(DISTINCT buyer_id) AS buyers FROM {LB} WHERE edrpou = %(c)s""", {"c": c},
                    tag="reg_bids").iloc[0]
    name = tr.name(ent["name"].iloc[0], viewer.en) if len(ent) else c
    if is_person_code(c):
        name = person(name, viewer)
    if viewer.en and len(others):
        others["name"] = tr.names(others["name"], True)
    badges = {"registered": ent["reg_date"].iloc[0][:10] if len(ent) and ent["reg_date"].iloc[0] else None,
              "status": ent["stan"].iloc[0] if len(ent) else None,
              "amcu_n": int(am["n"] or 0), "amcu_last": str(am["last"])[:10] if am["last"] else None,
              "successors": [], "successor_of": [], "review_ties": None}
    sf = gold.successors()
    if len(sf):
        mine = sf[sf["edrpou"] == c]
        if len(mine) and str(mine.iloc[0]["successors"]).strip() not in ("", "nan", "None"):
            badges["successors"] = [x for x in str(mine.iloc[0]["successors"]).split(",") if x]
        parents = sf[sf["successors"].fillna("").str.split(",").apply(lambda xs: c in xs)]
        badges["successor_of"] = list(parents["edrpou"].head(8))
    rs = gold.review_scores()
    if c in rs.index:
        badges["review_ties"] = int(round(rs.at[c, "score"] / 25))
    nodes = [{"id": c, "label": f"{name} · {c}", "person": False, "amcu": bool(int(am["n"] or 0)), "kind": "focus"}]
    edges = []
    people = []
    for _, x in own.drop_duplicates("k").iterrows():
        lab = person(tr.people([x["party_norm"].replace(" КЕРІВНИК", "")], viewer.en)[0], viewer)
        nodes.append({"id": "p:" + x["k"], "label": lab, "person": True, "amcu": False, "kind": "person"})
        edges.append({"a": c, "b": "p:" + x["k"], "kind": "role"})
        people.append({"name": lab, "role": x["role"], "key": x["k"] if viewer.personal_data else None})
    for _, x in others.iterrows():
        if x["edrpou"] != c:
            nodes.append({"id": x["edrpou"], "label": f"{x['name']} · {x['edrpou']}", "person": False, "amcu": bool(x["amcu"]),
                          "kind": "company"})
            edges.append({"a": "p:" + x["k"], "b": x["edrpou"], "kind": "other"})
    seen, nu = set(), []
    for n in nodes:
        if n["id"] not in seen:
            seen.add(n["id"])
            nu.append(n)
    return {"kind": "company", "code": c, "name": name, "badges": badges,
            "kpis": {"bids": int(bids["bids"] or 0), "wins": int(bids["wins"] or 0), "won": float(bids["won"] or 0),
                     "buyers": int(bids["buyers"] or 0)},
            "people": people, "graph": {"nodes": nu, "edges": edges},
            "other_companies": others[others["edrpou"] != c].drop(columns=["k"]).to_dict("records")}


def person_lookup(q: str, viewer: Viewer) -> dict:
    if not viewer.personal_data:
        raise PermissionError("person search needs the personal-data permission (plan and role)")
    k = re.sub(r"[^А-ЯІЇЄҐA-Z]", "", q.upper())
    if len(k) < 6:
        raise BadInput("enter a full name (surname, first name, patronymic)")
    okey = PKEY.replace("party_norm", "o.party_norm")
    W = wh()
    comp = W.cached(f"""SELECT DISTINCT o.edrpou, e.name, (f.edrpou IS NOT NULL) AS amcu FROM {OWN} o
                       LEFT JOIN {ENT} e ON e.edrpou = o.edrpou LEFT JOIN {AMCU_F} f ON f.edrpou = o.edrpou
                       WHERE {okey} = %(k)s LIMIT 60""", {"k": k}, tag="reg_person_companies")
    offi = W.cached(f"""SELECT o.buyer_id, ANY_VALUE(l.buyer_name) AS buyer, COUNT(DISTINCT o.tid) AS tenders,
                              MIN(o.tender_date)::DATE AS first, MAX(o.tender_date)::DATE AS last
                       FROM {OFF} o LEFT JOIN (SELECT DISTINCT buyer_id, buyer_name FROM {LB}) l ON l.buyer_id = o.buyer_id
                       WHERE o.officer_key = %(k)s GROUP BY 1 ORDER BY 3 DESC""", {"k": k}, tag="reg_person_officer")
    conv = pd.DataFrame()
    if gold.exists("court_named_convictions.csv"):
        cc = gold.read("court_named_convictions.csv", dtype=str)
        conv = cc[cc["person"].fillna("").map(lambda s: re.sub(r"[^А-ЯІЇЄҐA-Z]", "", s.upper())) == k].copy()
    if viewer.en:
        if len(comp):
            comp["name"] = tr.names(comp["name"], True)
        if len(offi):
            offi["buyer"] = tr.names(offi["buyer"], True)
        if len(conv):
            conv["person"] = tr.people(conv["person"], True)
            if "offenseName" in conv:
                m = tr.text(list(conv["offenseName"].dropna()), True)
                conv["offenseName"] = [m.get(x, x) for x in conv["offenseName"]]
    label = tr.people([q.upper()], viewer.en)[0]
    offi["tenders"] = pd.to_numeric(offi["tenders"]) if len(offi) else offi.get("tenders")
    nodes = [{"id": "me", "label": label, "person": True, "amcu": bool(len(conv)), "kind": "focus"}]
    edges = []
    for _, x in comp.iterrows():
        nodes.append({"id": x["edrpou"], "label": f"{x['name']} · {x['edrpou']}", "person": False, "amcu": bool(x["amcu"]),
                      "kind": "company"})
        edges.append({"a": "me", "b": x["edrpou"], "kind": "owns"})
    for _, x in offi.head(25).iterrows():
        nodes.append({"id": "b:" + str(x["buyer_id"]), "label": f"{x['buyer']} ({x['tenders']})", "person": False, "amcu": False,
                      "kind": "buyer"})
        edges.append({"a": "me", "b": "b:" + str(x["buyer_id"]), "kind": "officer"})
    return {"kind": "person", "query": q.upper(), "label": label, "companies": comp.to_dict("records"),
            "officer_at": offi.to_dict("records"), "convictions": conv.fillna("").to_dict("records"),
            "badges": {"companies": int(len(comp)), "officer_tenders": int(offi["tenders"].sum()) if len(offi) else 0,
                       "convictions": int(len(conv))},
            "graph": {"nodes": nodes, "edges": edges}}


def lookup(q: str, viewer: Viewer) -> dict:
    cs = parse_codes(q)
    return entity(cs[0], viewer) if cs else person_lookup(q, viewer)
