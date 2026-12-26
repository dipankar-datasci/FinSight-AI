"""Tests for persistent research memos, server provenance verification, and Markdown export (F3)."""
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
    ep = "/api/v1/auth/register" if register else "/api/v1/auth/login"
    body = (
        {"email": "analyst@example.com", "password": "Password123!", "display_name": "Analyst"}
        if register
        else {"email": "analyst@example.com", "password": "Password123!"}
    )
    res = client.post(ep, json=body)
    assert res.status_code == 200
    client.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})
    return client


def test_memo_lifecycle_persistence_provenance_and_markdown_export(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    app_db = tmp_path / "app_data" / "finsight.sqlite"

    client1 = _auth(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=True)
    uni = client1.get("/api/v1/universe").json()
    t0 = uni["companies"][0]["ticker"]
    t1 = uni["companies"][1]["ticker"]
    years = sorted(y["year"] for y in uni["companies"][0]["years"])[-2:]

    # Execute a verified research query to get a real server request_id
    q = client1.post(
        "/api/v1/query",
        json={"question": "What was revenue and operating margin?", "tickers": [t0], "fiscal_years": years, "mode": "agentic"},
    )
    assert q.status_code == 200
    req_id = q.json()["request_id"]

    # Reject invalid template ticker count (company_brief requires 1; peer_comparison requires 2)
    assert (
        client1.post(
            "/api/v1/memos",
            json={"title": "Bad", "template": "company_brief", "tickers": [t0, t1], "fiscal_years": years},
        ).status_code
        == 400
    )

    # Create memo and attach server-cached query_result
    created = client1.post(
        "/api/v1/memos",
        json={
            "title": f"{t0} & {t1} Multi-Year Peer Brief",
            "template": "peer_comparison",
            "tickers": [t0, t1],
            "fiscal_years": years,
            "notes": "Initial analyst commentary.",
            "tags": ["peer-review", "fy23-24"],
            "source_request_id": req_id,
        },
    )
    assert created.status_code == 200
    memo = created.json()
    mid = memo["id"]
    assert memo["is_historical_snapshot"] is False
    assert [it["item_type"] for it in memo["items"]] == ["analytics_snapshot", "query_result"]

    # Reject attaching a fabricated / expired request_id
    assert (
        client1.post(
            f"/api/v1/memos/{mid}/items",
            json={"item_type": "query_result", "source_request_id": "fake99999999"},
        ).status_code
        == 404
    )

    # Reject attaching a query whose scope exceeds the memo's tickers
    t2 = uni["companies"][2]["ticker"]
    q_other = client1.post(
        "/api/v1/query",
        json={"question": "What was revenue?", "tickers": [t2], "fiscal_years": years, "mode": "agentic"},
    ).json()
    assert (
        client1.post(
            f"/api/v1/memos/{mid}/items",
            json={"item_type": "query_result", "source_request_id": q_other["request_id"]},
        ).status_code
        == 400
    )

    # Edit analyst notes & tags without altering verified items
    patched = client1.patch(
        f"/api/v1/memos/{mid}",
        json={"notes": "Updated analyst commentary after filing review.", "tags": ["approved-draft"]},
    )
    assert patched.status_code == 200
    assert patched.json()["notes"] == "Updated analyst commentary after filing review."
    assert len(patched.json()["items"]) == 2

    # Simulate server restart and reopen identical memo
    client2 = _auth(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=app_db), register=False)
    reopened = client2.get(f"/api/v1/memos/{mid}")
    assert reopened.status_code == 200
    assert reopened.json()["notes"] == "Updated analyst commentary after filing review."
    assert len(reopened.json()["items"]) == 2

    # Markdown export contains all 7 sections and exact title
    md_res = client2.get(f"/api/v1/memos/{mid}/export.md")
    assert md_res.status_code == 200
    md_text = md_res.content.decode("utf-8")
    assert f"# {t0} & {t1} Multi-Year Peer Brief" in md_text
    assert "## 5. Analyst Notes" in md_text
    assert "## 7. Referenced Filings & Sources Appendix" in md_text

    # Delete item then delete memo
    q_item_id = reopened.json()["items"][1]["id"]
    assert client2.delete(f"/api/v1/memos/{mid}/items/{q_item_id}").status_code == 200
    assert len(client2.get(f"/api/v1/memos/{mid}").json()["items"]) == 1
    assert client2.delete(f"/api/v1/memos/{mid}").status_code == 200
    assert client2.get(f"/api/v1/memos/{mid}").status_code == 404
