"""Request dependencies: who is calling, in which organisation, with which permissions."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import PLANS
from app.core.privacy import Viewer, resolve
from app.core.security import COOKIE, hash_api_key, read_token
from app.db.models import ApiKey, AuditLog, Membership, Org, UsageEvent, User, now
from app.db.session import get_db

RANK = {"viewer": 0, "analyst": 1, "admin": 2, "owner": 3}


@dataclass
class Ctx:
    user: User
    org: Org
    role: str
    viewer: Viewer
    via_api_key: bool = False

    @property
    def plan(self) -> dict:
        return PLANS.get(self.org.plan, PLANS["free"])


def _ctx_from_session(request: Request, db: Session, org_header: str | None) -> tuple[User, Org, str] | None:
    tok = request.cookies.get(COOKIE)
    auth = request.headers.get("authorization", "")
    if not tok and auth.lower().startswith("bearer "):
        tok = auth[7:]
    if not tok:
        return None
    claims = read_token(tok)
    if not claims:
        return None
    user = db.get(User, int(claims["sub"]))
    if not user or not user.is_active:
        return None
    want = int(org_header) if org_header and org_header.isdigit() else claims.get("org")
    q = select(Membership).where(Membership.user_id == user.id)
    mems = db.scalars(q).all()
    if not mems:
        return None
    m = next((x for x in mems if x.org_id == want), mems[0])
    return user, db.get(Org, m.org_id), m.role


def _ctx_from_key(key: str, db: Session) -> tuple[User, Org, str] | None:
    k = db.scalars(select(ApiKey).where(ApiKey.key_hash == hash_api_key(key), ApiKey.revoked.is_(False))).first()
    if not k:
        return None
    org = db.get(Org, k.org_id)
    if not PLANS.get(org.plan, PLANS["free"])["api_access"]:
        raise HTTPException(403, "this organisation's plan does not include API access")
    k.last_used_at = now()
    db.commit()
    return db.get(User, k.user_id), org, k.role


def ctx(request: Request, db: Session = Depends(get_db), en: bool = Query(False, description="data values in English"),
        x_org_id: str | None = Header(None), x_api_key: str | None = Header(None)) -> Ctx:
    got = _ctx_from_key(x_api_key, db) if x_api_key else _ctx_from_session(request, db, x_org_id)
    if not got:
        raise HTTPException(401, "sign in required")
    user, org, role = got
    plan = PLANS.get(org.plan, PLANS["free"])
    v = Viewer(user_id=user.id, org_id=org.id, role=role, plan=org.plan, personal_data=resolve(role, plan["personal_data"]),
               en=en)
    return Ctx(user=user, org=org, role=role, viewer=v, via_api_key=bool(x_api_key))


def require(min_role: str):
    def dep(c: Ctx = Depends(ctx)) -> Ctx:
        if RANK.get(c.role, -1) < RANK[min_role]:
            raise HTTPException(403, f"needs the {min_role} role or higher")
        return c
    return dep


def metered(kind: str):
    """Counts an expensive action against the plan's daily limit (429 when exceeded)."""
    def dep(request: Request, c: Ctx = Depends(ctx), db: Session = Depends(get_db)) -> Ctx:
        since = now() - dt.timedelta(days=1)
        used = db.scalar(select(func.count(UsageEvent.id)).where(UsageEvent.org_id == c.org.id, UsageEvent.kind == kind,
                                                                  UsageEvent.ts >= since)) or 0
        limit = c.plan["investigations_per_day"]
        if used >= limit:
            raise HTTPException(429, f"daily limit of {limit} {kind} reached on the {c.plan['name']} plan")
        db.add(UsageEvent(org_id=c.org.id, user_id=c.user.id, kind=kind, ref=request.url.path[-120:]))
        db.commit()
        return c
    return dep


def audit(db: Session, c: Ctx | None, action: str, target: str = "") -> None:
    db.add(AuditLog(org_id=c.org.id if c else None, user_id=c.user.id if c else None, action=action, target=target[:200]))
    db.commit()
