"""Customer workspace: team, watchlists, saved investigations, alerts, usage, API keys, referral log."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import PLANS
from app.core.security import hash_password, new_api_key
from app.db.models import (
    ROLES,
    AlertEvent,
    AlertRule,
    ApiKey,
    AuditLog,
    Investigation,
    Membership,
    Org,
    Referral,
    UsageEvent,
    User,
    WatchItem,
    Watchlist,
    now,
)
from app.db.session import get_db
from app.deps import Ctx, audit, ctx, require
from app.services import alerts as alert_svc

router = APIRouter(prefix="/api/v1/workspace", tags=["workspace"])
KINDS = ("tender", "company", "buyer", "pair")


def _own(obj, c: Ctx):
    if obj is None or getattr(obj, "org_id", None) != c.org.id:
        raise HTTPException(404, "not found")
    return obj


# ------------------------------------------------------------------ team
@router.get("/team")
def team(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    rows = db.execute(select(Membership, User).join(User, User.id == Membership.user_id).where(Membership.org_id == c.org.id)).all()
    return {"org": {"id": c.org.id, "name": c.org.name, "plan": c.org.plan, "plan_detail": PLANS[c.org.plan]},
            "members": [{"user_id": u.id, "email": u.email, "name": u.name, "role": m.role} for m, u in rows]}


class AddMember(BaseModel):
    email: str
    name: str = ""
    role: str = "analyst"
    temp_password: str = Field(min_length=10, max_length=200)


@router.post("/team")
def add_member(body: AddMember, c: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    """Adds a colleague with a temporary password (no e-mail is sent; share it out of band)."""
    if body.role not in ROLES or (body.role == "owner" and c.role != "owner"):
        raise HTTPException(422, "invalid role")
    seats = db.scalar(select(func.count(Membership.id)).where(Membership.org_id == c.org.id)) or 0
    if seats >= c.plan["seats"]:
        raise HTTPException(402, f"the {c.plan['name']} plan includes {c.plan['seats']} seat(s)")
    email = body.email.strip().lower()
    u = db.scalars(select(User).where(User.email == email)).first()
    if not u:
        u = User(email=email, name=body.name, password_hash=hash_password(body.temp_password))
        db.add(u)
        db.flush()
    if db.scalars(select(Membership).where(Membership.user_id == u.id, Membership.org_id == c.org.id)).first():
        raise HTTPException(409, "already a member")
    db.add(Membership(user_id=u.id, org_id=c.org.id, role=body.role))
    db.commit()
    audit(db, c, "member_added", email)
    return {"ok": True}


class RoleBody(BaseModel):
    role: str


@router.patch("/team/{user_id}")
def set_role(user_id: int, body: RoleBody, c: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    m = db.scalars(select(Membership).where(Membership.user_id == user_id, Membership.org_id == c.org.id)).first()
    if not m or body.role not in ROLES:
        raise HTTPException(404, "not found")
    if (m.role == "owner" or body.role == "owner") and c.role != "owner":
        raise HTTPException(403, "only an owner can change owners")
    m.role = body.role
    db.commit()
    audit(db, c, "role_changed", f"{user_id}:{body.role}")
    return {"ok": True}


# ------------------------------------------------------------------ watchlists
class WatchlistBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ItemBody(BaseModel):
    kind: str
    ref: str = Field(min_length=1, max_length=80)
    label: str = Field(default="", max_length=300)


@router.get("/watchlists")
def watchlists(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    wls = db.scalars(select(Watchlist).where(Watchlist.org_id == c.org.id).order_by(Watchlist.created_at)).all()
    return [{"id": w.id, "name": w.name, "created_at": w.created_at,
             "items": [{"id": i.id, "kind": i.kind, "ref": i.ref, "label": i.label, "added_at": i.added_at,
                        "last_state": i.last_state} for i in w.items]} for w in wls]


@router.post("/watchlists")
def create_watchlist(body: WatchlistBody, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    w = Watchlist(org_id=c.org.id, name=body.name.strip(), created_by=c.user.id)
    db.add(w)
    db.commit()
    return {"id": w.id, "name": w.name, "items": []}


@router.delete("/watchlists/{wid}")
def delete_watchlist(wid: int, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    db.delete(_own(db.get(Watchlist, wid), c))
    db.commit()
    return {"ok": True}


@router.post("/watchlists/{wid}/items")
def add_item(wid: int, body: ItemBody, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    w = _own(db.get(Watchlist, wid), c)
    if body.kind not in KINDS:
        raise HTTPException(422, f"kind must be one of {KINDS}")
    total = db.scalar(select(func.count(WatchItem.id)).join(Watchlist).where(Watchlist.org_id == c.org.id)) or 0
    if total >= c.plan["watchlist_items"]:
        raise HTTPException(402, f"the {c.plan['name']} plan allows {c.plan['watchlist_items']} watched items")
    if db.scalars(select(WatchItem).where(WatchItem.watchlist_id == w.id, WatchItem.kind == body.kind,
                                          WatchItem.ref == body.ref)).first():
        raise HTTPException(409, "already on this watchlist")
    i = WatchItem(watchlist_id=w.id, kind=body.kind, ref=body.ref.strip(), label=body.label.strip())
    db.add(i)
    db.commit()
    return {"id": i.id}


@router.delete("/watchlists/{wid}/items/{iid}")
def remove_item(wid: int, iid: int, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    _own(db.get(Watchlist, wid), c)
    i = db.get(WatchItem, iid)
    if not i or i.watchlist_id != wid:
        raise HTTPException(404, "not found")
    db.delete(i)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ saved investigations
class InvBody(BaseModel):
    kind: str
    ref: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=20000)
    snapshot: dict | None = None


class InvPatch(BaseModel):
    title: str | None = None
    notes: str | None = Field(default=None, max_length=20000)
    status: str | None = None


def _inv(i: Investigation, full: bool = False) -> dict:
    d = {"id": i.id, "kind": i.kind, "ref": i.ref, "title": i.title, "status": i.status, "notes": i.notes,
         "created_at": i.created_at, "updated_at": i.updated_at, "user_id": i.user_id}
    if full:
        d["snapshot"] = i.snapshot
    return d


@router.get("/investigations")
def investigations(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    rows = db.scalars(select(Investigation).where(Investigation.org_id == c.org.id).order_by(Investigation.updated_at.desc())).all()
    return [_inv(i) for i in rows]


@router.post("/investigations")
def save_investigation(body: InvBody, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    if body.kind not in KINDS:
        raise HTTPException(422, f"kind must be one of {KINDS}")
    i = Investigation(org_id=c.org.id, user_id=c.user.id, kind=body.kind, ref=body.ref, title=body.title, notes=body.notes,
                      snapshot=body.snapshot)
    db.add(i)
    db.commit()
    audit(db, c, "investigation_saved", f"{body.kind}:{body.ref}")
    return _inv(i)


@router.get("/investigations/{iid}")
def get_investigation(iid: int, c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    return _inv(_own(db.get(Investigation, iid), c), full=True)


@router.patch("/investigations/{iid}")
def patch_investigation(iid: int, body: InvPatch, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    i = _own(db.get(Investigation, iid), c)
    if body.status and body.status not in ("open", "escalated", "closed"):
        raise HTTPException(422, "status must be open, escalated or closed")
    for k in ("title", "notes", "status"):
        v = getattr(body, k)
        if v is not None:
            setattr(i, k, v)
    db.commit()
    audit(db, c, "investigation_updated", str(iid))
    return _inv(i)


@router.delete("/investigations/{iid}")
def delete_investigation(iid: int, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    db.delete(_own(db.get(Investigation, iid), c))
    db.commit()
    audit(db, c, "investigation_deleted", str(iid))
    return {"ok": True}


# ------------------------------------------------------------------ alerts
class RuleBody(BaseModel):
    watchlist_id: int
    name: str = Field(min_length=1, max_length=200)
    trigger: str = "any_new_signal"


@router.get("/alerts")
def alerts(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    rules = db.scalars(select(AlertRule).where(AlertRule.org_id == c.org.id)).all()
    ev = db.scalars(select(AlertEvent).where(AlertEvent.org_id == c.org.id).order_by(AlertEvent.created_at.desc()).limit(200)).all()
    return {"rules": [{"id": r.id, "watchlist_id": r.watchlist_id, "name": r.name, "trigger": r.trigger, "active": r.active}
                      for r in rules],
            "events": [{"id": e.id, "rule_id": e.rule_id, "message": e.message, "payload": e.payload, "created_at": e.created_at,
                        "read": e.read} for e in ev]}


@router.post("/alerts")
def create_rule(body: RuleBody, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    _own(db.get(Watchlist, body.watchlist_id), c)
    if body.trigger not in alert_svc.TRIGGERS:
        raise HTTPException(422, f"trigger must be one of {alert_svc.TRIGGERS}")
    r = AlertRule(org_id=c.org.id, watchlist_id=body.watchlist_id, name=body.name, trigger=body.trigger)
    db.add(r)
    db.commit()
    return {"id": r.id}


@router.post("/alerts/run")
def run_alerts(c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    """Evaluates every active rule now. In production a scheduler calls this; locally it runs on demand."""
    return alert_svc.run(db, c)


@router.delete("/alerts/{rid}")
def delete_rule(rid: int, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    db.delete(_own(db.get(AlertRule, rid), c))
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ usage, keys, history, referrals
@router.get("/usage")
def usage(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    since = now() - dt.timedelta(days=1)
    rows = db.execute(select(UsageEvent.kind, func.count(UsageEvent.id)).where(UsageEvent.org_id == c.org.id, UsageEvent.ts >= since)
                      .group_by(UsageEvent.kind)).all()
    return {"plan": c.org.plan, "limits": PLANS[c.org.plan], "last_24h": {k: n for k, n in rows},
            "billing": "not configured (no payment provider; plans set limits only)"}


@router.get("/history")
def history(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).where(AuditLog.org_id == c.org.id).order_by(AuditLog.ts.desc()).limit(300)).all()
    views = db.scalars(select(UsageEvent).where(UsageEvent.org_id == c.org.id).order_by(UsageEvent.ts.desc()).limit(100)).all()
    return {"actions": [{"action": r.action, "target": r.target, "ts": r.ts, "user_id": r.user_id} for r in rows],
            "views": [{"kind": v.kind, "ref": v.ref, "ts": v.ts, "user_id": v.user_id} for v in views]}


class KeyBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    role: str = "analyst"


@router.get("/api-keys")
def keys(c: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    ks = db.scalars(select(ApiKey).where(ApiKey.org_id == c.org.id)).all()
    return [{"id": k.id, "name": k.name, "prefix": k.prefix, "role": k.role, "created_at": k.created_at,
             "last_used_at": k.last_used_at, "revoked": k.revoked} for k in ks]


@router.post("/api-keys")
def create_key(body: KeyBody, c: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    if not c.plan["api_access"]:
        raise HTTPException(402, f"API access is not included in the {c.plan['name']} plan")
    if body.role not in ("analyst", "viewer"):
        raise HTTPException(422, "API keys can be analyst or viewer")
    full, prefix, h = new_api_key()
    k = ApiKey(org_id=c.org.id, user_id=c.user.id, name=body.name, prefix=prefix, key_hash=h, role=body.role)
    db.add(k)
    db.commit()
    audit(db, c, "api_key_created", prefix)
    return {"id": k.id, "key": full, "note": "shown once; store it in a secret manager"}


@router.delete("/api-keys/{kid}")
def revoke_key(kid: int, c: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    k = _own(db.get(ApiKey, kid), c)
    k.revoked = True
    db.commit()
    audit(db, c, "api_key_revoked", k.prefix)
    return {"ok": True}


class RefBody(BaseModel):
    from_body: str = Field(max_length=40)
    to_body: str = Field(max_length=40)
    ref_id: str = Field(min_length=1, max_length=120)
    note: str = Field(default="", max_length=1000)


@router.get("/referrals")
def referrals(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    rows = db.scalars(select(Referral).where(Referral.org_id == c.org.id).order_by(Referral.id.desc())).all()
    out = [{"id": r.id, "date": r.date, "from": r.from_body, "to": r.to_body, "id_ref": r.ref_id, "note": r.note,
            "outcome": r.outcome} for r in rows]
    flows: dict[tuple, int] = {}
    for r in rows:
        flows[(r.from_body, r.to_body)] = flows.get((r.from_body, r.to_body), 0) + 1
    return {"rows": out, "flows": [{"from": a, "to": b, "n": n} for (a, b), n in flows.items()]}


@router.post("/referrals")
def add_referral(body: RefBody, c: Ctx = Depends(require("analyst")), db: Session = Depends(get_db)):
    r = Referral(org_id=c.org.id, user_id=c.user.id, date=dt.date.today().isoformat(), from_body=body.from_body,
                 to_body=body.to_body, ref_id=body.ref_id, note=body.note)
    db.add(r)
    db.commit()
    audit(db, c, "referral_recorded", body.ref_id)
    return {"id": r.id}


@router.get("/orgs")
def orgs(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    mems = db.scalars(select(Membership).where(Membership.user_id == c.user.id)).all()
    return [{"id": m.org_id, "name": db.get(Org, m.org_id).name, "role": m.role, "plan": db.get(Org, m.org_id).plan} for m in mems]
