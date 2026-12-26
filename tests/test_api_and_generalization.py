"""Tests for expanded API endpoints and unified hybrid query generalization guards."""
from __future__ import annotations

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from finsight.api import create_app
from finsight.demo import init_demo
from finsight.query_understanding import DomainCheck, SemanticMapper, _clauses, route
from finsight.retrieval import build_index
from finsight.schemas import Plan


class _DummyEmbedder:
    kind = "hash"


class _DummyModel:
    def __init__(self, name: str = "rules"):
        self.name = name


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


def test_universe_and_analytics_endpoints(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    client = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=tmp_path / "app.sqlite"))

    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["query_router"] == "semantic"

    u = client.get("/api/v1/universe")
    assert u.status_code == 200
    uni = u.json()
    assert uni["snapshot"] == "demo"
    assert len(uni["companies"]) >= 3
    assert uni["chunks_count"] > 0
    assert uni["facts_count"] > 0
    assert "doc_id" in uni["companies"][0]["years"][0]

    t0 = uni["companies"][0]["ticker"]
    t1 = uni["companies"][1]["ticker"]
    a = client.get("/api/v1/analytics", params={"tickers": f"{t0},{t1}", "metrics": "revenue,operating_margin_pct"})
    assert a.status_code == 200
    data = a.json()
    assert data["tickers"] == [t0, t1]
    assert data["metrics"] == ["revenue", "operating_margin_pct"]
    assert len(data["rows"]) == 2 * len(data["years"]) * 2
    assert len(data["calculations"]) > 0
    assert len(data["citations"]) > 0

    bad_ticker = client.get("/api/v1/analytics", params={"tickers": "UNKNOWN"})
    assert bad_ticker.status_code == 400

    bad_metric = client.get("/api/v1/analytics", params={"metrics": "ebitda"})
    assert bad_metric.status_code == 400


def test_evidence_context_endpoint(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(tmp_path / "reports"))
    client = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=tmp_path / "app_ev.sqlite"))

    # Fetch a real fact citation ID and text chunk citation ID via /api/v1/analytics & /api/v1/query
    uni = client.get("/api/v1/universe").json()
    t0 = uni["companies"][0]["ticker"]
    y0 = uni["companies"][0]["years"][0]["year"]
    analytics = client.get("/api/v1/analytics", params={"tickers": t0, "metrics": "revenue"}).json()
    fact_id = analytics["citations"][0]["id"]

    ev_fact = client.get(f"/api/v1/evidence/{fact_id}")
    assert ev_fact.status_code == 200
    fbody = ev_fact.json()
    assert fbody["kind"] == "fact"
    assert fbody["ticker"] == t0
    assert fbody["locator"]

    q = client.post(
        "/api/v1/query",
        json={"question": "What supply chain or supplier risks were disclosed?", "tickers": [t0], "fiscal_years": [y0], "mode": "reranked"},
    ).json()
    chunk_id = q["citations"][0]["id"] if q["citations"] else q["retrieved"][0]
    ev_text = client.get(f"/api/v1/evidence/{chunk_id}")
    assert ev_text.status_code == 200
    tbody = ev_text.json()
    assert tbody["kind"] == "text"
    assert tbody["target_text"]
    assert tbody["locator"]

    assert client.get("/api/v1/evidence/bad!id").status_code == 400
    assert client.get("/api/v1/evidence/nonexistent123").status_code == 404


def test_evaluations_discovery_filters_routing_reports(tmp_path, monkeypatch):
    home = _make_demo_home(tmp_path)
    reports = tmp_path / "reports"
    (reports / "answer_run").mkdir(parents=True)
    (reports / "answer_run" / "run_config.json").write_text(
        json.dumps({"snapshot": "demo", "dataset_kind": "synthetic", "backend": "rules", "query_router": "semantic"}),
        encoding="utf-8",
    )
    (reports / "answer_run" / "metrics.json").write_text(
        json.dumps({"agentic": {"n": 10, "task_success": 0.9, "numeric_accuracy": 1.0}}),
        encoding="utf-8",
    )
    (reports / "routing_run").mkdir(parents=True)
    (reports / "routing_run" / "run_config.json").write_text(
        json.dumps({"snapshot": "demo", "evaluation_type": "routing_only", "router": "semantic", "backend": "rules"}),
        encoding="utf-8",
    )
    (reports / "routing_run" / "metrics.json").write_text(
        json.dumps({"n": 20, "routing_success": 0.95, "status_accuracy": 1.0, "unsafe_ready_count": 0}),
        encoding="utf-8",
    )
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    monkeypatch.delenv("FINSIGHT_EVAL_REPORT", raising=False)

    client = _auth_client(create_app(snapshot="demo", home=home, backend="rules", reranker="lexical", app_db=tmp_path / "app_eval.sqlite"))
    res = client.get("/api/v1/evaluations")
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is True
    assert body["report_id"] == "answer_run"
    assert [h["id"] for h in body["history"]] == ["answer_run"]
    assert [r["id"] for r in body["routing_benchmarks"]] == ["routing_run"]

    selected = client.get("/api/v1/evaluations", params={"report_id": "answer_run"})
    assert selected.status_code == 200
    assert selected.json()["report_id"] == "answer_run"

    routing_rejected = client.get("/api/v1/evaluations", params={"report_id": "routing_run"})
    assert routing_rejected.status_code == 404


