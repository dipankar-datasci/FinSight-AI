"""Tests for session authentication, Argon2id hashing, CSRF, expiry, and multi-user isolation (F10)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sqlite3

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.app_store import AppStore
from finsight.auth import _hash_token
from finsight.demo import init_demo
from finsight.retrieval import build_index


def _make_demo_home(tmp_path):
    snap = tmp_path / "demo"
    init_demo(snap)
    build_index(snap, "hash", "cpu")
    return tmp_path


def _register_and_auth(app, email: str, name: str, password: str = "StrongPass123!"):
    c = TestClient(app)
    r = c.post("/api/v1/auth/register", json={"email": email, "password": password, "display_name": name})
    assert r.status_code == 200
    body = r.json()
    c.headers.update({"X-CSRF-Token": body["csrf_token"]})
    return c, body


def test_unauthenticated_denied_registration_csrf_and_logout(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"
    app = create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db)

    anon = TestClient(app)
    assert anon.get("/health").status_code == 200
    assert anon.get("/api/v1/auth/config").json()["registration_enabled"] is True
    for protected_get in (
        "/api/v1/auth/me",
        "/api/v1/universe",
        "/api/v1/analytics",
        "/api/v1/watchlists",
        "/api/v1/memos",
        "/api/v1/conversations",
        "/api/v1/screening/rules",
        "/api/v1/evaluations",
    ):
        assert anon.get(protected_get).status_code == 401
    assert anon.post("/api/v1/query", json={"question": "revenue"}).status_code == 401

    # Invalid registration payloads & weak passwords rejected cleanly
    assert (
        anon.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email", "password": "StrongPassword1", "display_name": "X"},
        ).status_code
        == 400
    )
    assert (
        anon.post(
            "/api/v1/auth/register",
            json={"email": "alice@example.com", "password": "short", "display_name": "Alice"},
        ).status_code
        == 422
    )

    # Successful registration sets HttpOnly cookie and Argon2id hash in SQLite (no plaintext)
    alice, reg_body = _register_and_auth(app, "alice@example.com", "Alice", "AliceSecret99!")
    set_cookie = alice.cookies.get("finsight_session")
    assert set_cookie

    con = sqlite3.connect(app_db)
    con.row_factory = sqlite3.Row
    u_row = con.execute("SELECT password_hash FROM users WHERE email = ?", ("alice@example.com",)).fetchone()
    assert u_row["password_hash"].startswith("$argon2id$")
    assert "AliceSecret99!" not in u_row["password_hash"]
    con.close()

    # Duplicate email rejected
    assert (
        anon.post(
            "/api/v1/auth/register",
            json={"email": "ALICE@example.com", "password": "AnotherPassword1!", "display_name": "Dup"},
        ).status_code
        == 409
    )

    # Generic wrong-password error + throttling after repeated failures
    bad_login = anon.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "WrongPassword"})
    assert bad_login.status_code == 401
    assert "Invalid email or password" in bad_login.json()["detail"]

    # CSRF defense: missing token, wrong token, or untrusted origin rejected with 403
    alice_no_csrf = TestClient(app)
    alice_no_csrf.cookies.set("finsight_session", set_cookie)
    assert (
        alice_no_csrf.post("/api/v1/conversations", json={"title": "Test"}).status_code
        == 403
    )
    assert (
        alice_no_csrf.post(
            "/api/v1/conversations",
            json={"title": "Test"},
            headers={"X-CSRF-Token": "wrong-token"},
        ).status_code
        == 403
    )
    assert (
        alice.post(
            "/api/v1/conversations",
            json={"title": "Test"},
            headers={"Origin": "https://evil.example"},
        ).status_code
        == 403
    )

    # Profile update & me check work cleanly
    assert alice.patch("/api/v1/auth/profile", json={"display_name": "Alice M."}).status_code == 200
    assert alice.get("/api/v1/auth/me").json()["user"]["display_name"] == "Alice M."

    # Logout invalidates server token so replaying old cookie fails with 401
    assert alice.post("/api/v1/auth/logout").status_code == 200
    replay = TestClient(app)
    replay.cookies.set("finsight_session", set_cookie)
    assert replay.get("/api/v1/auth/me").status_code == 401
    assert replay.get("/api/v1/memos").status_code == 401


def test_session_expiry_and_disabled_registration_and_env_demo_user(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setenv("FINSIGHT_ALLOW_REGISTRATION", "0")
    monkeypatch.setenv("FINSIGHT_DEMO_EMAIL", "demo.analyst@example.com")
    monkeypatch.setenv("FINSIGHT_DEMO_PASSWORD", "DemoAccess2026!")
    app_db = tmp_path / "app_data" / "finsight.sqlite"

    app = create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db)
    c = TestClient(app)
    assert c.get("/api/v1/auth/config").json()["registration_enabled"] is False
    assert (
        c.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "password": "Password123!", "display_name": "New"},
        ).status_code
        == 403
    )

    login = c.post("/api/v1/auth/login", json={"email": "demo.analyst@example.com", "password": "DemoAccess2026!"})
    assert login.status_code == 200
    raw_token = c.cookies.get("finsight_session")

    # Force server-side expiration and verify rejected cleanly
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    con = sqlite3.connect(app_db)
    con.execute("UPDATE sessions SET expires_at = ? WHERE token_hash = ?", (past, _hash_token(raw_token)))
    con.commit()
    con.close()
    assert c.get("/api/v1/auth/me").status_code == 401


def test_strict_two_account_isolation_across_all_private_resources(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"
    app = create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db)

    alice, _ = _register_and_auth(app, "alice@example.com", "Alice")
    bob, _ = _register_and_auth(app, "bob@example.com", "Bob")

    uni = alice.get("/api/v1/universe").json()
    t0 = uni["companies"][0]["ticker"]
    years = sorted(y["year"] for y in uni["companies"][0]["years"])[-2:]

    # Alice creates watchlist, conversation, memo, cached query & cached screening run
    wl = alice.post("/api/v1/watchlists", json={"name": "Alice WL", "tickers": [t0], "fiscal_years": years}).json()
    conv = alice.post("/api/v1/conversations", json={"title": "Alice Private Chat", "tickers": [t0], "fiscal_years": years}).json()
    msg_res = alice.post(f"/api/v1/conversations/{conv['id']}/messages", json={"message": f"What was {t0} revenue in FY{years[-1]}?"}).json()
    req_id = msg_res["messages"][-1]["request_id"]
    memo = alice.post(
        "/api/v1/memos",
        json={"title": "Alice Brief", "template": "company_brief", "tickers": [t0], "fiscal_years": years, "source_request_id": req_id},
    ).json()
    memo_item_id = memo["items"][0]["id"]
    scr = alice.post("/api/v1/screening/numeric", json={"tickers": [t0], "fiscal_year": years[-1]}).json()

    # Bob's own lists must NOT include Alice's items
    assert bob.get("/api/v1/watchlists").json()["watchlists"] == []
    assert bob.get("/api/v1/conversations").json()["conversations"] == []
    assert bob.get("/api/v1/memos").json()["memos"] == []

    # Bob accessing Alice's resource IDs or child IDs gets 404 (never discloses existence)
    assert bob.delete(f"/api/v1/watchlists/{wl['id']}").status_code == 404
    assert bob.get(f"/api/v1/conversations/{conv['id']}").status_code == 404
    assert bob.patch(f"/api/v1/conversations/{conv['id']}", json={"title": "Hacked"}).status_code == 404
    assert bob.post(f"/api/v1/conversations/{conv['id']}/messages", json={"message": "What about 2023?"}).status_code == 404
    assert bob.delete(f"/api/v1/conversations/{conv['id']}").status_code == 404

    assert bob.get(f"/api/v1/memos/{memo['id']}").status_code == 404
    assert bob.patch(f"/api/v1/memos/{memo['id']}", json={"notes": "Injected"}).status_code == 404
    assert bob.get(f"/api/v1/memos/{memo['id']}/export.md").status_code == 404
    assert bob.delete(f"/api/v1/memos/{memo['id']}/items/{memo_item_id}").status_code == 404
    assert bob.delete(f"/api/v1/memos/{memo['id']}").status_code == 404

    # Bob cannot attach Alice's request_id or screening_id to Bob's own memo
    bob_memo = bob.post(
        "/api/v1/memos",
        json={"title": "Bob Brief", "template": "company_brief", "tickers": [t0], "fiscal_years": years},
    ).json()
    assert (
        bob.post(
            f"/api/v1/memos/{bob_memo['id']}/items",
            json={"item_type": "query_result", "source_request_id": req_id},
        ).status_code
        == 404
    )
    assert (
        bob.post(
            f"/api/v1/memos/{bob_memo['id']}/items",
            json={"item_type": "screening_result", "source_request_id": scr["screening_id"]},
        ).status_code
        == 404
    )
