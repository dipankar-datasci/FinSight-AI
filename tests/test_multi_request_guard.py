import pytest
from finsight.agent import Engine
from finsight.conversations import resolve_follow_up
from finsight.schemas import Query


@pytest.fixture(scope="module", params=["semantic", "legacy"])
def research_engine(snapshot, request):
    return Engine(snapshot, backend="rules", reranker="lexical", query_router=request.param)


@pytest.mark.parametrize("question,expected", [
    ("What is the capital of France?", "unsupported"),
    ("What was ALP revenue in FY2024 and what is the capital of France?", "unsupported"),
    ("What was ALP revenue in FY2024? Also write a poem about revenue.", "unsupported"),
    ("What was ALP revenue in FY2024 and tell me the weather today.", "unsupported"),
    ("What was ALP revenue in FY2024; explain the quadratic formula.", "unsupported"),
    ("What was ALP revenue in FY2024 and who won the match?", "clarification_needed"),
])
def test_unrecognized_request_stops_before_execution(research_engine, question, expected):
    result = research_engine.query(Query(
        question=question, tickers=["ALP"], fiscal_years=[2024]
    ))
    assert result["status"] == expected, result
    assert not result["table"]
    assert not result["claims"]
    assert not result["citations"]
    assert result["missing"]
    assert not any(event["node"] == "execute" for event in result["trace"])


@pytest.mark.parametrize("question,metrics", [
    ("Compare ALP revenue and net income in FY2024.", {"revenue", "net_income"}),
    ("What was ALP revenue in FY2024 and what was its net income?", {"revenue", "net_income"}),
    ("What was ALP revenue in FY2024? Also explain supply chain risks.", {"revenue"}),
])
def test_supported_multi_request_still_works(research_engine, question, metrics):
    result = research_engine.query(Query(
        question=question, tickers=["ALP"], fiscal_years=[2024]
    ))
    assert result["status"] == "answered", result
    assert {row["metric"] for row in result["table"]} == metrics
    assert result["citations"]
    if "risks" in question:
        assert result["claims"]


@pytest.mark.parametrize("message,action", [
    ("What was its revenue and what is the capital of France?", "unsupported"),
    ("What about FY2023 and who won the match?", "clarify"),
    ("What about 2023 and who won the match?", "clarify"),
    ("How much more revenue did it earn?", "clarify"),
    ("Which is higher?", "clarify"),
    ("And net income?", "query"),
    ("What about 2023?", "query"),
])
def test_followup_guard_runs_before_context_rewriting(message, action):
    context = {
        "tickers": ["ALP"], "fiscal_years": [2024],
        "metrics": ["revenue"], "topic": "",
    }
    result = resolve_follow_up(message, context, {"ALP", "BRV"}, {2023, 2024})
    assert result.action == action, result


def test_chat_api_preserves_context_and_mixed_followup(snapshot, tmp_path):
    from fastapi.testclient import TestClient
    from finsight.api import create_app

    app = create_app(snapshot=snapshot.name, home=snapshot.parent, backend="rules",
                     reranker="lexical", app_db=tmp_path / "app.sqlite")
    with TestClient(app) as client:
        auth = client.post("/api/v1/auth/register", json={
            "email": "guard-check@example.com",
            "password": "Password123!",
            "display_name": "Test Analyst",
        })
        assert auth.status_code == 200
        client.headers.update({"X-CSRF-Token": auth.json()["csrf_token"]})
        created = client.post("/api/v1/conversations", json={
            "title": "Research Chat", "tickers": ["ALP"], "fiscal_years": [2024],
        })
        assert created.status_code == 200
        endpoint = "/api/v1/conversations/" + created.json()["id"] + "/messages"

        def ask(message):
            response = client.post(endpoint, json={"message": message})
            assert response.status_code == 200, response.text
            return response.json()

        good = ask("What was ALP revenue in FY2024?")
        assert good["messages"][-1]["status"] == "answered"
        context = good["last_context"]

        blocked = ask("What was its revenue and what is the capital of France?")
        payload = blocked["messages"][-1]["payload"]
        assert payload["status"] == "unsupported"
        assert not payload["table"] and not payload["claims"] and not payload["citations"]
        assert blocked["last_context"] == context

        followup = ask("And net income and supply chain risks?")
        result = followup["messages"][-1]["payload"]
        assert result["status"] == "answered", result
        assert {row["metric"] for row in result["table"]} == {"net_income"}
        assert result["claims"]
