"""Personal-data gate.

Company identifiers (EDRPOU) and company names are public register data. Names of natural
persons (contact officers, founders, directors, convicted persons) and sole traders' personal
names are personal data: they are returned only when the deployment enables them
(PIP_PERSONAL_DATA_ENABLED) AND the caller's plan and role allow them. Otherwise each person
is replaced by a stable pseudonym, so patterns stay visible without the identity."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.config import settings


@dataclass(frozen=True)
class Viewer:
    user_id: int | None = None
    org_id: int | None = None
    role: str = "anonymous"          # owner | admin | analyst | viewer | anonymous
    plan: str = "free"
    personal_data: bool = False      # resolved permission: deployment AND plan AND role
    en: bool = False                 # show data values in English

    @property
    def authenticated(self) -> bool:
        return self.user_id is not None


def pseudonym(name: str) -> str:
    h = hashlib.sha256(("pip-person:" + str(name).strip().upper()).encode()).hexdigest()[:6].upper()
    return f"Person {h}"


def person(name, viewer: Viewer):
    if name is None or not isinstance(name, str):
        return name
    return name if viewer.personal_data else pseudonym(name)


def persons(values, viewer: Viewer) -> list:
    return [person(v, viewer) for v in values]


def resolve(role: str, plan_personal: bool) -> bool:
    return bool(settings().personal_data_enabled and plan_personal and role in ("owner", "admin", "analyst"))
