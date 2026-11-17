"""6 Favouritism: who keeps choosing whom beyond expectation, and the buyer's side (console tab 6)."""
from __future__ import annotations

from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import ENT, LB, is_person_code, short
from app.i18n import translate as tr
from app.services.common import buyer_lens, buyer_spend
from app.warehouse.snowflake import in_list, wh

# The buyer-side study's figures, shown as reported in the console with our checks alongside (tagged in the UI)
BUYER_SIDE = {
    "kpis": {"median_hhi": 2067, "share_above_2500": 0.395, "favoured_not_concentrated": [279, 290]},
    "excess_hhi": [{"group": "central", "value": 365}, {"group": "municipal_enterprises", "value": 1181},
                   {"group": "city_councils", "value": 1228}],
    "channels": [
        {"key": "reject_cheaper_rival", "favoured": "10.35%", "ordinary": "12.24%", "verdict": "rejected, 0.85x"},
        {"key": "direct_award_over_200k", "favoured": "38.73%", "ordinary": "26.16%", "verdict": "confirmed, 1.48x"},
        {"key": "linked_losing_rival", "favoured": "0.110%", "ordinary": "0.064%", "verdict": "confirmed, 1.73x"},
    ],
}


def favouritism(level: str, q: str, viewer: Viewer) -> dict:
    officer = level == "officer"
    if officer:
        f = gold.officer_favoured().copy()
        who_o = [person(x, viewer) for x in tr.people(f["officer_name"].astype(str), viewer.en)]
        who_b = tr.names(f["main_buyer_name"].astype(str), viewer.en)
        f["who"] = [f"{o} · {b_[:40]}" for o, b_ in zip(who_o, who_b)]
        f["officer_name"] = who_o
    else:
        bsf = gold.buyer_supplier_favouritism()
        f = bsf[bsf["favoured"].astype(str).str.lower() == "true"].copy()
        f["who"] = [x[:60] for x in tr.names(f["buyer_name"].astype(str), viewer.en)]
    if q:
        f = f[f.astype(str).apply(lambda r: r.str.contains(q, case=False, regex=False)).any(axis=1)]
    f["excess"] = f["wins"] - f["expected"]
    top = f.sort_values("excess", ascending=False).head(22)
    rows = []
    if len(top):
        p: dict = {}
        sup = wh().cached(f"SELECT edrpou, ANY_VALUE(bidder_name) AS supplier FROM {LB} WHERE edrpou IN "
                          f"({in_list('e', top['edrpou'], p)}) GROUP BY 1", p, tag="fav_supplier_names")
        top = top.merge(sup, on="edrpou", how="left")
        top["supplier"] = tr.names(top["supplier"].astype(str), viewer.en)
        top["supplier"] = [person(s, viewer) if is_person_code(e) else s for s, e in zip(top["supplier"], top["edrpou"])]
        top["row"] = top["who"].map(short).str[:58] + " → " + top["supplier"].map(short)
        rows = top[["row", "who", "supplier", "edrpou", "wins", "expected", "ratio", "bids"]].to_dict("records")
    keep = [c for c in f.columns if c not in ("par", "par_else")]
    return {"level": level, "top": rows, "all": f[keep].to_dict("records"), "n": int(len(f))}


def buyer_profile(buyer: str, viewer: Viewer) -> dict:
    bdf = buyer_spend(buyer)
    if not len(bdf):
        return {"buyer": buyer, "lens": None, "suppliers": []}
    top = bdf.head(8).copy()
    p: dict = {}
    nm = wh().cached(f"SELECT edrpou, ANY_VALUE(name) AS name FROM {ENT} WHERE edrpou IN ({in_list('s', top['sup'], p)}) GROUP BY 1",
                     p, tag="buyer_supplier_names")
    top = top.merge(nm, left_on="sup", right_on="edrpou", how="left")
    names = top["name"].fillna("").astype(str)
    names = tr.names(names, viewer.en)
    sup = []
    for n, r in zip(names, top.itertuples(index=False)):
        label = n if n else r.sup
        sup.append({"supplier": person(label, viewer) if is_person_code(r.sup) else label, "edrpou": r.sup,
                    "m_uah": round(r.v / 1e6, 1), "share": round(r.share * 100, 1),
                    "direct": round(r.d / r.v * 100, 0) if r.v else None, "contracts": int(r.n)})
    return {"buyer": buyer, "lens": buyer_lens(bdf), "suppliers": sup}
