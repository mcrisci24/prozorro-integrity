"""Accounts, roles, plans, usage limits, tenant isolation and the workspace, through the HTTP API (offline)."""
from __future__ import annotations

import secrets

from fastapi.testclient import TestClient

from app.config import PLANS
from app.db.models import Membership
from app.db.session import SessionLocal
from app.main import app


def test_anonymous_is_refused(client):
    for path in ("/api/v1/overview", "/api/v1/xray/queue", "/api/v1/workspace/watchlists", "/api/v1/meta"):
        assert client.get(path).status_code == 401
    assert client.get("/api/v1/health").json() == {"ok": True}


def test_signup_validation_and_duplicates(client):
    assert client.post("/api/v1/auth/signup", json={"email": "bad", "password": "x" * 12}).status_code == 422
    assert client.post("/api/v1/auth/signup", json={"email": "a@b.test", "password": "short"}).status_code == 422
    e = f"dup-{secrets.token_hex(3)}@example.test"
    assert client.post("/api/v1/auth/signup", json={"email": e, "password": "x" * 12}).status_code == 200
    assert TestClient(app).post("/api/v1/auth/signup", json={"email": e, "password": "x" * 12}).status_code == 409


def test_login_logout_cycle():
    c = TestClient(app)
    e, pw = f"cycle-{secrets.token_hex(3)}@example.test", secrets.token_urlsafe(14)
    assert c.post("/api/v1/auth/signup", json={"email": e, "password": pw}).status_code == 200
    assert c.get("/api/v1/auth/me").status_code == 200
    c.post("/api/v1/auth/logout")
    assert c.get("/api/v1/auth/me").status_code == 401
    assert c.post("/api/v1/auth/login", json={"email": e, "password": "nope"}).status_code == 401
    assert c.post("/api/v1/auth/login", json={"email": e.upper(), "password": pw}).status_code == 200


def test_free_plan_limits(free_user):
    me = free_user.get("/api/v1/auth/me").json()
    assert me["plan"]["name"] == "Free" and me["personal_data"] is False
    assert free_user.post("/api/v1/workspace/api-keys", json={"name": "k"}).status_code == 402
    wl = free_user.post("/api/v1/workspace/watchlists", json={"name": "w"}).json()
    for i in range(PLANS["free"]["watchlist_items"]):
        assert free_user.post(f"/api/v1/workspace/watchlists/{wl['id']}/items", json={"kind": "company", "ref": f"{10000000 + i}"}).status_code == 200
    r = free_user.post(f"/api/v1/workspace/watchlists/{wl['id']}/items", json={"kind": "company", "ref": "19999999"})
    assert r.status_code == 402


def test_viewer_role_is_read_only(owner):
    with SessionLocal() as db:
        m = db.query(Membership).filter(Membership.org_id == owner.org_id).first()
        m.role = "viewer"
        db.commit()
    assert owner.get("/api/v1/workspace/watchlists").status_code == 200
    assert owner.post("/api/v1/workspace/watchlists", json={"name": "x"}).status_code == 403
    assert owner.get("/api/v1/workspace/api-keys").status_code == 403


def test_tenant_isolation(owner, free_user):
    inv = owner.post("/api/v1/workspace/investigations", json={"kind": "tender", "ref": "a" * 32, "title": "mine"}).json()
    assert owner.get(f"/api/v1/workspace/investigations/{inv['id']}").status_code == 200
    assert free_user.get(f"/api/v1/workspace/investigations/{inv['id']}").status_code == 404
    assert free_user.delete(f"/api/v1/workspace/investigations/{inv['id']}").status_code == 404
    assert all(i["title"] != "mine" for i in free_user.get("/api/v1/workspace/investigations").json())


def test_investigation_lifecycle_and_audit(owner):
    inv = owner.post("/api/v1/workspace/investigations", json={"kind": "company", "ref": "13577250", "title": "c", "snapshot": {"n": 1}}).json()
    assert owner.patch(f"/api/v1/workspace/investigations/{inv['id']}", json={"status": "escalated", "notes": "n"}).json()["status"] == "escalated"
    assert owner.patch(f"/api/v1/workspace/investigations/{inv['id']}", json={"status": "bogus"}).status_code == 422
    assert owner.get(f"/api/v1/workspace/investigations/{inv['id']}").json()["snapshot"] == {"n": 1}
    actions = [a["action"] for a in owner.get("/api/v1/workspace/history").json()["actions"]]
    assert "investigation_saved" in actions and "investigation_updated" in actions


def test_api_key_authenticates_and_can_be_revoked(owner):
    k = owner.post("/api/v1/workspace/api-keys", json={"name": "ci"}).json()
    anon = TestClient(app)
    assert anon.get("/api/v1/workspace/watchlists", headers={"X-API-Key": k["key"]}).status_code == 200
    assert anon.get("/api/v1/workspace/watchlists", headers={"X-API-Key": k["key"] + "x"}).status_code == 401
    owner.delete(f"/api/v1/workspace/api-keys/{k['id']}")
    assert anon.get("/api/v1/workspace/watchlists", headers={"X-API-Key": k["key"]}).status_code == 401


def test_usage_metering_returns_429(owner, monkeypatch):
    monkeypatch.setitem(PLANS["enterprise"], "investigations_per_day", 2)
    codes = [owner.get("/api/v1/xray/" + "z" * 32).status_code for _ in range(3)]   # invalid id: still metered
    assert codes[-1] == 429


def test_referrals_are_per_org(owner, free_user):
    owner.post("/api/v1/workspace/referrals", json={"from_body": "ДАСУ/DASU", "to_body": "АМКУ/AMCU", "ref_id": "T-1"})
    assert owner.get("/api/v1/workspace/referrals").json()["flows"] == [{"from": "ДАСУ/DASU", "to": "АМКУ/AMCU", "n": 1}]
    assert free_user.get("/api/v1/workspace/referrals").json()["rows"] == []


def test_input_validation(owner):
    assert owner.get("/api/v1/linked-bidders?days=7").status_code == 422
    assert owner.get("/api/v1/linked-bidders?industry=bogus").status_code == 422
    assert owner.get("/api/v1/company/12").status_code == 422
    assert owner.get("/api/v1/buyer/1234567890").status_code == 422
    assert owner.get("/api/v1/favouritism?level=x").status_code == 422
