"""Guest access is optional, temporary, owner-isolated and bounded."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import sqlite3

import pytest
from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.app_store import AppStore
from finsight.auth import _hash_token


@pytest.fixture
def guest_app(snapshot, tmp_path, monkeypatch):
    monkeypatch.setenv("FINSIGHT_ALLOW_GUEST", "1")
    monkeypatch.setenv("FINSIGHT_ALLOW_REGISTRATION", "0")
    monkeypatch.setenv("FINSIGHT_COOKIE_SECURE", "0")
    monkeypatch.delenv("FINSIGHT_DEMO_EMAIL", raising=False)
    monkeypatch.delenv("FINSIGHT_DEMO_PASSWORD", raising=False)
    db = tmp_path / "app.sqlite"
    return create_app(snapshot="demo", home=snapshot.parent, backend="rules", reranker="lexical", app_db=db), db


def enter(app):
    client = TestClient(app)
    response = client.post("/api/v1/auth/guest", json={})
    assert response.status_code == 200, response.text
    payload = response.json()
    client.headers.update({"X-CSRF-Token": payload["csrf_token"]})
    return client, payload, response


def test_guest_disabled_by_default(guest_app, monkeypatch):
    app, _ = guest_app
    monkeypatch.delenv("FINSIGHT_ALLOW_GUEST")
    c = TestClient(app)
    assert c.get("/api/v1/auth/config").json()["guest_enabled"] is False
    assert c.post("/api/v1/auth/guest", json={}).status_code == 403
    assert c.get("/api/v1/universe").status_code == 401


def test_guest_cookie_and_fixed_expiry(guest_app):
    app, db = guest_app
    c, payload, r = enter(app)
    assert payload["user"]["is_guest"] is True
    assert payload["user"]["email"] == ""
    assert "HttpOnly" in r.headers["set-cookie"]
    assert "Max-Age=7200" in r.headers["set-cookie"]
    expiry = datetime.fromisoformat(payload["user"]["guest_expires_at"])
    assert 119 * 60 < (expiry - datetime.now(timezone.utc)).total_seconds() <= 7200
    assert c.get("/api/v1/auth/me").json()["user"]["guest_expires_at"] == payload["user"]["guest_expires_at"]
    assert c.get("/api/v1/universe").status_code == 200
    with sqlite3.connect(db) as con:
        exp, idle = con.execute("SELECT expires_at, idle_expires_at FROM sessions").fetchone()
    assert exp == idle == payload["user"]["guest_expires_at"]


def test_guest_access_without_registration_and_isolation(guest_app):
    app, _ = guest_app
    a, p, _ = enter(app)
    b, q, _ = enter(app)
    assert p["user"]["id"] != q["user"]["id"]
    conv = a.post("/api/v1/conversations", json={"title": "Guest A"})
    assert conv.status_code == 200, conv.text
    cid = conv.json()["id"]
    assert b.get("/api/v1/conversations").json()["conversations"] == []
    assert b.get(f"/api/v1/conversations/{cid}").status_code == 404
    assert b.delete(f"/api/v1/conversations/{cid}").status_code == 404
    assert a.get(f"/api/v1/conversations/{cid}").status_code == 200
    numeric = a.post("/api/v1/query", json={"question": "What was ALP revenue in FY2024?", "tickers": ["ALP"], "fiscal_years": [2024]})
    assert numeric.status_code == 200, numeric.text
    assert numeric.json()["status"] == "answered"
    assert a.post("/api/v1/auth/register", json={"email":"test@example.com","display_name":"Test","password":"Password123!"}).status_code == 403


def test_guest_origin_and_csrf(guest_app):
    app, _ = guest_app
    anon = TestClient(app)
    assert anon.post("/api/v1/auth/guest", json={}, headers={"Origin":"https://evil.example"}).status_code == 403
    assert anon.post("/api/v1/auth/guest").status_code == 415
    c, _, _ = enter(app)
    assert c.post("/api/v1/conversations", json={}, headers={"X-CSRF-Token":"wrong"}).status_code == 403
    assert c.patch("/api/v1/auth/profile", json={"display_name":"Owner"}).status_code == 403


def test_guest_is_not_password_login_account(guest_app, monkeypatch):
    app, db = guest_app
    _, p, _ = enter(app)
    with sqlite3.connect(db) as con:
        email = con.execute("SELECT email FROM users WHERE id=?", (p["user"]["id"],)).fetchone()[0]
    c = TestClient(app)
    assert c.post("/api/v1/auth/login", json={"email":email, "password":"!guest"}).status_code == 401
    monkeypatch.setenv("FINSIGHT_ALLOW_REGISTRATION", "1")
    assert c.post("/api/v1/auth/register", json={"email":"fake@guest.invalid","display_name":"Test","password":"Password123!"}).status_code == 400


def test_write_budget_and_repeat_guest_entry(guest_app, monkeypatch):
    app, db = guest_app
    monkeypatch.setattr("finsight.api.GUEST_WRITE_LIMIT", 2)
    c, p, _ = enter(app)
    for _ in range(2):
        assert c.post("/api/v1/conversations", json={}).status_code == 200
    again = c.post("/api/v1/auth/guest", json={}).json()
    assert again == p
    assert c.post("/api/v1/conversations", json={}).status_code == 429
    assert c.get("/api/v1/conversations").status_code == 200
    assert c.post("/api/v1/auth/logout").status_code == 200
    assert c.get("/api/v1/auth/me").status_code == 401


def test_global_issuance_capacity_survives_logout_and_restart(guest_app, monkeypatch, snapshot):
    app, db = guest_app
    monkeypatch.setattr("finsight.auth.GUEST_ISSUANCE_LIMIT", 1)
    c, _, _ = enter(app)
    assert c.post("/api/v1/auth/logout").status_code == 200
    new_app = create_app(snapshot="demo", home=snapshot.parent, backend="rules", reranker="lexical", app_db=db)
    assert TestClient(new_app).post("/api/v1/auth/guest", json={}).status_code == 429


def test_guest_expiry_and_cleanup_preserves_registered_owner(guest_app, monkeypatch):
    app, db = guest_app
    monkeypatch.setenv("FINSIGHT_ALLOW_REGISTRATION", "1")
    guest, p, _ = enter(app)
    assert guest.post("/api/v1/conversations", json={}).status_code == 200
    assert guest.post("/api/v1/watchlists", json={"name":"Guest","tickers":["ALP"],"fiscal_years":[2024]}).status_code == 200
    owner = TestClient(app)
    r = owner.post("/api/v1/auth/register", json={"email":"owner@example.com","display_name":"Owner","password":"Password123!"})
    assert r.status_code == 200
    owner.headers.update({"X-CSRF-Token":r.json()["csrf_token"]})
    assert owner.post("/api/v1/conversations", json={}).status_code == 200
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    uid = p["user"]["id"]
    with sqlite3.connect(db) as con:
        con.execute("UPDATE users SET guest_expires_at=? WHERE id=?", (past, uid))
    assert guest.get("/api/v1/auth/me").status_code == 401
    enter(app)
    with sqlite3.connect(db) as con:
        for table, column in (("users","id"),("sessions","user_id"),("conversations","user_id"),("watchlists","user_id")):
            assert con.execute(f"SELECT COUNT(*) FROM {table} WHERE {column}=?", (uid,)).fetchone()[0] == 0
    assert len(owner.get("/api/v1/conversations").json()["conversations"]) == 1
    assert owner.get("/api/v1/auth/me").json()["user"]["is_guest"] is False


def test_guest_disabled_revokes_existing_access(guest_app, monkeypatch):
    app, _ = guest_app
    c, _, _ = enter(app)
    monkeypatch.setenv("FINSIGHT_ALLOW_GUEST", "0")
    assert c.get("/api/v1/universe").status_code == 401


def test_quota_atomic_under_concurrent_requests(guest_app):
    app, db = guest_app
    _, p, _ = enter(app)
    store = AppStore(db)
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _: store.consume_guest_request(p["user"]["id"], 3), range(12)))
    assert sum(results) == 3


def test_v2_users_migration_keeps_existing_data(tmp_path):
    db = tmp_path / "legacy.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("""CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL, password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        con.execute("INSERT INTO users VALUES ('owner','owner@example.com','Owner','old-hash','2026','2026')")
    store = AppStore(db)
    assert store.get_user_by_email("owner@example.com")["password_hash"] == "old-hash"
    assert store.get_user_by_id("owner")["is_guest"] is False
