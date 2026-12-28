"""Public-demo request bounds, isolation and response-header regressions."""
import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.auth import AuthThrottle
from finsight.request_guard import RequestGuard, WindowBudget, MAX_BODY_BYTES

@pytest.fixture
def api_factory(snapshot, tmp_path, monkeypatch):
    monkeypatch.setenv("FINSIGHT_ALLOW_GUEST", "1")
    monkeypatch.setenv("FINSIGHT_ALLOW_REGISTRATION", "0")
    monkeypatch.setenv("FINSIGHT_COOKIE_SECURE", "0")
    monkeypatch.setenv("FINSIGHT_CORS_ORIGINS", "http://localhost:5173")
    monkeypatch.delenv("FINSIGHT_DEMO_EMAIL", raising=False)
    monkeypatch.delenv("FINSIGHT_DEMO_PASSWORD", raising=False)
    def build():
        return create_app(snapshot="demo", home=snapshot.parent, backend="rules",
                          reranker="lexical", app_db=tmp_path / "app.sqlite")
    return build

def enter(client):
    response = client.post("/api/v1/auth/guest", json={})
    assert response.status_code == 200, response.text
    data = response.json()
    client.headers.update({"X-CSRF-Token": data["csrf_token"]})
    return data

@pytest.mark.parametrize("path,expected", [
    ("/api/v1/auth/config", 200),
    ("/api/v1/universe", 401),
    ("/api/not-found", 404),
])
def test_private_api_headers(api_factory, path, expected):
    response = TestClient(api_factory()).get(path)
    assert response.status_code == expected
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"

def test_oversized_body_rejected_before_authentication(api_factory):
    client = TestClient(api_factory())
    response = client.post("/api/v1/query", content=b"x" * (MAX_BODY_BYTES + 1),
                           headers={"Content-Type":"application/json"})
    assert response.status_code == 413
    assert response.headers["cache-control"] == "no-store"

def test_chunked_body_actual_length_rejected_without_declared_length():
    called = False
    async def app(scope, receive, send):
        nonlocal called
        called = True
    middleware = RequestGuard(app)
    scope = {"type":"http", "path":"/api/v1/query", "method":"POST",
             "client":("192.0.2.1", 12345), "headers":[], "query_string":b""}
    events = iter([
        {"type":"http.request", "body":b"x" * MAX_BODY_BYTES, "more_body":True},
        {"type":"http.request", "body":b"y", "more_body":False},
    ])
    responses = []
    async def receive():
        return next(events)
    async def send(message):
        responses.append(message)
    asyncio.run(middleware(scope, receive, send))
    assert responses[0]["status"] == 413
    assert not called

def test_url_limit(api_factory):
    response = TestClient(api_factory()).get("/api/v1/analytics?tickers=" + "X" * 4096)
    assert response.status_code == 414

def test_per_peer_rate_limit_ignores_raw_forwarded_header(api_factory, monkeypatch):
    monkeypatch.setattr("finsight.request_guard.PEER_PER_MINUTE", 2)
    c = TestClient(api_factory())
    for i in range(2):
        assert c.get("/api/v1/auth/config", headers={"X-Forwarded-For":f"192.0.2.{i+1}"}).status_code == 200
    response = c.get("/api/v1/auth/config", headers={"X-Forwarded-For":"192.0.2.200"})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert response.headers["cache-control"] == "no-store"
    assert c.get("/live").status_code == 200

def test_global_budget_shared_between_clients(api_factory, monkeypatch):
    monkeypatch.setattr("finsight.request_guard.API_PER_MINUTE", 2)
    app = api_factory()
    for i in range(2):
        assert TestClient(app, client=(f"192.0.2.{i+1}", 1234)).get("/api/v1/auth/config").status_code == 200
    assert TestClient(app, client=("192.0.2.3", 2222)).get("/api/v1/auth/config").status_code == 429

def test_guest_entry_budget_does_not_reset_on_new_cookie(api_factory, monkeypatch):
    monkeypatch.setattr("finsight.request_guard.GUEST_PER_15_MINUTES", 2)
    app = api_factory()
    enter(TestClient(app))
    enter(TestClient(app))
    response = TestClient(app).post("/api/v1/auth/guest", json={})
    assert response.status_code == 429

def test_password_budget_shared_across_emails_and_register(api_factory, monkeypatch):
    monkeypatch.setattr("finsight.request_guard.PASSWORD_PER_MINUTE", 2)
    client = TestClient(api_factory())
    for i in range(2):
        response = client.post("/api/v1/auth/login", json={"email":f"wrong{i}@example.com","password":"fakepassword"})
        assert response.status_code == 401
    response = client.post("/api/v1/auth/register", json={"email":"new@example.com",
                           "password":"fakepassword","display_name":"Test"})
    assert response.status_code == 429

def test_window_budget_expiry_and_capacity(monkeypatch):
    clock = [100.]
    monkeypatch.setattr("finsight.request_guard.time.monotonic", lambda: clock[0])
    budget = WindowBudget(2, 10, max_keys=2)
    assert budget.reserve("a") == 0
    assert budget.reserve("a") == 0
    assert budget.reserve("a") == 10
    assert budget.reserve("b") == 0
    assert budget.reserve("c") > 0
    clock[0] += 11
    assert budget.reserve("c") == 0
    assert len(budget._events) == 1

