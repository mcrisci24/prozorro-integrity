from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import PLANS, settings
from app.core.security import COOKIE, hash_password, make_token, verify_password
from app.db.models import Membership, Org, User
from app.db.session import get_db
from app.deps import Ctx, audit, ctx

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignUp(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=10, max_length=200)
    name: str = Field(default="", max_length=200)
    org_name: str = Field(default="", max_length=200)


class Login(BaseModel):
    email: str
    password: str


def _set_cookie(resp: Response, token: str) -> None:
    s = settings()
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", secure=s.cookie_secure, max_age=s.jwt_ttl_minutes * 60,
                    path="/")


def _me(user: User, db: Session, org_id: int | None = None, role: str | None = None) -> dict:
    mems = db.scalars(select(Membership).where(Membership.user_id == user.id)).all()
    orgs = [{"id": m.org_id, "name": db.get(Org, m.org_id).name, "plan": db.get(Org, m.org_id).plan, "role": m.role}
            for m in mems]
    cur = next((o for o in orgs if o["id"] == org_id), orgs[0] if orgs else None)
    return {"id": user.id, "email": user.email, "name": user.name, "locale": user.locale, "orgs": orgs, "org": cur,
            "plan": PLANS.get(cur["plan"], PLANS["free"]) if cur else None}


@router.post("/signup")
def signup(body: SignUp, resp: Response, db: Session = Depends(get_db)):
    if not settings().allow_signup:
        raise HTTPException(403, "sign-up is closed on this deployment")
    email = body.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(422, "a valid e-mail address is required")
    if db.scalars(select(User).where(User.email == email)).first():
        raise HTTPException(409, "an account with this e-mail already exists")
    first_user = db.scalars(select(User)).first() is None
    user = User(email=email, name=body.name.strip(), password_hash=hash_password(body.password))
    # the first account on a fresh local install owns a workspace on the top plan; everyone else starts on Free
    org = Org(name=body.org_name.strip() or f"{body.name.strip() or email.split('@')[0]}'s workspace",
              plan="enterprise" if first_user and settings().env == "local" else "free")
    db.add_all([user, org])
    db.flush()
    db.add(Membership(user_id=user.id, org_id=org.id, role="owner"))
    db.commit()
    _set_cookie(resp, make_token(user.id, org.id))
    audit(db, None, "signup", email)
    return _me(user, db, org.id)


@router.post("/login")
def login(body: Login, resp: Response, db: Session = Depends(get_db)):
    user = db.scalars(select(User).where(User.email == body.email.strip().lower())).first()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "e-mail or password is incorrect")
    m = db.scalars(select(Membership).where(Membership.user_id == user.id)).first()
    _set_cookie(resp, make_token(user.id, m.org_id if m else None))
    return _me(user, db, m.org_id if m else None)


@router.post("/logout")
def logout(resp: Response):
    resp.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    out = _me(c.user, db, c.org.id)
    out["role"] = c.role
    out["personal_data"] = c.viewer.personal_data
    return out


@router.post("/switch-org/{org_id}")
def switch(org_id: int, resp: Response, c: Ctx = Depends(ctx), db: Session = Depends(get_db)):
    m = db.scalars(select(Membership).where(Membership.user_id == c.user.id, Membership.org_id == org_id)).first()
    if not m:
        raise HTTPException(404, "not a member of that organization")
    _set_cookie(resp, make_token(c.user.id, org_id))
    return _me(c.user, db, org_id)
