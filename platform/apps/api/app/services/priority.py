"""8 Review priority: how unusual is a company (console tab 8). Counts ties; not a probability of corruption."""
from __future__ import annotations

from app.core.privacy import Viewer, person
from app.data import gold
from app.data.sources import is_person_code
from app.i18n import translate as tr

COLS = ["ties", "name", "edrpou", "bids", "wins", "buyers", "contact_partners", "owner_tie", "quiet_pair", "favoured", "first_d"]


def frame():
    rs = gold.review_scores().reset_index()
    rs["ties"] = (rs["score"] / 25).round().astype(int)
    return rs


def priority(min_ties: int, viewer: Viewer, limit: int = 1000, q: str = "") -> dict:
    rs = frame()
    cnt = rs["ties"].value_counts().reindex([1, 2, 3, 4], fill_value=0)
    show = rs[rs["ties"] >= int(min_ties)].sort_values(["ties", "bids"], ascending=False)
    if q:
        show = show[show["name"].astype(str).str.contains(q, case=False, regex=False) | show["edrpou"].str.contains(q, regex=False)]
    total = int(len(show))
    show = show.head(limit).copy()
    show["name"] = tr.names(show["name"], viewer.en)
    show["name"] = [person(n, viewer) if is_person_code(e) else n for n, e in zip(show["name"], show["edrpou"])]
    return {"distribution": [{"ties": int(k), "companies": int(v)} for k, v in cnt.items()], "total": total,
            "rows": show[COLS].to_dict("records"), "min_ties": int(min_ties)}


def company(code: str) -> dict | None:
    rs = gold.review_scores()
    if code not in rs.index:
        return None
    r = rs.loc[code]
    if hasattr(r, "ndim") and r.ndim > 1:
        r = r.iloc[0]
    return {"ties": int(round(r["score"] / 25)), "contact_partners": r["contact_partners"], "owner_tie": r["owner_tie"],
            "quiet_pair": r["quiet_pair"], "favoured": r["favoured"], "bids": r["bids"], "wins": r["wins"], "buyers": r["buyers"]}
