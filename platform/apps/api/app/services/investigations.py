"""Company, buyer and bidder-pair investigations: the same building blocks as the Tender X-ray, pivoted
on a different entity. Each block reuses a section's logic; nothing here is a new metric."""
from __future__ import annotations

import pandas as pd

from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import AMCU, AMCU_F, COVER, ENT, LB, OFF, PAIRS, is_person_code
from app.i18n import translate as tr
from app.services import favouritism, priority, registers
from app.warehouse.snowflake import wh


def _recent_tenders(where: str, params: dict, viewer: Viewer, tag: str) -> list[dict]:
    df = wh().cached(f"""SELECT tid, MIN(event_date)::DATE::STRING AS d, ANY_VALUE(buyer_name) AS buyer, ANY_VALUE(buyer_id) AS buyer_id,
                                ANY_VALUE(cpv) AS cpv, COUNT(DISTINCT edrpou) AS bidders, MAX(IFF(winner = edrpou, 1, 0)) AS won,
                                MAX(award_amount) AS award
                         FROM {LB} WHERE {where} GROUP BY tid ORDER BY d DESC LIMIT 40""", params, tag=tag)
    if viewer.en and len(df):
        df["buyer"] = tr.names(df["buyer"], True)
    df["award"] = pd.to_numeric(df["award"])
    return df.to_dict("records")


def company(code: str, viewer: Viewer) -> dict:
    out = registers.entity(code, viewer)
    out["review_priority"] = priority.company(code)
    dd = wh().cached(f"""SELECT decision_number, decision_date::DATE::STRING AS decision_date,
                                DATEADD('year', 3, decision_date)::DATE::STRING AS until, ANY_VALUE(court_outcome) AS court
                         FROM {AMCU} WHERE code = %(c)s GROUP BY 1, 2, 3 ORDER BY 2""", {"c": code}, tag="company_amcu")
    out["amcu_decisions"] = dd.to_dict("records")
    bsf = gold.buyer_supplier_favouritism()
    fb = bsf[(bsf["edrpou"] == code) & (bsf["favoured"].astype(str).str.lower() == "true")]
    out["favoured_by_buyers"] = [{"buyer_id": r.buyer_id, "buyer_name": tr.name(r.buyer_name, viewer.en), "wins": r.wins,
                                  "expected": r.expected, "ratio": r.ratio} for r in fb.itertuples(index=False)]
    ofv = gold.officer_favoured()
    fo = ofv[ofv["edrpou"] == code]
    out["favoured_by_officers"] = [{"officer": person(tr.people([r.officer_name], viewer.en)[0], viewer),
                                    "buyer": tr.name(r.main_buyer_name, viewer.en), "wins": r.wins, "expected": r.expected,
                                    "ratio": r.ratio} for r in fo.itertuples(index=False)]
    out["recent_tenders"] = _recent_tenders("tid IN (SELECT tid FROM " + LB + " WHERE edrpou = %(c)s)", {"c": code}, viewer,
                                            "company_tenders")
    for t in out["recent_tenders"]:
        t["won"] = None   # recomputed below for this firm specifically
    wins = wh().cached(f"SELECT DISTINCT tid FROM {LB} WHERE edrpou = %(c)s AND winner = edrpou", {"c": code}, tag="company_wins")
    won = set(wins["tid"])
    for t in out["recent_tenders"]:
        t["won"] = t["tid"] in won
    return out


