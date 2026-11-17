"""7 Subcontracting: where the work goes after the win (console tab 7)."""
from __future__ import annotations

import pandas as pd

from app.core.privacy import Viewer, person
from app.data.sources import ENT, LB, is_person_code, short
from app.i18n import translate as tr
from app.warehouse.snowflake import in_list, wh


def subcontracting(viewer: Viewer) -> dict:
    ed = wh().cached(f"""WITH w AS (SELECT DISTINCT tid, lot_id, edrpou AS w, sub_details FROM {LB}
                            WHERE winner = edrpou AND sub_details IS NOT NULL),
                 e AS (SELECT w.tid, w.lot_id, w.w, f.value::STRING AS s FROM w,
                              LATERAL FLATTEN(input => REGEXP_SUBSTR_ALL(w.sub_details, '[0-9]+')) f
                       WHERE LENGTH(f.value::STRING) IN (8, 10) AND f.value::STRING <> w.w
                         AND (f.value::STRING IN (SELECT edrpou FROM {ENT}) OR f.value::STRING IN (SELECT DISTINCT edrpou FROM {LB})))
                 SELECT e.w, e.s, COUNT(DISTINCT e.tid || e.lot_id) AS lots,
                        MAX(IFF(r.edrpou IS NOT NULL, 1, 0)) AS rival_same_lot
                 FROM e LEFT JOIN {LB} r ON r.tid = e.tid AND r.lot_id = e.lot_id AND r.edrpou = e.s
                 GROUP BY 1, 2""", tag="subcontracting")
    ed["lots"] = pd.to_numeric(ed["lots"])
    ed["rival_same_lot"] = pd.to_numeric(ed["rival_same_lot"])
    mids = set(ed["w"]) & set(ed["s"])
    chain = ed[ed["s"].isin(mids) | ed["w"].isin(mids)].sort_values("lots", ascending=False).head(36)
    allc = sorted(set(chain["w"]) | set(chain["s"]))
    nodes, links = [], []
    if allc:
        p: dict = {}
        nm = wh().cached(f"SELECT edrpou, ANY_VALUE(bidder_name) AS n FROM {LB} WHERE edrpou IN ({in_list('c', allc, p)}) GROUP BY 1",
                         p, tag="sub_names")
        nmd = dict(zip(nm["edrpou"], nm["n"]))
        miss = [x for x in allc if x not in nmd]
        if miss:
            p2: dict = {}
            en = wh().cached(f"SELECT edrpou, name FROM {ENT} WHERE edrpou IN ({in_list('m', miss, p2)})", p2, tag="sub_names_ent")
            nmd.update(dict(zip(en["edrpou"], en["name"])))
        if viewer.en:
            nmd = dict(zip(nmd, tr.names(list(nmd.values()), True)))
        for x in allc:
            raw = nmd.get(x, x)
            lab = short(person(raw, viewer) if is_person_code(x) else raw)
            nodes.append({"id": x, "label": lab, "sole_trader": is_person_code(x), "middle": x in mids})
        links = [{"source": r.w, "target": r.s, "lots": int(r.lots), "rival_same_lot": bool(r.rival_same_lot)}
                 for r in chain.itertuples(index=False)]
    return {"nodes": nodes, "links": links,
            "kpis": {"links": int(len(ed)), "sole_trader_subs": int((ed["s"].str.len() == 10).sum()), "middle_firms": len(mids),
                     "named_rival": int(ed["rival_same_lot"].sum())}}
