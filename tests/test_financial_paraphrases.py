import pytest
from finsight.agent import Engine
from finsight.query_understanding import metric_mentions
from finsight.schemas import Query


@pytest.fixture(scope="module")
def financial_engine(snapshot):
    return Engine(snapshot, backend="rules", reranker="lexical", query_router="semantic")


@pytest.mark.parametrize("question,metric", [
    ("How much cash did ALP generate through its day-to-day operating activities in FY2024?", "operating_cash_flow"),
    ("How much cash was generated from normal operating activities?", "operating_cash_flow"),
    ("Report cash provided by operating activities.", "operating_cash_flow"),
    ("What was ALP's total balance sheet asset value at FY2024 year-end?", "assets"),
    ("What was the total asset value of BRV in FY2024?", "assets"),
    ("Show the total value of assets in FY2024.", "assets"),
    ("What were current assets in FY2024?", "current_assets"),
    ("What was the cash balance in FY2024?", "cash_and_equivalents"),
])
def test_financial_paraphrase_resolves_exact_metric(financial_engine, question, metric):
    ticker = "BRV" if "BRV" in question else "ALP"
    result = financial_engine.query(Query(question=question, tickers=[ticker], fiscal_years=[2024]))
    assert result["status"] == "answered", result
    assert len(result["table"]) == 1
    row = result["table"][0]
    assert (row["ticker"], row["fiscal_year"], row["metric"], row["status"]) == (ticker, 2024, metric, "ok")
    assert row["evidence_ids"]
    assert result["citations"]


@pytest.mark.parametrize("question", [
    "How much cash did ALP generate through its investing activities in FY2024?",
    "How much cash did ALP generate through financing activities in FY2024?",
    "How much cash did ALP generate through its investing and operating activities?",
    "Report free cash flow.",
])
def test_other_cash_flow_types_do_not_map_to_operating_cash_flow(financial_engine, question):
    assert "operating_cash_flow" not in {m["metric"] for m in metric_mentions(question)}
    result = financial_engine.query(Query(question=question, tickers=["ALP"], fiscal_years=[2024]))
    assert result["status"] == "clarification_needed", result
    assert not result["table"]
