"""Ensure fictional test data is never presented as actual SEC-reported facts."""
import pytest
from fastapi.testclient import TestClient

from finsight.agent import Engine
from finsight.api import create_app
from finsight.conversations import build_turn_summary
from finsight.memos import render_memo_markdown
from finsight.schemas import Query


@pytest.mark.parametrize("kind, expected, excluded", [
    ("synthetic", "fictional demo data", "from SEC XBRL data"),
    ("sec", "SEC XBRL data", "fictional demo data"),
    (None, "unconfirmed provenance", "from SEC XBRL data"),
])
def test_numeric_summary_distinguishes_data_source(kind, expected, excluded):
    summary = build_turn_summary({
        "dataset_kind": kind, "status": "answered",
        "table": [{"status": "ok"}],
    })
    assert expected in summary
    assert excluded not in summary


@pytest.mark.parametrize("kind, expected", [
    ("synthetic", "fictional report"),
    ("sec", "Form 10-K"),
    ("unknown", "source excerpt"),
])
def test_narrative_summary_uses_snapshot_kind(kind, expected):
    summary = build_turn_summary({"dataset_kind": kind, "status": "answered", "claims": [{}]})
    assert expected in summary
    if kind != "sec":
        assert "Form 10-K" not in summary


def test_synthetic_engine_carries_notice(snapshot):
    e = Engine(snapshot, backend="rules", reranker="lexical", query_router="semantic")
    res = e.query(Query(question="What was revenue for ALP in FY2024?", tickers=["ALP"], fiscal_years=[2024]))
    assert res["status"] == "answered"
    assert res["dataset_kind"] == "synthetic"
    assert any("fictional" in item.lower() for item in res["limitations"])
    assert res["table"] and res["citations"]


@pytest.mark.parametrize("kind, expected", [
    ("synthetic", "Synthetic demo data"),
    ("sec", "Historical SEC filings only"),
    ("unknown", "Provenance unconfirmed"),
])
def test_standalone_memo_export_has_provenance(kind, expected):
    md = render_memo_markdown({
        "title": "Portfolio memo", "template": "company_brief",
        "snapshot_id": "sample", "dataset_kind": kind,
        "snapshot_fingerprint": "fingerprint", "updated_at": "2026-01-01",
        "scope": {"tickers": ["ALP"], "fiscal_years": [2024]},
        "items": [],
    })
    assert expected in md
    if kind != "sec":
        assert "Historical SEC filings only" not in md


def test_api_evidence_and_screening_preserve_dataset_kind(snapshot, tmp_path):
    client = TestClient(create_app(snapshot=snapshot.name, home=snapshot.parent,
                                  backend="rules", reranker="lexical",
                                  app_db=tmp_path / "provenance.sqlite"))
    response = client.post("/api/v1/auth/register", json={
        "email": "provenance@example.com", "display_name": "Test",
        "password": "Password123!",
    })
    assert response.status_code == 200
    client.headers.update({"X-CSRF-Token": response.json()["csrf_token"]})
    universe = client.get("/api/v1/universe").json()
    assert universe["kind"] == "synthetic"
    analytics = client.get("/api/v1/analytics", params={"tickers": "ALP", "metrics": "revenue"}).json()
    fact = client.get("/api/v1/evidence/" + analytics["citations"][0]["id"]).json()
    assert fact["dataset_kind"] == "synthetic"
    assert fact["snapshot_id"] == snapshot.name
    assert fact["source_url"] is None
    q = client.post("/api/v1/query", json={
        "question": "What supply chain risks did ALP disclose in FY2024?",
        "tickers": ["ALP"], "fiscal_years": [2024], "mode": "agentic",
    }).json()
    text = client.get("/api/v1/evidence/" + q["citations"][0]["id"]).json()
    assert text["dataset_kind"] == "synthetic"
    assert text["source_url"] is None
    n = client.post("/api/v1/screening/numeric", json={
        "tickers": ["ALP"], "fiscal_year": 2024, "check_ids": ["liquidity"],
    })
    assert n.status_code == 200, n.text
    assert n.json()["dataset_kind"] == "synthetic"
    d = client.post("/api/v1/screening/disclosure", json={
        "tickers": ["ALP"], "fiscal_year": 2024, "check_id": "supply_chain",
    })
    assert d.status_code == 200, d.text
    assert d.json()["dataset_kind"] == "synthetic"
