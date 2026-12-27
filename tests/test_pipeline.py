from pathlib import Path
from decimal import Decimal
import copy, sqlite3
import pytest
from fastapi.testclient import TestClient
from finsight.common import load,read_jsonl
from finsight.ingest import select_filings,SECClient,verify_raw
from finsight.demo import COMPANIES,demo_values,TOPICS
from finsight.parse import parse_document
from finsight.facts import normalize_document,FactStore,compare,calculate
from finsight.schemas import Query
from finsight.retrieval import rrf,bm25,Retriever
from finsight.validate import validate
from finsight.api import create_app
from finsight.evaluation import fixture_cases,score_case,source_fact_lookup

def test_snapshot_integrity(snapshot):
    v=validate(snapshot)
    assert v["documents"]==9 and v["facts"]==81 and v["chunks"]>0

def test_original_not_amendment():
    recent={"accessionNumber":["a","b","c"],"form":["10-K","10-K/A","10-Q"],"reportDate":["2024-09-30"]*3}
    assert select_filings({"filings":{"recent":recent}},[2024])[2024]["accessionNumber"]=="a"

def test_duplicate_filing_rejected():
    with pytest.raises(ValueError):select_filings({"filings":{"recent":{"accessionNumber":["a","b"],"form":["10-K","10-K"],"reportDate":["2024-09-30"]*2}}},[2024])

def test_sec_identity():
    with pytest.raises(ValueError):SECClient("Test user@example.com")
    with pytest.raises(ValueError):SECClient("no-contact")

def test_sec_blocks_nonsec(snapshot):
    c=SECClient("Test test@valid.test")
    with pytest.raises(ValueError):c.get("https://example.org/file",snapshot/"test.json")

def test_toc_skipped_and_tables(snapshot):
    doc=load(snapshot/"manifest.json")["documents"][0]
    html="<html><p>Item 1A. Risk Factors</p><p>Item 2. Properties</p><p>Item 1A. Risk Factors</p><p>"+TOPICS["ALP"][0]+"</p><p>Item 7. MD&A</p><p>"+("Management monitors demand and revenue. " *6)+"</p><p>Item 8. Financial Statements</p><table><tr><th>Revenue</th><td>100</td></tr><tr><td>Operating income</td><td>25</td></tr></table><p>Item 9. Changes</p></html>"
    chunks,_=parse_document(html,doc)
    assert any("component suppliers" in c["text"] and c["section"]=="1a" for c in chunks)
    assert any(c["modality"]=="table" for c in chunks)

def test_normalization_filters_wrong_accession_and_quarter(snapshot):
    doc=load(snapshot/"manifest.json")["documents"][0]; raw=load(snapshot/doc["facts_path"])
    rows=raw["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"]
    base=copy.deepcopy(rows[0]); rows.extend([{**base,"accn":"LATER","val":999},{**base,"start":"2022-10-01","val":888}])
    selected,issues=normalize_document(raw,doc)
    assert len(selected)==9 and not issues
    assert next(x["value"] for x in selected if x["metric"]=="revenue")=="100000000"

