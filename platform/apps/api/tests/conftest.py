"""Test configuration.

* unit/        offline: no warehouse, no network. Any data they use is a FIXTURE under tests/fixtures,
               synthetic and labelled as such; it is never presented as a research result.
* contract/    live: every endpoint against the real warehouse (marker `warehouse`).
* regression/  live: the API against the baseline captured from the original Streamlit console
               (marker `regression`).

Each session gets its own throwaway SQLite application database; the research data is only read.
"""
from __future__ import annotations

import os
import secrets
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="pip-test-"))
os.environ.setdefault("PIP_ENV", "test")
os.environ["PIP_DATABASE_URL"] = f"sqlite:///{(_tmp / 'app.db').as_posix()}"
os.environ.setdefault("PIP_JWT_SECRET", secrets.token_urlsafe(32))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.models import Org  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def _signup(plan: str = "enterprise", role_name: str = "owner") -> TestClient:
    c = TestClient(app)
    c.__enter__()
    email = f"t-{secrets.token_hex(5)}@example.test"
    r = c.post("/api/v1/auth/signup", json={"email": email, "password": secrets.token_urlsafe(14), "name": "Test"})
    assert r.status_code == 200, r.text
    org_id = r.json()["org"]["id"]
    with SessionLocal() as db:
        db.get(Org, org_id).plan = plan
        db.commit()
    c.org_id = org_id  # type: ignore[attr-defined]
    c.email = email  # type: ignore[attr-defined]
    return c


@pytest.fixture
def owner() -> TestClient:
    return _signup("enterprise")


@pytest.fixture
def free_user() -> TestClient:
    return _signup("free")


@pytest.fixture(scope="session")
def live() -> TestClient:
    """An enterprise session for the live tests; skips them when the warehouse cannot be reached."""
    from app.warehouse.snowflake import wh
    try:
        wh().ping()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"warehouse unavailable: {type(e).__name__}")
    return _signup("enterprise")
