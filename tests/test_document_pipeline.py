"""Full-stack regressions; require the normal project test dependencies."""
from finsight.agent import document_question
from finsight.schemas import Query, Plan


def test_mixed_document_focus():
    q="Compare Alpine and Bravura's operating margins and supply chain risks."
    assert document_question(q,"mixed")=="supply chain risks."
    q="Explain supply chain risks and report operating cash flow."
    assert document_question(q,"mixed")=="Explain supply chain risks"
    q="Describe supply chain risks and competition."
    assert document_question(q,"narrative")==q


def test_rewrite_does_not_replace_original_retrieval_query(engine,monkeypatch):
    calls=[]
    search=engine.retriever.search
    def record(query,*args,**kwargs):
        calls.append(query)
        return search(query,*args,**kwargs)
    monkeypatch.setattr(engine.retriever,"search",record)
    class Model:
        name="fake_llm"
        def generate_structured(self,system,payload,schema):
            if schema is Plan:
                return {"intent":"narrative","metrics":[],"narrative_query":"unrelated technology",
                        "reason":"disclosure"}
            return {"quotes":[]}
    monkeypatch.setattr(engine,"model",Model())
    question="What supply chain risks were disclosed?"
    r=engine.query(Query(question=question,tickers=["ALP"],fiscal_years=[2024]))
    assert calls and calls[0]==question
    assert r["status"]=="answered" and r["claims"]
    assert any(n["node"]=="compose" and n["candidate_count"]>0 for n in r["trace"])


def test_verification_rejects_irrelevant_exact_quote_and_limits_duplicates(engine):
    relevant_text="A supplier shortage could delay shipments."
    irrelevant="The company operates an orbital ground station."
    e={"a":{"id":"a","ticker":"ALP","fiscal_year":2024,"kind":"text","section":"1a","text":relevant_text},
       "b":{"id":"b","ticker":"ALP","fiscal_year":2024,"kind":"text","section":"1a","text":irrelevant}}
    state={"quotes":[{"id":"b","quote":irrelevant},{"id":"a","quote":relevant_text},
                     {"id":"a","quote":relevant_text}],"evidence":e,"table":[],
           "query":{"question":"What supplier shortage risks arise?"},"plan":{"intent":"narrative"}}
    checked=engine.verify(state)
    assert checked["repair_needed"] and checked["quotes"]==[{"id":"a","quote":relevant_text}]