def test_conflicting_fact_abstains(snapshot):
    doc=load(snapshot/"manifest.json")["documents"][0];raw=load(snapshot/doc["facts_path"])
    rows=raw["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]["units"]["USD"]
    rows.append({**rows[0],"val":123})
    selected,issues=normalize_document(raw,doc)
    assert "revenue" not in {f["metric"] for f in selected}
    assert any(r["metric"]=="revenue" and r["status"]=="ambiguous" for r in issues)

def test_readonly_sql_scope(snapshot):
    store=FactStore(snapshot,load(snapshot/"manifest.json"))
    with pytest.raises(ValueError):store.fetch(["ALP' OR 1=1--"],[2024],["revenue"])
    with pytest.raises(ValueError):store.fetch(["ALP"],[2024],["revenue; DROP TABLE facts"])
    rows,sql,params=store.fetch(["ALP"],[2024],["revenue"])
    assert len(rows)==1 and "?" in sql and params==["ALP",2024,"revenue"]
    with sqlite3.connect((snapshot/"facts.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as c:
        with pytest.raises(sqlite3.OperationalError):c.execute("DROP TABLE facts")

def test_decimal_and_lineage(snapshot):
    store=FactStore(snapshot,load(snapshot/"manifest.json"))
    rows,calcs,evidence,_=compare(store,["ALP"],[2024],["revenue_growth_pct","operating_margin_pct","current_ratio"])
    assert len(calcs)==3
    assert next(r["value"] for r in rows if r["metric"]=="current_ratio")=="2.00"
    v=demo_values(0,2024); expected=(Decimal(v["operating_income"])*100/v["revenue"]).quantize(Decimal(".01"))
    assert Decimal(next(r["value"] for r in rows if r["metric"]=="operating_margin_pct"))==expected
    assert all(e in evidence for r in rows for e in r["evidence_ids"])

def test_first_year_growth_missing(snapshot):
    store=FactStore(snapshot,load(snapshot/"manifest.json"))
    r,_,_,_=compare(store,["ALP"],[2022],["revenue_growth_pct"])
    assert r[0]["status"]=="missing"

def test_zero_denominator():
    a={"unit":"USD","period_start":"2024-01-01","period_end":"2024-12-31","value":"5","fact_id":"a"}
    b={**a,"value":"0","fact_id":"b"}
    r=calculate("operating_margin_pct","ALP",2024,{("ALP",2024,"operating_income"):a,("ALP",2024,"revenue"):b})
    assert r["status"]=="missing"

def test_rrf():
    order=rrf([[(0,1),(1,0)],[(1,100),(2,10)]])
    assert order[0][0]==1
    assert bm25("cash",["cash cash","supplier"])[0]>bm25("cash",["cash cash","supplier"])[1]

def test_scope_retrieval(snapshot):
    hits=Retriever(snapshot).search("supply chain",["ALP"],[2024],mode="reranked",section="1a")
    assert hits and all(x["ticker"]=="ALP" and x["fiscal_year"]==2024 and x["section"]=="1a" for x in hits)

@pytest.mark.parametrize("question,ts,ys,status,intent",[
    ("What supply chain risks were disclosed?",["ALP"],[2024],"answered","narrative"),
    ("Calculate operating margin.",["ALP"],[2024],"answered","numeric"),
    ("Compare revenue growth and operating margin.",["ALP","BRV"],[2023,2024],"answered","numeric"),
    ("How did supply chain risks change?",["ALP"],[2023,2024],"answered","risk_delta"),
    ("Forecast tomorrow's stock price",["ALP"],[2024],"unsupported",None),
    ("What was revenue?",[],[],"clarification_needed",None),
    ("Revenue for ALP FY2024",["BRV"],[2024],"clarification_needed",None),
    ("Revenue in FY2090",["ALP"],[2090],"clarification_needed",None),
    ("Compare revenue growth in FY2022 and FY2023",["ALP"],[2022,2023],"partial","numeric"),
    ("Revenue and supply chain risks",["ALP"],[2024],"answered","mixed"),
])
def test_agent(engine,question,ts,ys,status,intent):
    r=engine.query(Query(question=question,tickers=ts,fiscal_years=ys))
    assert r["status"]==status and r["intent"]==intent
    ids={c["id"] for c in r["citations"]}
    for c in r["claims"]: assert set(c["evidence_ids"])<=ids
    for row in r["table"]:
        if row["status"]=="ok": assert set(row["evidence_ids"])<=ids

def test_retry_bounded(engine):
    r=engine.query(Query(question="Explain the existence of purple extraterrestrial zebras",tickers=["ALP"],fiscal_years=[2024]))
    assert r["status"]=="insufficient_evidence"
    assert sum(t["node"]=="rewrite" for t in r["trace"])<=2

def test_reject_fabricated_quote(engine):
    r=engine.verify({"quotes":[{"id":"fake","quote":"fabricated data has no provenance"}],"evidence":{},"table":[]})
    assert r["repair_needed"] and not r["quotes"]

def test_fixture_gold(engine):
    facts=source_fact_lookup(engine.path)
    for c in fixture_cases("test"):
        r=engine.query(Query(question=c["question"],tickers=c["tickers"],fiscal_years=c["fiscal_years"]))
        assert score_case(c,r,{x["chunk_id"]:x for x in engine.retriever.chunks},facts)["success"],c["case_id"]

def test_api(snapshot, tmp_path):
    app=create_app(snapshot=snapshot.name,home=snapshot.parent,backend="rules",app_db=tmp_path/"app.sqlite")
    with TestClient(app) as client:
        assert client.get("/health").json()["artifacts_present"]
        assert client.get("/api/v1/universe").status_code==401
        reg=client.post("/api/v1/auth/register",json={"email":"analyst@example.com","password":"Password123!","display_name":"Analyst"})
        assert reg.status_code==200
        client.headers.update({"X-CSRF-Token": reg.json()["csrf_token"]})
        assert client.get("/api/v1/universe").json()["kind"]=="synthetic"
        r=client.post("/api/v1/query",json={"question":"revenue","tickers":["ALP"],"fiscal_years":[2024]})
        assert r.status_code==200 and r.json()["table"][0]["value"]=="120000000"
        assert client.post("/api/v1/query",json={"question":""}).status_code==422

def test_mock_sec_end_to_end(tmp_path):
    """Test actual SEC downloader orchestration with local fake server payloads."""
    from finsight.ingest import ingest
    from finsight.common import dump
    from finsight.parse import parse_snapshot
    from finsight.facts import normalize_snapshot
    from finsight.retrieval import build_index
    from finsight.facts import METRICS
    from finsight.demo import make_demo
    original=tmp_path/"generated";make_demo(original)
    original_doc=load(original/"manifest.json")["documents"][0]
    acc="0000320193-24-000001";cik=320193
    html=(original/original_doc["raw_path"]).read_bytes().replace(b"FY2022",b"FY2024")
    facts=load(original/original_doc["facts_path"]);facts["cik"]=cik
    for item in facts["facts"]["us-gaap"].values():
        for row in item["units"]["USD"]:
            row.update(accn=acc,end="2024-09-28",filed="2024-10-31")
            if row.get("start"): row["start"]="2023-10-01"
        # choose one consistent annual observation, simulate repeated exact facts
        item["units"]["USD"]=item["units"]["USD"][:1]
    class FakeSEC:
        def json(self,url,path):
            if "company_tickers" in url: value={"0":{"ticker":"AAPL","cik_str":cik,"title":"Apple Mock"}}
            elif "submissions" in url:
                value={"filings":{"recent":{"accessionNumber":[acc],"reportDate":["2024-09-28"],"filingDate":["2024-10-31"],"primaryDocument":["annual.htm"],"form":["10-K"]},"files":[]}}
            else:value=facts
            dump(path,value);return value
        def get(self,url,path):
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(html);return html
    p=tmp_path/"sec_mock"
    m=ingest(p,["AAPL"],[2024],client=FakeSEC())
    assert m["documents"][0]["accession"]==acc
    parse_snapshot(p);norm=normalize_snapshot(p);build_index(p)
    assert norm["selected"]==9 and validate(p)["documents"]==1
    assert ingest(p,["AAPL"],[2024],client=FakeSEC())==m

def test_model_invalid_quote_and_repair(engine,monkeypatch):
    class Model:
        name="fake_llm"
        def generate(self,system,payload):
            if "allowed_metrics" in payload:
                return {"intent":"narrative","metrics":[],"narrative_query":"supply chain risks","reason":""}
            return {"quotes":[{"id":"made-up","quote":"this citation is fabricated"}]}
    monkeypatch.setattr(engine,"model",Model())
    r=engine.query(Query(question="What supply chain risks are disclosed?",tickers=["ALP"],fiscal_years=[2024]))
    assert r["status"]=="answered" and all(c["evidence_ids"][0]!="made-up" for c in r["claims"])
    assert any(x["node"]=="repair" for x in r["trace"])

def test_financebench_page_fixture(tmp_path):
    pdf=pytest.importorskip("pymupdf")
    from finsight.common import jsonl
    from finsight.financebench import prepare,run
    source=tmp_path/"fb";(source/"pdfs").mkdir(parents=True)
    doc=pdf.open()
    p=doc.new_page();p.insert_text((60,60),"This is an unrelated overview.")
    p=doc.new_page();p.insert_text((60,60),"The specialized supplier risk affected manufacturing.")
    doc.save(source/"pdfs"/"COMPANY_2024_10K.pdf");doc.close()
    jsonl(source/"data"/"financebench_open_source.jsonl",[{"financebench_id":"case1","doc_name":"COMPANY_2024_10K","question":"specialized supplier risk","answer":"manufacturing","evidence":[{"evidence_doc_name":"COMPANY_2024_10K","evidence_page_num":1}]}])
    jsonl(source/"data"/"financebench_document_information.jsonl",[{"doc_name":"COMPANY_2024_10K","company":"Example","doc_link":None}])
    path=tmp_path/"benchmark";report=prepare(source,path,"hash","cpu")
    assert report["covered"]==1
    metrics=run(path,tmp_path/"metrics",["dense","hybrid"],"lexical","cpu",1)
    assert metrics["hybrid"]["hit_at_k"]==1