def buyer(code: str, viewer: Viewer) -> dict:
    hd = wh().cached(f"""SELECT ANY_VALUE(buyer_name) AS name, ANY_VALUE(buyer_region) AS region, COUNT(DISTINCT tid) AS tenders,
                                COUNT(DISTINCT edrpou) AS suppliers_bidding, MIN(event_date)::DATE::STRING AS first,
                                MAX(event_date)::DATE::STRING AS last
                         FROM {LB} WHERE buyer_id = %(b)s""", {"b": code}, tag="buyer_head").iloc[0]
    prof = favouritism.buyer_profile(code, viewer)
    bsf = gold.buyer_supplier_favouritism()
    fav = bsf[(bsf["buyer_id"] == code) & (bsf["favoured"].astype(str).str.lower() == "true")].copy()
    if len(fav):
        fav["supplier"] = fav["edrpou"]
    offi = wh().cached(f"""SELECT officer_name, COUNT(DISTINCT tid) AS tenders, MIN(tender_date)::DATE::STRING AS first,
                                  MAX(tender_date)::DATE::STRING AS last
                           FROM {OFF} WHERE buyer_id = %(b)s GROUP BY 1 ORDER BY 2 DESC LIMIT 25""", {"b": code}, tag="buyer_officers")
    officers = [{"officer": person(tr.people([r.officer_name], viewer.en)[0], viewer), "tenders": int(r.tenders),
                 "first": r.first, "last": r.last} for r in offi.itertuples(index=False)]
    return {"kind": "buyer", "code": code, "name": tr.name(hd["name"], viewer.en) if hd["name"] else code,
            "region": tr.region(hd["region"], viewer.en), "tenders": int(hd["tenders"] or 0),
            "suppliers_bidding": int(hd["suppliers_bidding"] or 0), "first": hd["first"], "last": hd["last"],
            "lens": prof["lens"], "suppliers": prof["suppliers"],
            "favoured": fav[["edrpou", "wins", "expected", "ratio", "q"]].to_dict("records") if len(fav) else [],
            "officers": officers,
            "recent_tenders": _recent_tenders("buyer_id = %(b)s", {"b": code}, viewer, "buyer_tenders")}


def pair(a: str, b: str, viewer: Viewer) -> dict:
    a, b = sorted((a, b))
    W = wh()
    p = {"a": a, "b": b}
    cov = W.cached(f"""SELECT firm_a, firm_b, n_shared, share_just_two, asymmetry, wins_a, wins_b FROM {COVER}
                       WHERE (firm_a = %(a)s AND firm_b = %(b)s) OR (firm_a = %(b)s AND firm_b = %(a)s)""", p, tag="pair_cover")
    own = W.cached(f"""SELECT COUNT(*) AS n FROM {PAIRS} WHERE (firm_a = %(a)s AND firm_b = %(b)s) OR (firm_a = %(b)s AND firm_b = %(a)s)""",
                   p, tag="pair_owner").iloc[0]
    am = W.cached(f"SELECT edrpou FROM {AMCU_F} WHERE edrpou IN (%(a)s, %(b)s)", p, tag="pair_amcu")
    ent = W.cached(f"SELECT edrpou, name FROM {ENT} WHERE edrpou IN (%(a)s, %(b)s)", p, tag="pair_names")
    met = W.cached(f"""SELECT x.tid, x.lot_id, x.event_date::DATE::STRING AS d, x.buyer_name, x.n_bidders, x.winner,
                              x.amount AS amount_a, y.amount AS amount_b
                       FROM {LB} x JOIN {LB} y ON y.tid = x.tid AND y.lot_id = x.lot_id
                       WHERE x.edrpou = %(a)s AND y.edrpou = %(b)s ORDER BY d DESC LIMIT 300""", p, tag="pair_lots")
    lk = gold.sole_trader_links()
    contact = bool(((lk["ea"] == a) & (lk["eb"] == b)).any() or ((lk["ea"] == b) & (lk["eb"] == a)).any())
    names = dict(zip(ent["edrpou"], tr.names(ent["name"], viewer.en)))
    names = {k: (person(v, viewer) if is_person_code(k) else v) for k, v in names.items()}
    if viewer.en and len(met):
        met["buyer_name"] = tr.names(met["buyer_name"], True)
    wins_a = int((met["winner"] == a).sum()) if len(met) else 0
    wins_b = int((met["winner"] == b).sum()) if len(met) else 0
    return {"kind": "pair", "a": a, "b": b, "name_a": names.get(a, a), "name_b": names.get(b, b),
            "cover": cov.to_dict("records")[0] if len(cov) else None, "shared_owner": bool(int(own["n"] or 0)),
            "shared_contact": contact, "amcu": sorted(am["edrpou"]), "lots": met.to_dict("records"),
            "met": {"lots": int(len(met)), "wins_a": wins_a, "wins_b": wins_b,
                    "only_two": int((pd.to_numeric(met["n_bidders"]) == 2).sum()) if len(met) else 0}}
