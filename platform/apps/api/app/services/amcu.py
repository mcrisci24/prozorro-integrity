"""2 AMCU check: full Article 17 history for every bidder; do sanctions work; successor firms (console tab 2)."""
from __future__ import annotations

import pandas as pd

from app.core.privacy import Viewer
from app.data import gold
from app.data.sources import AMCU, CON, ENT, LB, OWN, PAIRS, PKEY
from app.data.sources import codes as parse_codes
from app.i18n import translate as tr
from app.services.common import anchor
from app.warehouse.snowflake import in_list, wh


def check(text: str, viewer: Viewer) -> dict:
    a = anchor()
    given = parse_codes(text)
    cs = given
    example = False
    if not cs:
        top = wh().cached(f"""SELECT l.edrpou, ANY_VALUE(l.bidder_name) AS name, COUNT(*) AS wins
                      FROM {LB} l JOIN {AMCU} d ON d.code = l.edrpou
                      WHERE l.winner = l.edrpou AND l.event_date BETWEEN d.decision_date AND DATEADD('year', 3, d.decision_date)
                      GROUP BY 1 ORDER BY 3 DESC LIMIT 8""", tag="amcu_examples")
        cs = list(top["edrpou"]) or ["00000000"]
        example = True
    p: dict = {}
    vals = in_list("c", cs, p)
    dd = wh().cached(f"""SELECT code AS edrpou, ANY_VALUE(firm_name) AS firm, decision_number, decision_date::DATE AS decision_date,
                        DATEADD('year', 3, decision_date)::DATE AS until, ANY_VALUE(court_outcome) AS court
                 FROM {AMCU} WHERE code IN ({vals}) GROUP BY 1, 3, 4, 5 ORDER BY 4""", p, tag="amcu_decisions")
    ww = wh().cached(f"""SELECT edrpou, event_date::DATE AS date, award_amount, buyer_name FROM {LB}
                 WHERE winner = edrpou AND edrpou IN ({vals}) AND event_date >= '2018-01-01'""", p, tag="amcu_wins")
    if viewer.en:
        if len(dd):
            dd["firm"] = tr.names(dd["firm"], True)
        if len(ww):
            ww["buyer_name"] = tr.names(ww["buyer_name"], True)
    ww["award_amount"] = pd.to_numeric(ww["award_amount"])
    # a win is "inside" when it falls within any of the firm's own three-year windows
    wins = []
    for code, g in dd.groupby("edrpou"):
        w = ww[ww["edrpou"] == code]
        lo = pd.to_datetime(g["decision_date"], errors="coerce")
        hi = pd.to_datetime(g["until"], errors="coerce")
        for r in w.itertuples(index=False):
            d_ = pd.Timestamp(r.date)
            inside = bool(((lo <= d_) & (d_ <= hi)).any())
            wins.append({"edrpou": code, "date": r.date, "award_amount": r.award_amount, "buyer_name": r.buyer_name,
                         "inside": inside})
    firms = []
    for code, g in dd.groupby("edrpou", sort=False):
        hi = pd.to_datetime(g["until"], errors="coerce")
        firms.append({"edrpou": code, "firm": g["firm"].iloc[0], "windows": g[["decision_number", "decision_date", "until", "court"]]
                      .to_dict("records"), "inside_now": bool((hi >= pd.Timestamp(a)).any()),
                      "until_max": str(hi.max().date()) if hi.notna().any() else None})
    people = None
    if given:
        people = links_to_sanctioned(given, viewer)
    return {"anchor": a, "codes": cs, "example": example, "firms": firms, "wins": wins, "decisions": dd.to_dict("records"),
            "people": people}


def links_to_sanctioned(cs: list[str], viewer: Viewer) -> dict:
    """The people and contacts behind the bidders: founders/directors, phone/email and shared-owner pairs
    that lead to a sanctioned firm (C19 E: the Article 17 check should cover people and contacts)."""
    a = anchor()
    p: dict = {}
    vals2 = in_list("c", cs, p)
    ppl = wh().cached(f"""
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
            GROUP BY 1, 2 ORDER BY last_decision DESC""", p, tag="amcu_people_links")
    if len(ppl):
        ppl["inside_window"] = pd.to_datetime(ppl["until"]) >= pd.Timestamp(a)
        if viewer.en:
            ppl["linked_name"] = tr.names(ppl["linked_name"], True)
    return {"rows": ppl.to_dict("records"), "bidders": int(ppl["bidder"].nunique()) if len(ppl) else 0,
            "bidders_inside": int(ppl.loc[ppl["inside_window"], "bidder"].nunique()) if len(ppl) else 0}


def sanction_effect() -> dict:
    se = gold.read("sanction_effect_cells.csv")
    order_s = ["never sanctioned", "before its decision", "within 3 years after", "over 3 years after"]
    g = se[se["lowest"] == 1].groupby("status")[["bids", "wins"]].sum().reindex(order_s)
    bars = [{"status": s, "bids": int(g.loc[s, "bids"]), "wins": int(g.loc[s, "wins"]),
             "win_rate": float(g.loc[s, "wins"] / g.loc[s, "bids"])} for s in order_s]
    out = {"bars": bars, "successor_comparison": None}
    if gold.exists("successor_comparison.csv"):
        sc = gold.read("successor_comparison.csv")
        sizes = ["smallest", "small", "large", "largest"]
        out["successor_comparison"] = [
            {"grp": grp, "sizes": [{"size": s, "with_successor": float(sc[(sc["grp"] == grp) & (sc["size"] == s)]["with_successor"].iloc[0]),
                                    "firms": int(sc[(sc["grp"] == grp) & (sc["size"] == s)]["firms"].iloc[0])} for s in sizes]}
            for grp in ("never sanctioned", "sanctioned at exit")]
    return out


def successor_list(q: str, viewer: Viewer) -> dict:
    sfl = gold.successors()
    if not len(sfl):
        return {"rows": [], "total": 0}
    sfl = sfl[sfl["successors"].fillna("").str.strip().ne("") & sfl["successors"].ne("nan")]
    view = sfl[["edrpou", "name", "anchor", "wins_before", "wins_after", "n_succ", "successors", "succ_wins_after",
                "succ_wins_old_buyers", "by_owner", "by_contact", "by_name"]].copy()
    if viewer.en:
        view["name"] = tr.names(view["name"], True)
    total = len(view)
    if q:
        view = view[view.astype(str).apply(lambda r: r.str.contains(q, case=False, regex=False)).any(axis=1)]
    return {"rows": view.to_dict("records"), "total": total}
