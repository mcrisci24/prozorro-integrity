"""1 Linked bidders: shared owner, phone or email on one lot (console tab 1)."""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from app.core.privacy import Viewer, person
from app.data.sources import AMCU_F, API, CON, IND_SQL, LB, OWN, PKEY, is_person_code
from app.i18n import translate as tr
from app.services.common import anchor
from app.warehouse.snowflake import wh


def components(nodes: list[dict], edges: list[dict], min_comp: int = 1, max_nodes: int = 400) -> tuple[list, list]:
    """The console's network() filter: keep clusters of >= min_comp nodes, largest first, up to max_nodes.
    Adds a 'comp' index to every node so the client can lay clusters out as a gallery."""
    g = nx.Graph()
    g.add_nodes_from(n["id"] for n in nodes)
    g.add_edges_from((e["a"], e["b"]) for e in edges)
    keep = None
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
        else:
            keep = None
    comp_of = {}
    for i, c in enumerate(sorted(nx.connected_components(g), key=len, reverse=True)):
        for x in c:
            comp_of[x] = i
    deg = dict(g.degree())
    nn = [{**n, "comp": comp_of.get(n["id"], 0), "degree": deg.get(n["id"], 0)} for n in nodes if keep is None or n["id"] in keep]
    ee = [e for e in edges if keep is None or (e["a"] in keep and e["b"] in keep)]
    return nn, ee


def linked(days: int, industry: str, viewer: Viewer) -> dict:
    a = anchor()
    ind_where = "" if industry == "all" else f" AND {IND_SQL[industry]}"
    q = f"""
    WITH l AS (SELECT * FROM {LB} WHERE event_date >= DATEADD('day', -%(days)s, %(anchor)s::DATE){ind_where}),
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
    df = wh().cached(q, {"days": int(days), "anchor": a}, tag="linked_bidders")
    for c in ("shared_owner", "same_phone", "same_email", "amcu_a", "amcu_b"):
        df[c] = df[c].astype(bool)
    df["award_amount"] = pd.to_numeric(df["award_amount"])
    if viewer.en and len(df):
        for col in ("buyer_name", "name_a", "name_b"):
            df[col] = tr.names(df[col], True)
        df["buyer_region"] = [tr.region(x, True) for x in df["buyer_region"]]
    for col, code in (("name_a", "code_a"), ("name_b", "code_b")):
        df[col] = [person(n, viewer) if is_person_code(c) else n for n, c in zip(df[col], df[code])]
    kpis = {"lots": int(df[["tid", "lot_id"]].drop_duplicates().shape[0]) if len(df) else 0,
            "shared_owner": int(df["shared_owner"].sum()) if len(df) else 0,
            "shared_contact": int((df["same_phone"] | df["same_email"]).sum()) if len(df) else 0,
            "both_amcu": int((df["amcu_a"] & df["amcu_b"]).sum()) if len(df) else 0}
    nodes, edges = [], []
    if len(df):
        df["why"] = np.select([df["shared_owner"], df["same_phone"], df["same_email"]], ["owner", "phone", "email"], "")
        fp = df.drop_duplicates(["code_a", "code_b"])
        nd = pd.concat([fp[["code_a", "name_a", "amcu_a"]].set_axis(["id", "label", "amcu"], axis=1),
                        fp[["code_b", "name_b", "amcu_b"]].set_axis(["id", "label", "amcu"], axis=1)]).drop_duplicates("id")
        nodes = [{"id": r.id, "label": f"{r.label} · {r.id}", "person": is_person_code(r.id), "amcu": bool(r.amcu)}
                 for r in nd.itertuples(index=False)]
        edges = [{"a": r.code_a, "b": r.code_b, "kind": r.why} for r in fp.itertuples(index=False)]
        nodes, edges = components(nodes, edges, min_comp=3)
        df["prozorro"] = API + df["tid"]
    return {"anchor": a, "days": days, "industry": industry, "kpis": kpis, "graph": {"nodes": nodes, "edges": edges},
            "rows": df.to_dict("records")}
