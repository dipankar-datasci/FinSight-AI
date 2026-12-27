import pytest
from finsight.agent import Engine
from finsight.schemas import Query


@pytest.fixture(scope="module", params=["semantic", "legacy"])
def guarded_engine(snapshot, request):
    return Engine(
        snapshot,
        backend="rules",
        reranker="lexical",
        query_router=request.param,
    )


@pytest.mark.parametrize("question", [
    "What was the combined total revenue of ALP and BRV in FY2024?",
    "How much more revenue did BRV earn than ALP in FY2024?",
    "Did ALP earn less revenue than BRV in FY2024?",
    "What was the difference in revenue between ALP and BRV in FY2024?",
    "Which company had the highest revenue in FY2024?",
    "What was the average revenue of ALP and BRV in FY2024?",
])
def test_unsupported_operation_stops_before_execution(
    guarded_engine, question
):
    result = guarded_engine.query(
        Query(
            question=question,
            tickers=["ALP", "BRV"],
            fiscal_years=[2024],
        )
    )

    assert result["status"] == "clarification_needed", result
    assert result["missing"]
    assert not result["table"]
    assert not result["claims"]
    assert not result["citations"]
    assert not any(
        event["node"] == "execute"
        for event in result["trace"]
    )


@pytest.mark.parametrize("question,tickers", [
    ("Compare revenue for ALP and BRV in FY2024.", ["ALP", "BRV"]),
    ("What was total revenue for ALP in FY2024?", ["ALP"]),
    ("Calculate operating margin for ALP in FY2024.", ["ALP"]),
])
def test_supported_financial_queries_still_work(
    guarded_engine, question, tickers
):
    result = guarded_engine.query(
        Query(
            question=question,
            tickers=tickers,
            fiscal_years=[2024],
        )
    )

    assert result["status"] == "answered", result
    assert result["table"]
    assert result["citations"]