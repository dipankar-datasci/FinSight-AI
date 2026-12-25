"""Ensure syntactically valid model plans cannot add or drop financial tasks."""
import pytest
from finsight.models import OllamaBackend
from finsight.schemas import Query, Plan

@pytest.mark.parametrize("question,proposal,expected_intent,expected_metrics",[
    ("What supply chain risks are disclosed?", {"intent":"mixed","metrics":["revenue_growth_pct","net_margin_pct"]}, "narrative", []),
    ("What supply chain risks are disclosed?", {"intent":"numeric","metrics":[]}, "narrative", []),
    ("What was the revenue?", {"intent":"numeric","metrics":["revenue","net_income"]}, "numeric", ["revenue"]),
    ("Compare revenue and supply chain risks", {"intent":"narrative","metrics":[]}, "mixed", ["revenue"]),
])
def test_scope_guard(engine,monkeypatch,question,proposal,expected_intent,expected_metrics):
    calls=[]
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            if schema is Plan:
                calls.append(payload["allowed_metrics"])
                return {**proposal,"narrative_query":"supply chain risks","reason":""}
            return {"quotes":[]}
    monkeypatch.setattr(engine,"model",Model())
    r=engine.query(Query(question=question,tickers=["ALP"],fiscal_years=[2024]))
    plan=next(x for x in r["trace"] if x["node"]=="plan")
    assert calls==[expected_metrics]
    assert plan["intent"]==expected_intent and plan["metrics"]==expected_metrics
    assert "query-scope guard" in plan["warning"]
    assert plan["model_proposal"]==proposal
    assert plan["validation_errors"]==[]
    tools=[t["tool"] for n in r["trace"] for t in n.get("tools",[])]
    assert ("financial_sql" in tools)==bool(expected_metrics)
    assert ("document_search" in tools)==(expected_intent!="numeric")
    assert {x["metric"] for x in r["table"]}==set(expected_metrics)

def test_ambiguous_numeric_question_requires_clarification(engine,monkeypatch):
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            assert schema is Plan
            return {"intent":"numeric","metrics":["revenue"],"narrative_query":"","reason":"numeric"}
    monkeypatch.setattr(engine,"model",Model())
    r=engine.query(Query(question="Give me the number",tickers=["ALP"],fiscal_years=[2024]))
    assert r["status"]=="clarification_needed"
    assert not r["table"]
    assert "clarification required" in next(e for e in r["trace"] if e["node"]=="plan")["warning"]

def test_empty_metric_candidates_schema(monkeypatch):
    seen=[]
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"message":{"content":'{"intent":"narrative","metrics":[],"narrative_query":"supplier risks","reason":""}'}}
    def post(url,**kwargs):
        seen.append(kwargs["json"])
        return Response()
    monkeypatch.setattr("finsight.models.requests.post",post)
    obj=OllamaBackend().generate_structured("Plan",{"question":"supplier risks","allowed_metrics":[]},Plan)
    assert Plan.model_validate(obj).metrics==[]
    m=seen[0]["format"]["properties"]["metrics"]
    assert m["maxItems"]==0 and "enum" not in m["items"]
