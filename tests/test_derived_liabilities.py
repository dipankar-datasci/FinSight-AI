"""Reviewed balance-sheet fallback: direct facts take priority, no unsupported estimates."""
import json
from finsight.common import dump, sha
from finsight.facts import (
    METRICS, DERIVED_LIABILITIES_TAG, normalize_document,
    normalize_snapshot, FactStore, compare,
)

def fixture():
    doc={"doc_id":"REVIEW-2024","accession":"REVIEW-2024","ticker":"MOCK",
         "company":"Mock","fiscal_year":2024,"period_end":"2024-12-31",
         "filed_date":"2025-02-01","source_url":"https://www.sec.gov/example.htm",
         "sha256":"filing-hash"}
    obs={"accn":doc["accession"],"form":"10-K","end":doc["period_end"],"filed":doc["filed_date"]}
    vals={"assets":1000,"current_assets":300,"current_liabilities":200,
          "revenue":900,"operating_income":100,"net_income":80,
          "operating_cash_flow":120,"cash_and_equivalents":40}
    tags={}
    for metric,value in vals.items():
        kind,names=METRICS[metric]
        row={**obs,"val":value}
        if kind=="duration":row["start"]="2024-01-01"
        tags[names[0]]={"units":{"USD":[row]}}
    for tag,value in {"StockholdersEquity":400,"LiabilitiesAndStockholdersEquity":1000}.items():
        tags[tag]={"units":{"USD":[{**obs,"val":value}]}}
    raw={"facts":{"us-gaap":tags}}
    review={"reviewed":True,"accession":doc["accession"],"filing_sha256":"filing-hash",
            "facts_sha256":"facts-hash","equity_tag":"StockholdersEquity","note":"Synthetic review"}
    return raw,doc,review,obs

def derive(raw,doc,review,source="facts-hash"):
    selected,issues=normalize_document(raw,doc,balance_sheet_review=review,facts_sha256=source)
    return next((r for r in selected if r["metric"]=="total_liabilities"),None),issues

def test_reviewed_missing_direct_fact_is_calculated():
    raw,doc,review,_=fixture()
    f,issues=derive(raw,doc,review)
    assert not issues and f["value"]=="600" and f["tag"]==DERIVED_LIABILITIES_TAG
    assert f["observation"] is None
    assert [x["tag"] for x in f["derivation"]["inputs"]]==["Assets","StockholdersEquity"]
    assert [x["value"] for x in f["derivation"]["inputs"]]==["1000","400"]
    assert len(f["derivation"]["checks"])==2

def test_review_required_and_bound_to_exact_sources():
    raw,doc,review,_=fixture()
    for r,h in [(None,"facts-hash"),({**review,"reviewed":False},"facts-hash"),
                ({**review,"filing_sha256":"other"},"facts-hash"),(review,"other"),
                ({**review,"accession":"other"},"facts-hash")]:
        f,issues=derive(raw,doc,r,h)
        assert f is None and issues[0]["status"]=="missing" and issues[0]["fallback_reason"]

def test_direct_fact_wins_and_conflict_never_falls_back():
    raw,doc,review,obs=fixture()
    rows=[{**obs,"val":601}]
    raw["facts"]["us-gaap"]["Liabilities"]={"units":{"USD":rows}}
    f,issues=derive(raw,doc,review)
    assert not issues and f["tag"]=="Liabilities" and f["value"]=="601" and "derivation" not in f
    rows.append({**obs,"val":602})
    f,issues=derive(raw,doc,review)
    assert f is None and issues[0]["status"]=="ambiguous"

def test_incompatible_balance_sheet_inputs_abstain():
    for tag,change in [("Assets",{"val":999}),("StockholdersEquity",{"val":950}),
                       ("StockholdersEquity",{"end":"2023-12-31"}),
                       ("StockholdersEquity",{"accn":"wrong"}),
                       ("StockholdersEquity",{"start":"2024-01-01"}),
                       ("StockholdersEquity",{"filed":"2025-03-01"})]:
        raw,doc,review,_=fixture()
        raw["facts"]["us-gaap"][tag]["units"]["USD"][0].update(change)
        f,issues=derive(raw,doc,review)
        assert f is None and issues[0]["fallback_reason"]

