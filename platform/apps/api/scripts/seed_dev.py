"""Create (or reset) the local development account.

    .venv\\Scripts\\python scripts\\seed_dev.py

Writes the generated credentials to var/dev_account.json (git-ignored) and nowhere else, and puts the
account's workspace on the Enterprise plan so every feature can be exercised locally. Refuses to run
unless PIP_ENV is 'local' or 'test'."""
from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import Membership, Org, User  # noqa: E402
from app.db.session import SessionLocal, init_db  # noqa: E402

EMAIL = "dev@integrity.localhost"


def main() -> None:
    s = settings()
    if s.env not in ("local", "test"):
        raise SystemExit(f"refusing to seed a dev account in env={s.env}")
    init_db()
    out = s.var / "dev_account.json"
    pw = json.loads(out.read_text())["password"] if out.exists() else secrets.token_urlsafe(18)
    with SessionLocal() as db:
        u = db.scalars(select(User).where(User.email == EMAIL)).first()
        if not u:
            u = User(email=EMAIL, name="Local developer", password_hash=hash_password(pw))
            db.add(u)
            db.flush()
        else:
            u.password_hash = hash_password(pw)
        m = db.scalars(select(Membership).where(Membership.user_id == u.id)).first()
        if not m:
            org = Org(name="Local workspace", plan="enterprise")
            db.add(org)
            db.flush()
            db.add(Membership(user_id=u.id, org_id=org.id, role="owner"))
        else:
            db.get(Org, m.org_id).plan = "enterprise"
            m.role = "owner"
        db.commit()
    out.write_text(json.dumps({"email": EMAIL, "password": pw}, indent=2), encoding="utf-8")
    print(f"dev account ready; credentials in {out}")


if __name__ == "__main__":
    main()
