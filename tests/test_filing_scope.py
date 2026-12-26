"""Tests for strict single-filing AI assistant (F1) scope and isolation."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.demo import init_demo
from finsight.retrieval import build_index


def _make_demo_home(tmp_path):
    snap = tmp_path / "demo"
    init_demo(snap)
    build_index(snap, "hash", "cpu")
    return tmp_path


def _auth_client(app):
    client = TestClient(app)
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "analyst@example.com", "password": "Password123!", "display_name": "Analyst"},
    )
    assert res.status_code == 200
    client.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})
    return client


def test_filing_query_strict_scope_and_isolation(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    client = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=tmp_path / "app1.sqlite"))

    uni = client.get("/api/v1/universe").json()
    c0 = uni["companies"][0]
    c1 = uni["companies"][1]
    latest_y = sorted(c0["years"], key=lambda r: r["year"])[-1]
    doc_id = latest_y["doc_id"]
    yr = latest_y["year"]

    # 1. Valid numeric + narrative request inside locked filing
    r_num = client.post(
        "/api/v1/filings/query",
        json={"doc_id": doc_id, "question": "What was revenue and operating income?"},
    )
    assert r_num.status_code == 200
    b_num = r_num.json()
    assert b_num["status"] == "answered"
    assert b_num["filing_scope"]["doc_id"] == doc_id
    assert b_num["scope"] == {"tickers": [c0["ticker"]], "fiscal_years": [yr]}
    assert all(c["doc_id"] == doc_id for c in b_num["citations"])

    r_text = client.post(
        "/api/v1/filings/query",
        json={"doc_id": doc_id, "question": "What supplier or supply chain risks were disclosed?"},
    )
    assert r_text.status_code == 200
    b_text = r_text.json()
    assert b_text["status"] in {"answered", "partial"}
    assert all(c["doc_id"] == doc_id for c in b_text["citations"])

    # 2. Cross-company conflict must be rejected cleanly
    r_other_co = client.post(
        "/api/v1/filings/query",
        json={"doc_id": doc_id, "question": f"What was {c1['ticker']} revenue in {yr}?"},
    )
    assert r_other_co.status_code == 200
    assert r_other_co.json()["status"] == "clarification_needed"
    assert r_other_co.json()["citations"] == []

    # 3. Cross-year conflict must be rejected cleanly
    other_yr = c0["years"][0]["year"] if c0["years"][0]["year"] != yr else yr - 1
    r_other_yr = client.post(
        "/api/v1/filings/query",
        json={"doc_id": doc_id, "question": f"What was revenue in {other_yr}?"},
    )
    assert r_other_yr.status_code == 200
    assert r_other_yr.json()["status"] == "clarification_needed"

    # 4. Cross-filing revenue growth disallowed in strict single-filing mode
    r_growth = client.post(
        "/api/v1/filings/query",
        json={"doc_id": doc_id, "question": "What was revenue growth percentage?"},
    )
    assert r_growth.status_code == 200
    assert r_growth.json()["status"] == "clarification_needed"
    assert "prior fiscal year" in r_growth.json()["missing"][0].lower()

    # 5. Unknown doc_id -> 404; old /api/v1/query forbids extra doc_id field -> 422
    assert client.post("/api/v1/filings/query", json={"doc_id": "nonexistent-doc", "question": "Revenue?"}).status_code == 404
    assert (
        client.post(
            "/api/v1/query",
            json={"doc_id": doc_id, "question": "Revenue?", "tickers": [c0["ticker"]], "fiscal_years": [yr]},
        ).status_code
        == 422
    )


def test_ambiguous_manifest_doc_id_fails_safely(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    manifest_path = home / "demo" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dup_doc_id = manifest["documents"][0]["doc_id"]
    manifest["documents"][1]["doc_id"] = dup_doc_id
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    client = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=tmp_path / "app2.sqlite"))
    res = client.post("/api/v1/filings/query", json={"doc_id": dup_doc_id, "question": "Revenue?"})
    assert res.status_code == 409
