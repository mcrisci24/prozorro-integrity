"""Monitoring alerts over watchlists: re-evaluate each watched entity and record what changed.

State per kind (all from existing checks, no new metric):
  tender  -> the X-ray's raised checks
  company -> AMCU decision count, review-priority ties, number of tenders bid on
  buyer   -> number of tenders, favoured suppliers
  pair    -> lots met, shared owner, AMCU flags"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertEvent, AlertRule, WatchItem
from app.services import investigations, xray

logger = logging.getLogger("alerts")
TRIGGERS = ("any_new_signal", "new_tender", "new_amcu_decision")


def state(item: WatchItem, viewer) -> dict:
    if item.kind == "tender":
        x = xray.xray(item.ref, viewer)
        return {"raised": sorted(c["key"] for c in x["checks"] if c["state"] == "raised")} if x else {"missing": True}
    if item.kind == "company":
        c = investigations.company(item.ref, viewer)
        return {"amcu": len(c["amcu_decisions"]), "ties": (c["review_priority"] or {}).get("ties", 0),
                "tenders": len(c["recent_tenders"])}
    if item.kind == "buyer":
        b = investigations.buyer(item.ref, viewer)
        return {"tenders": b["tenders"], "favoured": len(b["favoured"])}
    if item.kind == "pair":
        a, b = item.ref.split("-", 1)
        p = investigations.pair(a, b, viewer)
        return {"lots": p["met"]["lots"], "shared_owner": p["shared_owner"], "amcu": len(p["amcu"])}
    return {}


def _changes(old: dict | None, new: dict, trigger: str) -> list[str]:
    if old is None:
        return []
    out = []
    if "raised" in new:
        added = sorted(set(new["raised"]) - set(old.get("raised", [])))
        if added and trigger == "any_new_signal":
            out.append("new signal(s): " + ", ".join(added))
    for k, v in new.items():
        if k == "raised" or not isinstance(v, (int, float, bool)):
            continue
        before = old.get(k)
        if before is not None and v > before:
            if trigger == "any_new_signal" or (trigger == "new_tender" and k == "tenders") or \
                    (trigger == "new_amcu_decision" and k == "amcu"):
                out.append(f"{k}: {before} → {v}")
    return out


def run(db: Session, c) -> dict:
    rules = db.scalars(select(AlertRule).where(AlertRule.org_id == c.org.id, AlertRule.active.is_(True))).all()
    evaluated, created, errors = 0, 0, []
    for r in rules:
        items = db.scalars(select(WatchItem).where(WatchItem.watchlist_id == r.watchlist_id)).all()
        for it in items:
            try:
                new = state(it, c.viewer)
            except Exception as e:  # noqa: BLE001
                errors.append(f"{it.kind}:{it.ref}: {type(e).__name__}")
                continue
            evaluated += 1
            for msg in _changes(it.last_state, new, r.trigger):
                db.add(AlertEvent(org_id=c.org.id, rule_id=r.id, item_id=it.id, message=f"{it.label or it.ref}: {msg}",
                                  payload={"kind": it.kind, "ref": it.ref, "state": new}))
                created += 1
            it.last_state = new   # the first run sets the baseline; later runs report changes against it
    db.commit()
    return {"rules": len(rules), "evaluated": evaluated, "events": created, "errors": errors}