def test_boundary_and_ambiguity_guards():
    mapper = SemanticMapper(_DummyEmbedder())
    model = _DummyModel("rules")

    def no_llm(*_args, **_kwargs):
        raise AssertionError("structured LLM should not be called here")

    r_sub_annual = route("What was Apple's Q2 2024 revenue?", model, mapper, no_llm)
    assert r_sub_annual.plan.intent == "clarification_needed"
    assert "quarterly" in r_sub_annual.missing.lower()

    r_sub_unit = route("How much AWS segment revenue did Amazon report in 2024?", model, mapper, no_llm)
    assert r_sub_unit.plan.intent == "clarification_needed"
    assert "segment" in r_sub_unit.missing.lower()

    r_ambig_margin = route("What was Apple's margin in 2024?", model, mapper, no_llm)
    assert r_ambig_margin.plan.intent == "clarification_needed"
    assert "operating margin" in r_ambig_margin.missing.lower()

    r_clear_margin = route("What was Apple's operating margin in 2024?", model, mapper, no_llm)
    assert r_clear_margin.plan.intent == "numeric"
    assert r_clear_margin.plan.metrics == ["operating_margin_pct"]

    r_total_loss = route("What was Microsoft's total loss in 2023?", model, mapper, no_llm)
    assert r_total_loss.plan.intent == "clarification_needed"


def test_clause_splitting_ratio_composition_and_risk_delta():
    mapper = SemanticMapper(_DummyEmbedder())
    model = _DummyModel("rules")

    def no_llm(*_args, **_kwargs):
        raise AssertionError("structured LLM should not be called here")

    assert len(_clauses("How much profit was left after every expense and tax?")) == 1
    assert len(_clauses("Compare Microsoft revenue and summarize risk factors")) == 2

    r_ratio = route(
        "What is the ratio of current assets and current liabilities for Apple in 2024?",
        model,
        mapper,
        no_llm,
    )
    assert r_ratio.plan.intent == "numeric"
    assert r_ratio.plan.metrics == ["current_ratio"]

    r_risk_delta = route(
        "Compare Apple's supply chain risk factors in FY2022 versus FY2024.",
        model,
        mapper,
        no_llm,
        selected_years=[2022, 2024],
    )
    assert r_risk_delta.plan.intent == "risk_delta"

    r_narrative = route(
        "Summarize Apple's supply chain risk factors in FY2024.",
        model,
        mapper,
        no_llm,
        selected_years=[2024],
    )
    assert r_narrative.plan.intent == "narrative"


def test_domain_check_blocks_outside_domain_and_allows_corporate_research():
    mapper = SemanticMapper(_DummyEmbedder())
    model = _DummyModel("ollama")

    def out_of_domain(_schema, _prompt, _payload):
        return DomainCheck(category="outside_domain", reason="algebra question")

    r_out = route("What is the quadratic formula used for in algebra?", model, mapper, out_of_domain)
    assert r_out.plan.intent == "unsupported"
    assert r_out.warning == "outside_domain"

    def in_domain(_schema, _prompt, _payload):
        return DomainCheck(category="corporate_filing_research", reason="asks about business operations")

    r_in = route("What competitive pressures did the company highlight in its annual filing?", model, mapper, in_domain)
    assert r_in.plan.intent == "narrative"


def test_broad_item_1a_risk_summary_relevance_and_semantic_stem_tolerance():
    from finsight.evidence import relevant
    from finsight.query_understanding import MetricProposal

    assert relevant(
        "summarize key risk factors disclosed in item 1a",
        "Item 1A. Risk Factors. Our business faces cybersecurity, regulatory, and supply chain risks.",
        section="1a",
    )

    mapper = SemanticMapper(_DummyEmbedder())
    proposal = MetricProposal(metric="operating_cash_flow", span="operating cash flows generated from day-to-day operations")
    validated = mapper.validate(
        "What were the operating cash flows generated from daily operations in FY2024?",
        proposal,
    )
    assert validated is not None

