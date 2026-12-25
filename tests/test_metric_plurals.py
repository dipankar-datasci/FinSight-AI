"""Regression for plural financial metric names in multi-company questions."""
import pytest
from finsight.agent import explicit_metrics, rule_plan
from finsight.schemas import Query, Plan

@pytest.mark.parametrize("question,expected",[
    ("operating margin", {"operating_margin_pct"}),
    ("operating margins", {"operating_margin_pct"}),
    ("operating profit margins", {"operating_margin_pct"}),
    ("operating cash flow margins", {"operating_cash_flow_margin_pct"}),
    ("net profit margins and revenues", {"net_margin_pct","revenue"}),
    ("revenue growth rates", {"revenue_growth_pct"}),
    ("current ratios and cash balances", {"current_ratio","cash_and_equivalents"}),
    ("operating incomes and operating cash flows", {"operating_income","operating_cash_flow"}),
    ("supply chain risks", set()),
    ("revenue growth and revenue", {"revenue_growth_pct","revenue"}),
    ("revenueful and marginal", set()),
])
def test_plural_aliases(question,expected):
    assert set(explicit_metrics(question))==expected

def test_real_question_routes_mixed():
    p=rule_plan("Compare Apple and Microsoft's operating margins and supply chain risks.")
    assert p.intent=="mixed"
    assert p.metrics==["operating_margin_pct"]

def test_plural_mixed_comparison(engine,monkeypatch):
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            if schema is Plan:
                assert payload["allowed_metrics"]==["operating_margin_pct"]
                return {"intent":"narrative","metrics":[],"narrative_query":"supply chain risks","reason":"risks"}
            return {"quotes":[]}
    monkeypatch.setattr(engine,"model",Model())
    r=engine.query(Query(question="Compare Alpine and Bravura's operating margins and supply chain risks.",
                         tickers=["ALP","BRV"],fiscal_years=[2024]))
    plan=next(e for e in r["trace"] if e["node"]=="plan")
    assert plan["intent"]=="mixed" and "query-scope guard" in plan["warning"]
    assert plan["metrics"]==["operating_margin_pct"]
    assert {(row["ticker"],row["metric"],row["status"]) for row in r["table"]}=={
        ("ALP","operating_margin_pct","ok"),("BRV","operating_margin_pct","ok")}
    assert len(r["calculations"])==2
    tools=[t for e in r["trace"] for t in e.get("tools",[])]
    assert {"financial_sql","decimal_calculator","document_search"}<={t["tool"] for t in tools}
    assert {t["ticker"] for t in tools if t["tool"]=="document_search"}=={"ALP","BRV"}