def test_conflicting_equity_and_special_equity_abstain():
    for tag,val in [("StockholdersEquity",401),("MinorityInterest",10),
                    ("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",410),
                    ("TemporaryEquityCarryingAmountAttributableToParent",12)]:
        raw,doc,review,obs=fixture()
        raw["facts"]["us-gaap"].setdefault(tag,{"units":{"USD":[]}})["units"]["USD"].append({**obs,"val":val})
        f,issues=derive(raw,doc,review)
        assert f is None and issues[0]["fallback_reason"]

def test_snapshot_persists_lineage_and_sql_returns_calculation(tmp_path):
    raw,doc,review,_=fixture()
    html=tmp_path/"filing.html";html.write_text("<html>synthetic</html>")
    source=tmp_path/"facts_source.json";dump(source,raw)
    doc.update(raw_path=html.name,sha256=sha(html.read_bytes()),facts_path=source.name)
    review.update(filing_sha256=doc["sha256"],facts_sha256=sha(source.read_bytes()))
    manifest={"documents":[doc],"fact_sources":[{"path":source.name,"sha256":review["facts_sha256"]}]}
    dump(tmp_path/"manifest.json",manifest)
    rp=tmp_path/"reviews.json";dump(rp,{doc["doc_id"]:review})
    report=normalize_snapshot(tmp_path,balance_sheet_review_path=rp)
    assert report["selected"]==9 and report["directly_reported"]==8 and report["derived"]==1
    assert report["missing_or_ambiguous"]==0
    rows,calcs,evidence,_=compare(FactStore(tmp_path,manifest),["MOCK"],[2024],["total_liabilities","assets"])
    assert rows[0]["value"]=="600" and rows[0]["value_type"]=="derived"
    assert rows[1]["value"]=="1000" and len(calcs)==1 and len(calcs[0]["inputs"])==2
    assert all(i in evidence for row in rows for i in row["evidence_ids"])
    assert {i["tag"] for i in calcs[0]["inputs"]}=={"Assets","StockholdersEquity"}
    assert "not a separately reported total" in evidence[rows[0]["evidence_ids"][0]]["text"]


def test_strict_scorer_keeps_reviewed_derived_lineage(tmp_path):
    from finsight.evaluation import case, gold_row, score_case, source_fact_lookup

    raw,doc,review,_=fixture()
    html=tmp_path/"filing.html"
    html.write_text("<html>synthetic</html>")
    source=tmp_path/"facts_source.json"
    dump(source,raw)
    doc.update(raw_path=html.name,sha256=sha(html.read_bytes()),facts_path=source.name)
    review.update(filing_sha256=doc["sha256"],facts_sha256=sha(source.read_bytes()))
    manifest={"documents":[doc],"fact_sources":[{"path":source.name,"sha256":review["facts_sha256"]}]}
    dump(tmp_path/"manifest.json",manifest)
    rp=tmp_path/"reviews.json"
    dump(rp,{doc["doc_id"]:review})
    normalize_snapshot(tmp_path,balance_sheet_review_path=rp)
    rows,calcs,evidence,_=compare(FactStore(tmp_path,manifest),["MOCK"],[2024],["total_liabilities"])
    c=case("derived-check","Total liabilities for MOCK FY2024",["MOCK"],[2024],
           gold=[gold_row("MOCK",2024,"total_liabilities",600,"USD")])
    r={"status":"answered","table":rows,"calculations":calcs,"citations":list(evidence.values()),
       "claims":[],"retrieved":[],"duration_ms":1}
    score=score_case(c,r,{},source_fact_lookup(tmp_path))
    assert score["success"],score
    r["table"][0]["evidence_ids"].pop()
    assert not score_case(c,r,{},source_fact_lookup(tmp_path))["success"]
