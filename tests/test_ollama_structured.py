"""Offline contracts for Ollama's JSON schema output and fallback diagnostics."""
import json
from finsight.models import OllamaBackend
from finsight.schemas import Query, Plan, QuoteSelection

def test_ollama_structured_planner_request(monkeypatch):
    captured=[]
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {"message":{"content":json.dumps({"intent":"narrative","metrics":[],"narrative_query":"supplier risks","reason":"disclosure"})}}
    def post(url,**kwargs):
        captured.append(kwargs["json"])
        return Response()
    monkeypatch.setattr("finsight.models.requests.post",post)
    payload={"question":"What supply chain risks are disclosed?","scope":{"tickers":["AAPL"],"years":[2024]},"allowed_metrics":["revenue","operating_income"]}
    obj=Plan.model_validate(OllamaBackend().generate_structured("Return a plan",payload,Plan))
    req=captured[0]
    assert obj.intent=="narrative" and obj.metrics==[]
    assert req["format"]["additionalProperties"] is False
    assert set(req["format"]["required"])=={"intent","metrics","narrative_query","reason"}
    assert req["format"]["properties"]["metrics"]["items"]["enum"]==payload["allowed_metrics"]
    assert req["options"]["num_predict"]==256

def test_ollama_evidence_schema_request(monkeypatch):
    captured=[]
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"message":{"content":'{"quotes": []}'}}
    def post(url,**kwargs):
        captured.append(kwargs["json"])
        return Response()
    monkeypatch.setattr("finsight.models.requests.post",post)
    assert QuoteSelection.model_validate(OllamaBackend().generate_structured("Select evidence",{"evidence":[]},QuoteSelection)).quotes==[]
    assert captured[0]["format"]["required"]==["quotes"]
    assert "Quote" in captured[0]["format"]["$defs"]

def test_engine_uses_schema_and_preserves_fallback(engine,monkeypatch):
    captured=[]
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            captured.append(schema)
            if schema is Plan:
                # Deliberately invalid: verifies the fallback still works, with details.
                return {"intent":"invalid","metrics":[]}
            return {"quotes":[]}
    monkeypatch.setattr(engine,"model",Model())
    result=engine.query(Query(question="What supply chain risks are disclosed?",tickers=["ALP"],fiscal_years=[2024]))
    event=next(e for e in result["trace"] if e["node"]=="plan")
    assert event["intent"]=="narrative"
    assert "deterministic routing used" in event["warning"]
    assert any(e["field"]=="intent" for e in event["validation_errors"])
    assert captured==[Plan,QuoteSelection]

def test_engine_valid_plan_uses_tool_without_fallback(engine,monkeypatch):
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            assert schema is Plan
            return {"intent":"numeric","metrics":["revenue"],"narrative_query":"","reason":"numeric"}
    monkeypatch.setattr(engine,"model",Model())
    r=engine.query(Query(question="What was the revenue?",tickers=["ALP"],fiscal_years=[2024]))
    assert r["status"]=="answered" and r["intent"]=="numeric"
    plan=next(e for e in r["trace"] if e["node"]=="plan")
    assert plan["warning"]=="" and not plan["validation_errors"]
    assert any(t["tool"]=="financial_sql" for e in r["trace"] for t in e.get("tools",[]))
