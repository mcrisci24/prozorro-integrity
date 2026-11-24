"""Tender X-ray: every console check run together on one tender.

A faithful port of tab 10 of analysis/dashboard/app.py. Each check returns a state
(raised / watch / clear / none) and the numbers behind it; the user-facing sentences and the
validation evidence under each check live in the frontend dictionary, in both languages.
Nothing here is a probability of corruption (project rule 1)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from app.core.jsonx import BadInput
from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import (
    AMCU,
    API,
    CON,
    IND_SQL,
    LB,
    MONITORINGS,
    OFF,
    OWN,
    PAIRS,
    PKEY,
    TENDER_ID,
    is_person_code,
    name_key,
    short,
)
from app.i18n import translate as tr
from app.services.common import anchor, buyer_lens, buyer_spend
from app.warehouse.snowflake import in_list, wh

CHECKS = ["cheapest_lost", "linked_bidders", "amcu_history", "successor", "buyer_favored", "officer_favored",
          "review_priority", "dasu_monitoring"]


def queue(days: int, industry: str, viewer: Viewer) -> dict:
    """Lots where the cheapest bid lost, in the last `days` before the anchor (console: cheapest_lost_queue)."""
    days = int(days)
    flt = f"AND {IND_SQL[industry]}" if industry in IND_SQL else ""
    a = anchor()
    base = f"""
    WITH l AS (
      SELECT tid, lot_id, ANY_VALUE(event_date)::DATE AS d, ANY_VALUE(buyer_name) AS buyer, ANY_VALUE(buyer_region) AS region,
             ANY_VALUE(cpv) AS cpv, ANY_VALUE(n_bidders) AS nb, ANY_VALUE(winner) AS winner,
             MAX(IFF(edrpou = winner, bidder_name, NULL)) AS winner_name, MAX(IFF(edrpou = winner, amount, NULL)) AS w,
             MIN(amount) AS m, MIN_BY(bidder_name, amount) AS cheapest_name, MIN_BY(edrpou, amount) AS cheapest,
             COUNT(amount) AS na
      FROM {LB} WHERE event_date >= DATEADD(day, -%(days)s, %(anchor)s::DATE) AND n_bidders >= 2
           AND winner IS NOT NULL {flt}
      GROUP BY 1, 2 HAVING na = nb)"""
    p = {"days": days, "anchor": a}
    q = wh().cached(base + " SELECT *, w - m AS gap, w / NULLIF(m, 0) - 1 AS prem FROM l WHERE w > m ORDER BY gap DESC LIMIT 400",
                    p, tag="xray_queue")
    tot = wh().cached(base + " SELECT COUNT(*) AS lots, COUNT_IF(w > m) AS lost, SUM(IFF(w > m, w - m, 0)) AS gap FROM l",
                      p, tag="xray_queue_totals").iloc[0]
    for c in ("gap", "prem", "w", "m", "nb"):
        q[c] = pd.to_numeric(q[c])
    if viewer.en and len(q):
        for c in ("buyer", "winner_name", "cheapest_name"):
            q[c] = tr.names(q[c].astype(str), True)
        q["region"] = [tr.region(x, True) for x in q["region"]]
    q["buyer_short"] = q["buyer"].map(short)
    q["winner_short"] = q["winner_name"].map(short)
    q["cheapest_short"] = q["cheapest_name"].map(short)
    return {"anchor": a, "days": days, "industry": industry,
            "totals": {"lots": int(tot["lots"] or 0), "lost": int(tot["lost"] or 0), "gap": float(tot["gap"] or 0)},
            "rows": q.to_dict("records")}


def xray(tid_in: str, viewer: Viewer) -> dict | None:
    m = TENDER_ID.search((tid_in or "").lower())
    if not m:
        raise BadInput("needs the 32-character Prozorro tender id")
    tid = m.group(0)
    W = wh()
    bids = W.cached(f"""SELECT lot_id, event_date::DATE::STRING AS d, method, buyer_id, buyer_name, buyer_region, cpv,
                               edrpou, bidder_name, amount, n_bidders, winner, award_amount
                        FROM {LB} WHERE tid = %(tid)s ORDER BY lot_id, amount""", {"tid": tid}, tag="xray_bids")
    if not len(bids):
        return None
    bids["amount"] = pd.to_numeric(bids["amount"])
    bids["award_amount"] = pd.to_numeric(bids["award_amount"])
    bids["n_bidders"] = pd.to_numeric(bids["n_bidders"])
    firms = sorted(set(bids["edrpou"].dropna()))
    hd = bids.iloc[0]

    p: dict = {}
    inl = in_list("f", firms, p)
    pp: dict = {}
    il_a = in_list("a", firms, pp)
    # the lookups are independent of each other: run them concurrently on the connection pool
    jobs = {
        "am": (f"SELECT code AS edrpou, COUNT(*) AS n, MAX(decision_date)::DATE::STRING AS last FROM {AMCU} "
               f"WHERE code IN ({inl}) GROUP BY 1", p, "xray_amcu"),
        "own": (f"SELECT DISTINCT edrpou, party_norm, {PKEY} AS k FROM {OWN} WHERE edrpou IN ({inl})", p, "xray_owners"),
        "con": (f"SELECT DISTINCT edrpou, phone9, LOWER(email) AS email FROM {CON} WHERE tid = %(tid)s", {"tid": tid},
                "xray_contacts"),
        "pr": (f"SELECT firm_a, firm_b FROM {PAIRS} WHERE firm_a IN ({il_a}) AND firm_b IN ({il_a})", pp, "xray_pairs"),
        "offi": (f"SELECT DISTINCT officer_name, officer_key FROM {OFF} WHERE tid = %(tid)s", {"tid": tid}, "xray_officers"),
        "mon": (f"""SELECT RAW_DATA:status::STRING AS status, RAW_DATA:dateCreated::DATE::STRING AS d,
                          ARRAY_TO_STRING(COALESCE(RAW_DATA:conclusion:violationType, ARRAY_CONSTRUCT()), ', ') AS codes
                   FROM {MONITORINGS} WHERE RAW_DATA:tender_id::STRING = %(tid)s""", {"tid": tid}, "xray_monitoring"),
    }
    with ThreadPoolExecutor(max_workers=len(jobs) + 1) as ex:
        fut = {k: ex.submit(W.cached, sql, prm, tag=tag) for k, (sql, prm, tag) in jobs.items()}
        spend = ex.submit(buyer_spend, str(hd["buyer_id"]))
        res = {k: f.result() for k, f in fut.items()}
        spend_df = spend.result()
    am, own, con, pr, offi, mon = (res[k] for k in ("am", "own", "con", "pr", "offi", "mon"))
    own = own[own["k"].str.len() > 12] if len(own) else own
    # second wave: how common each owner key and contact is (depends on the first wave)
    second = {}
    if len(own):
        pk: dict = {}
        second["kc"] = (f"SELECT {PKEY} AS k, COUNT(DISTINCT edrpou) AS n FROM {OWN} WHERE {PKEY} IN "
                        f"({in_list('k', own['k'].unique(), pk)}) GROUP BY 1", pk, "xray_owner_counts")
    vals = [v for v in set(con["phone9"].dropna()) | set(con["email"].dropna()) if str(v).strip()] if len(con) else []
    if vals:
        pv: dict = {}
        vl = in_list("v", vals, pv)
        second["cu"] = (f"""SELECT v, COUNT(DISTINCT edrpou) AS n FROM (
                           SELECT phone9 AS v, edrpou FROM {CON} WHERE phone9 IN ({vl})
                           UNION ALL SELECT LOWER(email), edrpou FROM {CON} WHERE LOWER(email) IN ({vl}))
                         GROUP BY 1""", pv, "xray_contact_counts")
    if second:
        with ThreadPoolExecutor(max_workers=len(second)) as ex:
            fut = {k: ex.submit(W.cached, sql, prm, tag=tag) for k, (sql, prm, tag) in second.items()}
            res2 = {k: f.result() for k, f in fut.items()}
    else:
        res2 = {}
    kc = res2.get("kc", pd.DataFrame(columns=["k", "n"]))
    cu = res2.get("cu", pd.DataFrame(columns=["v", "n"]))

    # ---- links between the bidders on this tender
    links: list[tuple] = []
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
    stl = gold.sole_trader_links()
    stl = stl[stl["ea"].isin(firms) & stl["eb"].isin(firms)]
    links += [(x, y, "contact", "C17") for x, y in zip(stl["ea"], stl["eb"])]
    pairs_linked = sorted({tuple(sorted((x, y))) for x, y, *_ in links})

    # ---- successors, review priority, favoritism
    sf = gold.successors()
    succ_of: dict[str, str] = {}
    if len(sf):
        for _, r_ in sf[sf["has_succ"].astype(str).str.lower() == "true"].iterrows():
            for s_ in str(r_["successors"]).split(","):
                if s_ in firms:
                    succ_of[s_] = r_["edrpou"]
    rs = gold.review_scores()
    ties = {f_: int(round(rs.at[f_, "score"] / 25)) for f_ in firms if f_ in rs.index}
    bsf = gold.buyer_supplier_favoritism()
    fav_b = bsf[(bsf["buyer_id"] == str(hd["buyer_id"])) & bsf["edrpou"].isin(firms)
                & (bsf["favored"].astype(str).str.lower() == "true")][["buyer_id", "edrpou", "favored", "wins", "expected"]]
    ofv = gold.officer_favored()
    okeys = {name_key(x) for x in offi["officer_name"]} if len(offi) else set()
    fav_o = ofv[ofv["officer_name"].map(name_key).isin(okeys) & ofv["edrpou"].isin(firms)]

    # ---- cheapest bid lost, lot by lot (only lots where every bid is priced)
    lot_rows = []
    for lot, g in bids.groupby("lot_id"):
        w = g["winner"].dropna().iloc[0] if g["winner"].notna().any() else None
        priced = g["amount"].notna().sum() == len(g) and len(g) >= 2
        if w and priced and w in set(g["edrpou"]):
            wa = float(g.loc[g["edrpou"] == w, "amount"].iloc[0])
            mn = float(g["amount"].min())
            lot_rows.append({"lot_id": lot, "winner": w, "winning": wa, "cheapest": mn, "lost": wa > mn, "gap": wa - mn})
    lost = [r_ for r_ in lot_rows if r_["lost"]]
    single = int((bids.groupby("lot_id")["n_bidders"].max() == 1).sum())
    mt = max(ties.values()) if ties else 0
    mon_codes = ", ".join(x for x in mon["codes"] if x) if len(mon) else ""

    checks = [
        {"key": "cheapest_lost", "state": "raised" if lost else ("clear" if lot_rows else "none"),
         "n": len(lost), "of": len(lot_rows), "amount": sum(r_["gap"] for r_ in lost)},
        {"key": "linked_bidders", "state": "raised" if pairs_linked else "clear", "n": len(pairs_linked)},
        {"key": "amcu_history", "state": "raised" if len(am) else "clear", "n": int(len(am))},
        {"key": "successor", "state": "raised" if succ_of else "clear", "n": len(succ_of)},
        {"key": "buyer_favored", "state": "raised" if len(fav_b) else "clear", "n": int(len(fav_b))},
        {"key": "officer_favored", "state": "raised" if len(fav_o) else ("clear" if len(offi) else "none"),
         "n": int(len(fav_o)), "officers": [person(tr.people([x], viewer.en)[0], viewer) for x in offi["officer_name"].astype(str)][:2]},
        {"key": "review_priority", "state": "raised" if mt >= 2 else ("watch" if mt == 1 else "clear"), "n": mt, "of": 4},
        ({"key": "dasu_monitoring",
          # raised: a violation code; clear: concluded with no violation (declined, closed); watch: not concluded
          "state": "raised" if mon_codes else ("clear" if str(mon["status"].iloc[0]) in ("declined", "closed") else "watch"),
          "date": mon["d"].iloc[0],
          "status": mon["status"].iloc[0], "codes": mon_codes} if len(mon)
         else {"key": "dasu_monitoring", "state": "none"}),
    ]
    n_raised = sum([bool(lost), bool(pairs_linked), bool(len(am)), bool(succ_of), bool(len(fav_b)), bool(len(fav_o)),
                    mt >= 2, bool(len(mon) and any(mon["codes"]))])

    # ---- names (English data switch) and the bid table
    en = viewer.en
    name_map = dict(zip(bids["edrpou"], bids["bidder_name"].astype(str)))
    if en:
        name_map = dict(zip(name_map, tr.names(list(name_map.values()), True)))
    name_map = {k: (person(v, viewer) if is_person_code(k) else v) for k, v in name_map.items()}
    amcu_set = set(am["edrpou"])
    lots_order = list(dict.fromkeys(bids["lot_id"]))
    bids["lowest"] = bids.groupby("lot_id")["amount"].transform("min") == bids["amount"]
    bids["won"] = bids["edrpou"] == bids["winner"]
    bid_rows = []
    for r in bids.itertuples(index=False):
        tags = [t for t, on in (("winner", r.won), ("cheapest", r.lowest), ("amcu", r.edrpou in amcu_set),
                                ("successor", r.edrpou in succ_of), ("sole_trader", is_person_code(r.edrpou))) if on]
        bid_rows.append({"lot_id": r.lot_id, "lot_index": lots_order.index(r.lot_id) + 1, "edrpou": r.edrpou,
                         "name": name_map.get(r.edrpou, r.bidder_name), "short": short(name_map.get(r.edrpou, r.bidder_name)),
                         "amount": None if pd.isna(r.amount) else float(r.amount),
                         "award_amount": None if pd.isna(r.award_amount) else float(r.award_amount),
                         "n_bidders": None if pd.isna(r.n_bidders) else int(r.n_bidders),
                         "winner": r.winner, "won": bool(r.won), "lowest": bool(r.lowest), "tags": tags,
                         "review_ties": ties.get(r.edrpou)})

    # ---- the links as a graph (owners become person nodes)
    nodes = [{"id": f_, "label": f"{short(name_map.get(f_, f_))} · {f_}", "person": is_person_code(f_),
              "amcu": f_ in amcu_set, "kind": "bidder"} for f_ in firms]
    edges = []
    link_rows = []
    for x, y, kind, via in links:
        shown_via = via
        if kind == "owner":
            nm = str(via).replace(" КЕРІВНИК", "")
            label = person(tr.people([nm], en)[0], viewer)
            pid = "p:" + name_key(via)
            nodes.append({"id": pid, "label": label, "person": True, "amcu": False, "kind": "person"})
            edges += [{"a": x, "b": pid, "kind": "owner"}, {"a": y, "b": pid, "kind": "owner"}]
            shown_via = label
        else:
            edges.append({"a": x, "b": y, "kind": kind})
            if kind == "contact" and via != "C17" and not viewer.personal_data:
                shown_via = "shared contact"     # phone numbers and e-mails are personal data too
        link_rows.append({"a": x, "b": y, "kind": kind, "via": shown_via})
    seen, nodes_u = set(), []
    for n in nodes:
        if n["id"] not in seen:
            seen.add(n["id"])
            nodes_u.append(n)
    edges_u = [dict(t) for t in {tuple(sorted(e.items())) for e in edges}]

    buyer = buyer_lens(spend_df, set(bids["winner"].dropna()))
    return {
        "tender": {"tid": tid, "date": hd["d"], "method": hd["method"], "buyer_id": str(hd["buyer_id"]),
                   "buyer_name": tr.name(hd["buyer_name"], en), "buyer_region": tr.region(hd["buyer_region"], en),
                   "cpv": hd["cpv"], "n_lots": int(bids["lot_id"].nunique()), "n_bidders": len(firms),
                   "prozorro_url": API + tid},
        "checks": checks, "n_raised": int(n_raised), "n_checks": len(CHECKS), "single_bid_lots": single,
        "lots": lot_rows, "bids": bid_rows, "links": link_rows,
        "graph": {"nodes": nodes_u, "edges": edges_u},
        "amcu": am.to_dict("records"),
        "successors": [{"bidder": k, "sanctioned_parent": v} for k, v in succ_of.items()],
        "favored_buyer": fav_b.to_dict("records"),
        "favored_officer": [{**r, "officer_name": person(tr.people([r["officer_name"]], en)[0], viewer)}
                             for r in fav_o[["officer_name", "edrpou", "wins", "expected", "ratio", "q"]].to_dict("records")],
        "monitoring": mon.to_dict("records"),
        "buyer_side": buyer,
        "personal_data": viewer.personal_data,
    }
