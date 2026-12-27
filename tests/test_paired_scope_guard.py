import pytest
from finsight.agent import Engine
from finsight.schemas import Query


@pytest.fixture(scope="module", params=["semantic", "legacy"])
def scoped_engine(snapshot, request):
    return Engine(snapshot, backend="rules", reranker="lexical", query_router=request.param)


@pytest.mark.parametrize("question,tickers,years", [
    ("Compare ALP FY2023 and BRV FY2024 revenue.", ["ALP", "BRV"], [2023, 2024]),
    ("Compare FY2023 ALP revenue and FY2024 BRV revenue.", ["ALP", "BRV"], [2023, 2024]),
    ("Compare ALP FY23 and BRV FY24 revenue.", ["ALP", "BRV"], [2023, 2024]),
    ("Compare ALP and BRV revenue in FY2023 and FY2024 respectively.", ["ALP", "BRV"], [2023, 2024]),
    ("Compare ALP revenue and BRV net income in FY2024.", ["ALP", "BRV"], [2024]),
    ("Compare ALP revenue in FY2023 and net income in FY2024.", ["ALP"], [2023, 2024]),
    ("Compare ALP and BRV revenue and net income respectively in FY2024.", ["ALP", "BRV"], [2024]),
    ("Compare Alpine FY2023 and Bravura FY2024 revenue.", ["ALP", "BRV"], [2023, 2024]),
])
def test_paired_scope_requires_clarification(scoped_engine, question, tickers, years):
    result = scoped_engine.query(Query(question=question, tickers=tickers, fiscal_years=years))
    assert result["status"] == "clarification_needed", result
    assert "shared scopes only" in result["missing"][0]
    assert not result["table"] and not result["claims"] and not result["citations"]
    assert not any(event["node"] == "execute" for event in result["trace"])


@pytest.mark.parametrize("question,tickers,years,metrics", [
    ("Compare revenue for ALP and BRV in FY2023 and FY2024.",
     ["ALP", "BRV"], [2023, 2024], {"revenue"}),
    ("Compare FY2023 and FY2024 revenue for ALP and BRV.",
     ["ALP", "BRV"], [2023, 2024], {"revenue"}),
    ("Compare ALP and BRV revenue and net income in FY2024.",
     ["ALP", "BRV"], [2024], {"revenue", "net_income"}),
    ("Compare revenue and net income of ALP in FY2023 and FY2024.",
     ["ALP"], [2023, 2024], {"revenue", "net_income"}),
    ("Compare ALP and BRV revenue and net income in FY2023 and FY2024.",
     ["ALP", "BRV"], [2023, 2024], {"revenue", "net_income"}),
    ("Compare revenue for ALP and BRV in FY22 through FY24.",
     ["ALP", "BRV"], [2022, 2023, 2024], {"revenue"}),
    ("Compare revenue and net income.",
     ["ALP", "BRV"], [2023, 2024], {"revenue", "net_income"}),
])
def test_shared_scope_grid_still_works(scoped_engine, question, tickers, years, metrics):
    result = scoped_engine.query(Query(question=question, tickers=tickers, fiscal_years=years))
    assert result["status"] == "answered", result
    expected = {(t, y, m) for t in tickers for y in years for m in metrics}
    assert {(row["ticker"], row["fiscal_year"], row["metric"])
            for row in result["table"]} == expected
    assert len(result["table"]) == len(expected)
    assert result["citations"]


def test_short_fiscal_year_narrows_selected_scope(scoped_engine):
    result = scoped_engine.query(Query(
        question="What was ALP revenue in FY23?",
        tickers=["ALP"], fiscal_years=[2023, 2024],
    ))
    assert result["status"] == "answered", result
    assert result["scope"]["fiscal_years"] == [2023]
    assert len(result["table"]) == 1
    assert result["table"][0]["fiscal_year"] == 2023


def test_chat_followup_uses_same_inclusive_range():
    from finsight.conversations import resolve_follow_up

    ctx = {
        "tickers": ["ALP"], "fiscal_years": [2024],
        "metrics": ["revenue"], "topic": "",
    }
    good = resolve_follow_up("What about FY22 through FY24?", ctx, {"ALP"}, {2022, 2023, 2024})
    assert good.action == "query"
    assert good.fiscal_years == [2022, 2023, 2024]
    invalid = resolve_follow_up("What about FY24 through FY22?", ctx, {"ALP"}, {2022, 2023, 2024})
    assert invalid.action == "clarify"
    assert "range" in invalid.reason


def test_chat_api_blocks_paired_scope(snapshot, tmp_path):
    from fastapi.testclient import TestClient
    from finsight.api import create_app

    app = create_app(snapshot=snapshot.name, home=snapshot.parent, backend="rules",
                     reranker="lexical", app_db=tmp_path / "app.sqlite")
    with TestClient(app) as client:
        auth = client.post("/api/v1/auth/register", json={
            "email": "scope-check@example.com",
            "password": "Password123!",
            "display_name": "Test Analyst",
        })
        assert auth.status_code == 200
        client.headers.update({"X-CSRF-Token": auth.json()["csrf_token"]})
        created = client.post("/api/v1/conversations", json={
            "title": "Research Chat", "tickers": ["ALP", "BRV"], "fiscal_years": [2023, 2024],
        })
        assert created.status_code == 200
        endpoint = "/api/v1/conversations/" + created.json()["id"] + "/messages"
        response = client.post(endpoint, json={
            "message": "Compare ALP FY23 and BRV FY24 revenue."
        })
        assert response.status_code == 200, response.text
        result = response.json()["messages"][-1]["payload"]
        assert result["status"] == "clarification_needed", result
        assert not result["table"] and not result["claims"] and not result["citations"]
