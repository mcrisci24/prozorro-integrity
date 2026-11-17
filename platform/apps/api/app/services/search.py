"""Universal search: a tender id, an EDRPOU/RNOKPP code, a company or buyer name, or a person's name."""
from __future__ import annotations

import re

from app.core.privacy import Viewer, person
from app.data.sources import CODE, ENT, LB, TENDER_ID, is_person_code
from app.i18n import translate as tr
from app.warehouse.snowflake import wh


def search(q: str, viewer: Viewer, limit: int = 8) -> dict:
    q = (q or "").strip()
    out: list[dict] = []
    if not q:
        return {"q": q, "results": out}
    m = TENDER_ID.search(q.lower())
    if m:
        tid = m.group(0)
        df = wh().cached(f"""SELECT ANY_VALUE(buyer_name) AS buyer, MIN(event_date)::DATE::STRING AS d,
                                    COUNT(DISTINCT lot_id) AS lots, COUNT(DISTINCT edrpou) AS bidders
                             FROM {LB} WHERE tid = %(t)s""", {"t": tid}, tag="search_tid")
        r = df.iloc[0] if len(df) else None
        out.append({"kind": "tender", "ref": tid, "label": tid,
                    "detail": (f"{tr.name(r['buyer'], viewer.en)} · {r['d']} · {int(r['bidders'] or 0)} bidders"
                               if r is not None and r["buyer"] else "not in the competitive-lot data"),
                    "found": bool(r is not None and r["buyer"])})
        return {"q": q, "results": out}
    codes = CODE.findall(q)
    if codes:
        c = codes[0]
        ent = wh().cached(f"SELECT name FROM {ENT} WHERE edrpou = %(c)s LIMIT 1", {"c": c}, tag="search_code_ent")
        s = wh().cached(f"""SELECT COUNT(*) AS bids, COUNT_IF(winner = edrpou) AS wins, ANY_VALUE(bidder_name) AS nm
                            FROM {LB} WHERE edrpou = %(c)s""", {"c": c}, tag="search_code_bids").iloc[0]
        b = wh().cached(f"SELECT COUNT(DISTINCT tid) AS n, ANY_VALUE(buyer_name) AS nm FROM {LB} WHERE buyer_id = %(c)s",
                        {"c": c}, tag="search_code_buyer").iloc[0]
        nm = ent.iloc[0]["name"] if len(ent) else (s["nm"] or b["nm"] or c)
        nm = tr.name(nm, viewer.en)
        if is_person_code(c):
            nm = person(nm, viewer)
        if int(s["bids"] or 0) or len(ent):
            out.append({"kind": "company", "ref": c, "label": nm, "detail": f"{int(s['bids'] or 0):,} bids · {int(s['wins'] or 0):,} wins",
                        "found": True})
        if int(b["n"] or 0):
            out.append({"kind": "buyer", "ref": c, "label": tr.name(b["nm"], viewer.en),
                        "detail": f"{int(b['n']):,} tenders as buyer", "found": True})
        if not out:
            out.append({"kind": "company", "ref": c, "label": c, "detail": "no record", "found": False})
        return {"q": q, "results": out}
    if len(q) < 3:
        return {"q": q, "results": out}
    pat = "%" + re.sub(r"[%_\\]", "", q) + "%"
    firms = wh().cached(f"""SELECT edrpou, ANY_VALUE(bidder_name) AS nm, COUNT(*) AS bids FROM {LB}
                            WHERE bidder_name ILIKE %(p)s GROUP BY 1 ORDER BY 3 DESC LIMIT %(n)s""",
                        {"p": pat, "n": int(limit)}, tag="search_firm_name")
    for r in firms.itertuples(index=False):
        lab = tr.name(r.nm, viewer.en)
        out.append({"kind": "company", "ref": r.edrpou, "label": person(lab, viewer) if is_person_code(r.edrpou) else lab,
                    "detail": f"{int(r.bids):,} bids", "found": True})
    buyers = wh().cached(f"""SELECT buyer_id, ANY_VALUE(buyer_name) AS nm, COUNT(DISTINCT tid) AS n FROM {LB}
                             WHERE buyer_name ILIKE %(p)s GROUP BY 1 ORDER BY 3 DESC LIMIT %(n)s""",
                         {"p": pat, "n": int(limit)}, tag="search_buyer_name")
    for r in buyers.itertuples(index=False):
        out.append({"kind": "buyer", "ref": r.buyer_id, "label": tr.name(r.nm, viewer.en), "detail": f"{int(r.n):,} tenders",
                    "found": True})
    if viewer.personal_data and len(q.split()) >= 2 and re.search(r"[А-ЯІЇЄҐа-яіїєґ]", q):
        out.append({"kind": "person", "ref": q.upper(), "label": q.upper(), "detail": "search the registers for this person",
                    "found": True})
    return {"q": q, "results": out}