def test_auth_throttle_bounded_and_prunes(monkeypatch):
    clock = [100.]
    monkeypatch.setattr("finsight.auth.time.monotonic", lambda: clock[0])
    limiter = AuthThrottle(max_failures=2, window_seconds=10, max_keys=2)
    limiter.record_failure("a")
    limiter.record_failure("b")
    with pytest.raises(HTTPException) as exc:
        limiter.check("c")
    assert exc.value.status_code == 429
    clock[0] += 11
    limiter.check("c")
    limiter.record_failure("c")
    assert len(limiter._failures) == 1

def test_wildcard_cors_rejected(api_factory, monkeypatch):
    monkeypatch.setenv("FINSIGHT_CORS_ORIGINS", "*")
    with pytest.raises(ValueError, match="explicit trusted origins"):
        api_factory()

def test_secure_cookie_uses_asgi_scheme_or_explicit_flag(api_factory, monkeypatch):
    monkeypatch.delenv("FINSIGHT_COOKIE_SECURE")
    app = api_factory()
    http = TestClient(app)
    response = http.post("/api/v1/auth/guest", json={}, headers={"X-Forwarded-Proto":"https"})
    assert response.status_code == 200 and "; Secure" not in response.headers["set-cookie"]
    https = TestClient(app, base_url="https://testserver")
    response = https.post("/api/v1/auth/guest", json={})
    assert response.status_code == 200 and "; Secure" in response.headers["set-cookie"]
    monkeypatch.setenv("FINSIGHT_COOKIE_SECURE", "1")
    response = TestClient(app).post("/api/v1/auth/guest", json={})
    assert "; Secure" in response.headers["set-cookie"]

def test_guest_query_memo_export_and_owner_isolation(api_factory):
    app = api_factory()
    a, b = TestClient(app), TestClient(app)
    enter(a)
    enter(b)
    result = a.post("/api/v1/query", json={"question":"What was ALP revenue in FY2024?",
                    "tickers":["ALP"],"fiscal_years":[2024]})
    assert result.status_code == 200, result.text
    answer = result.json()
    assert answer["status"] == "answered"
    memo = a.post("/api/v1/memos", json={"title":"Guest research", "template":"company_brief",
                  "tickers":["ALP"],"fiscal_years":[2024], "source_request_id":answer["request_id"]})
    assert memo.status_code == 200, memo.text
    mid = memo.json()["id"]
    assert a.get(f"/api/v1/memos/{mid}/export.md").status_code == 200
    assert b.get(f"/api/v1/memos/{mid}").status_code == 404
    assert b.get(f"/api/v1/memos/{mid}/export.md").status_code == 404
    assert a.post("/api/v1/auth/logout").status_code == 200
    assert a.get(f"/api/v1/memos/{mid}").status_code == 401

@pytest.mark.parametrize("path,slot_constant", [
    ("/api/v1/query", "MAX_API_IN_FLIGHT"),
    ("/api/v1/auth/login", "MAX_PASSWORD_IN_FLIGHT"),
])
def test_concurrency_slots_reject_and_release(path, slot_constant, monkeypatch):
    monkeypatch.setattr(f"finsight.request_guard.{slot_constant}", 1)
    async def exercise():
        entered = asyncio.Event()
        finish = asyncio.Event()
        async def app(scope, receive, send):
            entered.set()
            await finish.wait()
            await send({"type":"http.response.start", "status":200, "headers":[]})
            await send({"type":"http.response.body", "body":b"ok"})
        guard = RequestGuard(app)
        scope = {"type":"http", "path":path, "method":"POST",
                 "client":("192.0.2.1", 12345), "headers":[], "query_string":b""}
        async def invoke():
            responses = []
            async def recv():
                return {"type":"http.request", "body":b"", "more_body":False}
            async def send(message):
                responses.append(message)
            await guard(scope, recv, send)
            return responses[0]["status"]
        first = asyncio.create_task(invoke())
        await entered.wait()
        assert await invoke() == 429
        finish.set()
        assert await first == 200
        assert await invoke() == 200
    asyncio.run(exercise())

def test_body_read_timeout_releases_slot(monkeypatch):
    monkeypatch.setattr("finsight.request_guard.BODY_READ_SECONDS", 0.01)
    monkeypatch.setattr("finsight.request_guard.MAX_API_IN_FLIGHT", 1)
    async def exercise():
        async def app(scope, receive, send):
            await send({"type":"http.response.start", "status":200, "headers":[]})
            await send({"type":"http.response.body", "body":b"ok"})
        guard = RequestGuard(app)
        scope = {"type":"http", "path":"/api/v1/query", "method":"POST",
                 "client":("192.0.2.1", 12345), "headers":[], "query_string":b""}
        async def slow():
            await asyncio.sleep(1)
        async def fast():
            return {"type":"http.request", "body":b"", "more_body":False}
        async def invoke(receive):
            responses = []
            async def send(message):
                responses.append(message)
            await guard(scope, receive, send)
            return responses[0]["status"]
        assert await invoke(slow) == 408
        assert await invoke(fast) == 200
    asyncio.run(exercise())
