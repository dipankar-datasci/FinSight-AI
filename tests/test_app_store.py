"""Tests for dedicated application SQLite storage and persistent watchlists (F2)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.demo import init_demo
from finsight.retrieval import build_index


def _make_demo_home(tmp_path):
    snap = tmp_path / "demo"
    init_demo(snap)
    build_index(snap, "hash", "cpu")
    return tmp_path


def _auth(app, register: bool = True):
    client = TestClient(app)
    endpoint = "/api/v1/auth/register" if register else "/api/v1/auth/login"
    payload = (
        {"email": "analyst@example.com", "password": "Password123!", "display_name": "Analyst"}
        if register
        else {"email": "analyst@example.com", "password": "Password123!"}
    )
    res = client.post(endpoint, json=payload)
    assert res.status_code == 200
    client.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})
    return client


def test_watchlists_persist_across_restarts_and_stay_isolated_from_facts(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"
    facts_before = (home / "demo" / "facts.sqlite").read_bytes()

    client1 = _auth(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=True)
    uni = client1.get("/api/v1/universe").json()
    t0 = uni["companies"][0]["ticker"]
    t1 = uni["companies"][1]["ticker"]
    years = [y["year"] for y in uni["companies"][0]["years"]]

    # Invalid ticker or year must be rejected
    assert (
        client1.post("/api/v1/watchlists", json={"name": "Bad", "tickers": ["NVDA"], "fiscal_years": years}).status_code
        == 400
    )
    assert (
        client1.post("/api/v1/watchlists", json={"name": "BadYr", "tickers": [t0], "fiscal_years": [2019]}).status_code
        == 400
    )

    created = client1.post(
        "/api/v1/watchlists",
        json={"name": "Core Peers", "tickers": [t0, t1], "fiscal_years": years[-2:]},
    )
    assert created.status_code == 200
    wid = created.json()["id"]
    assert created.json()["compatible"] is True

    # Verify facts.sqlite was never modified
    assert (home / "demo" / "facts.sqlite").read_bytes() == facts_before
    assert app_db.is_file()

    # Recreate FastAPI app against same app_db (simulating server restart)
    client2 = _auth(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=False)
    listed = client2.get("/api/v1/watchlists").json()
    assert len(listed["watchlists"]) == 1
    assert listed["watchlists"][0]["id"] == wid
    assert listed["watchlists"][0]["name"] == "Core Peers"
    assert listed["watchlists"][0]["compatible"] is True

    # Delete and verify 404 on repeat
    assert client2.delete(f"/api/v1/watchlists/{wid}").status_code == 200
    assert client2.delete(f"/api/v1/watchlists/{wid}").status_code == 404


def test_watchlist_flags_incompatible_snapshot_without_silently_replacing(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"

    # Save a watchlist under a second synthetic snapshot with renamed ticker? Instead store via AppStore directly
    from finsight.app_store import AppStore
    from finsight.auth import hash_password

    store = AppStore(app_db)
    u = store.create_user("analyst@example.com", "Analyst", hash_password("Password123!"))
    store.create_watchlist("SEC Big Tech", ["AAPL", "MSFT"], [2024], "sec_five_fy22_24", user_id=u["id"])

    client = _auth(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=False)
    res = client.get("/api/v1/watchlists").json()
    w = res["watchlists"][0]
    assert w["compatible"] is False
    assert w["missing_tickers"] == ["AAPL", "MSFT"]
