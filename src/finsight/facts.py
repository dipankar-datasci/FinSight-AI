"""Canonical XBRL facts, read-only constrained SQL, Decimal financial calculations."""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
import sqlite3
import json
from contextlib import closing
from .common import checked_snapshot,load,dump,key,jsonl,sha
from .ingest import verify_raw

METRICS={
 "revenue":("duration",["RevenueFromContractWithCustomerExcludingAssessedTax","SalesRevenueNet","Revenues"]),
 "operating_income":("duration",["OperatingIncomeLoss"]),
 "net_income":("duration",["NetIncomeLoss"]),
 "assets":("instant",["Assets"]),
 "current_assets":("instant",["AssetsCurrent"]),
 "current_liabilities":("instant",["LiabilitiesCurrent"]),
 "total_liabilities":("instant",["Liabilities"]),
 "operating_cash_flow":("duration",["NetCashProvidedByUsedInOperatingActivities"]),
 "cash_and_equivalents":("instant",["CashAndCashEquivalentsAtCarryingValue"])
}
RATIOS={
 "revenue_growth_pct":("revenue","revenue","(current - prior) / prior × 100","percent"),
 "operating_margin_pct":("operating_income","revenue","operating income / revenue × 100","percent"),
 "net_margin_pct":("net_income","revenue","net income / revenue × 100","percent"),
 "current_ratio":("current_assets","current_liabilities","current assets / current liabilities","ratio"),
 "operating_cash_flow_margin_pct":("operating_cash_flow","revenue","operating cash flow / revenue × 100","percent")
}
ALL_METRICS=set(METRICS)|set(RATIOS)
ALIASES={
 "revenue_growth_pct": ["revenue growth","sales growth","yoy growth","year over year growth","year-on-year growth","growth rate"],
 "operating_margin_pct":["operating margin","operating profit margin"],
 "net_margin_pct":["net margin","net profit margin"],
 "current_ratio":["current ratio","liquidity ratio"],
 "operating_cash_flow_margin_pct":["operating cash flow margin"],
 "revenue":["revenue","sales"],
 "operating_income":["operating income","operating profit"],
 "net_income":["net income","net profit","earnings"],
 "assets":["total assets","assets"],
 "current_assets":["current assets"],
 "current_liabilities":["current liabilities"],
 "total_liabilities":["total liabilities","liabilities"],
 "operating_cash_flow":["operating cash flow","cash flow from operations"],
 "cash_and_equivalents":["cash and equivalents","cash equivalents","cash balance"]
}
def _candidate_rows(raw,doc,kind,tags):
    gaap=raw.get("facts",{}).get("us-gaap",{})
    for tag in tags:
        for row in gaap.get(tag,{}).get("units",{}).get("USD",[]):
            if row.get("form")!="10-K" or row.get("accn")!=doc["accession"] or row.get("end")!=doc["period_end"]:
                continue
            if row.get("filed") and row["filed"]!=doc["filed_date"]: continue
            try:
                if kind=="duration":
                    span=(date.fromisoformat(row["end"])-date.fromisoformat(row["start"])).days+1
                    if not 350<=span<=380: continue
                elif row.get("start"): continue
                value=Decimal(str(row["val"]))
                if not value.is_finite(): continue
            except (ValueError,KeyError,InvalidOperation): continue
            yield {"tag":tag,"value":str(value),"start":row.get("start"),"end":row["end"],"observation":row}

def candidate_rows(raw,doc,metric):
    kind,tags=METRICS[metric]
    yield from _candidate_rows(raw,doc,kind,tags)


DERIVED_LIABILITIES_TAG="derived:assets_minus_equity"
EQUITY_TAGS=("StockholdersEquity","StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
LIABILITIES_FORMULA="total assets - total equity"


def _unique_instant(raw,doc,tag):
    rows=list(_candidate_rows(raw,doc,"instant",[tag]))
    return rows[0] if len({Decimal(r["value"]) for r in rows})==1 else None


def _balance_input(doc,metric,r):
    # Same ID construction as directly selected facts. Auxiliary equity is
    # evidence only, not a new public financial metric or database row.
    return {"fact_id":key(doc["accession"],metric,r["tag"],r["start"],r["end"],r["value"]),
            "metric":metric,"ticker":doc["ticker"],"company":doc["company"],
            "fiscal_year":doc["fiscal_year"],"unit":"USD","value":r["value"],
            "period_start":r["start"],"period_end":r["end"],"accession":doc["accession"],
            "doc_id":doc["doc_id"],"tag":r["tag"],"source_url":doc["source_url"],
            "locator":f'us-gaap:{r["tag"]}; USD; instant to {r["end"]}; accession {doc["accession"]}',
            "observation":r["observation"],"selection":"unique value within selected accession and period"}


def derive_total_liabilities(raw,doc,review,facts_sha256):
    """Calculate only when an exact balance-sheet layout has been reviewed.

    A missing tag alone is not evidence that parent equity is total equity.
    Reviews bind both source hashes. Never use the fallback to resolve a
    conflicting direct fact, and never treat liabilities plus equity as liabilities.
    """
    if not isinstance(review,dict) or review.get("reviewed") is not True:
        return None,"no reviewed consolidated balance-sheet layout"
    if (not doc.get("sha256") or review.get("filing_sha256")!=doc["sha256"]
            or not facts_sha256 or review.get("facts_sha256")!=facts_sha256
            or review.get("accession")!=doc["accession"]):
        return None,"review does not match the exact filing and facts source"
    equity_tag=review.get("equity_tag")
    if equity_tag not in EQUITY_TAGS:
        return None,"reviewed equity tag is unsupported"
    assets=_unique_instant(raw,doc,"Assets")
    equity=_unique_instant(raw,doc,equity_tag)
    combined=_unique_instant(raw,doc,"LiabilitiesAndStockholdersEquity")
    current=_unique_instant(raw,doc,"LiabilitiesCurrent")
    if not all((assets,equity,combined,current)):
        return None,"missing or conflicting same-period balance-sheet inputs"
    a,e,c,cl=(Decimal(x["value"]) for x in (assets,equity,combined,current))
    if a!=c or a<0 or cl<0:
        return None,"balance-sheet totals disagree or invalid nonnegative inputs"
    # Reject known mezzanine-equity observations. For parent equity also
    # reject observed non-controlling interests or a differing inclusive total.
    temporary=("TemporaryEquityCarryingAmount","TemporaryEquityCarryingAmountAttributableToParent",
               "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests")
    if any(Decimal(r["value"])!=0 for r in _candidate_rows(raw,doc,"instant",temporary)):
        return None,"nonzero temporary equity requires separate treatment"
    if equity_tag=="StockholdersEquity":
        if any(Decimal(r["value"])!=0 for r in _candidate_rows(raw,doc,"instant",["MinorityInterest"])):
            return None,"noncontrolling interest requires inclusive equity"
        if any(Decimal(r["value"])!=e for r in _candidate_rows(raw,doc,"instant",[EQUITY_TAGS[1]])):
            return None,"parent equity differs from consolidated total equity"
    with localcontext() as ctx:
        ctx.prec=40
        amount=a-e
    if amount<cl:
        return None,"calculated total liabilities below current liabilities"
    inputs=[_balance_input(doc,"assets",assets),_balance_input(doc,"total_equity",equity)]
    checks=[_balance_input(doc,"liabilities_and_equity",combined),_balance_input(doc,"current_liabilities",current)]
    value=str(amount)
    fact={"fact_id":key(doc["accession"],"total_liabilities",DERIVED_LIABILITIES_TAG,
                        assets["end"],*[i["fact_id"] for i in inputs],value),
          "ticker":doc["ticker"],"company":doc["company"],"fiscal_year":doc["fiscal_year"],
          "metric":"total_liabilities","unit":"USD","value":value,"period_start":None,
          "period_end":assets["end"],"accession":doc["accession"],"doc_id":doc["doc_id"],
          "tag":DERIVED_LIABILITIES_TAG,"source_url":doc["source_url"],
          "locator":f'Consolidated balance sheet; calculated from us-gaap:Assets minus us-gaap:{equity_tag}; USD; {assets["end"]}; accession {doc["accession"]}',
          "selection":"derived from reviewed consolidated balance sheet; not a directly reported total",
          "observation":None,
          "derivation":{"formula":LIABILITIES_FORMULA,"inputs":inputs,"checks":checks,
                        "filing_sha256":doc["sha256"],"facts_sha256":facts_sha256,
                        "review_note":review.get("note","")}}
    return fact,None


def normalize_document(raw,doc,overrides=None,balance_sheet_review=None,facts_sha256=None):
    # Consensus annual start across annual-duration candidates; never select quarterly/comparative data.
    overrides=overrides or {}
    candidates={m:list(candidate_rows(raw,doc,m)) for m in METRICS}
    starts={r["start"] for m in ("revenue","operating_income","net_income","operating_cash_flow") for r in candidates[m]}
    annual_start=next(iter(starts)) if len(starts)==1 else None
    selected=[]; issues=[]
    for metric,(kind,tags) in METRICS.items():
        cand=candidates[metric]
        preferred=overrides.get(doc["doc_id"],{}).get(metric)
        if preferred:
            if preferred not in tags: raise ValueError(f"Unapproved tag override {preferred}")
            cand=[r for r in cand if r["tag"]==preferred]
        if kind=="duration":
            cand=[r for r in cand if annual_start and r["start"]==annual_start]
        values={Decimal(r["value"]) for r in cand}
        if len(values)!=1:
            reason=None
            if metric=="total_liabilities" and not candidates[metric] and not preferred:
                derived,reason=derive_total_liabilities(raw,doc,balance_sheet_review,facts_sha256)
                if derived is not None:
                    selected.append(derived)
                    continue
            issues.append({"doc_id":doc["doc_id"],"ticker":doc["ticker"],"fiscal_year":doc["fiscal_year"],"metric":metric,
                           "status":"ambiguous" if len(values)>1 or (kind=="duration" and len(starts)>1) else "missing",
                           "candidate_count":len(candidates[metric]),"candidates":candidates[metric],
                           **({"fallback_reason":reason} if reason else {})})
            continue
        chosen=min(cand,key=lambda r:tags.index(r["tag"]))
        evidence_id=key(doc["accession"],metric,chosen["tag"],chosen["start"],chosen["end"],chosen["value"])
        selected.append({"fact_id":evidence_id,"ticker":doc["ticker"],"company":doc["company"],"fiscal_year":doc["fiscal_year"],
                         "metric":metric,"unit":"USD","value":chosen["value"],"period_start":chosen["start"],
                         "period_end":chosen["end"],"accession":doc["accession"],"doc_id":doc["doc_id"],"tag":chosen["tag"],
                         "source_url":doc["source_url"],"locator":f'us-gaap:{chosen["tag"]}; USD; {chosen["start"] or "instant"} to {chosen["end"]}; accession {doc["accession"]}',
                         "observation":chosen["observation"],"selection":"unique value within selected accession and period"})
    return selected,issues

DDL="""
CREATE TABLE facts (
 fact_id TEXT PRIMARY KEY, ticker TEXT NOT NULL, company TEXT NOT NULL,
 fiscal_year INTEGER NOT NULL, metric TEXT NOT NULL, unit TEXT NOT NULL,
 value TEXT NOT NULL, period_start TEXT, period_end TEXT NOT NULL,
 accession TEXT NOT NULL, doc_id TEXT NOT NULL, tag TEXT NOT NULL,
 source_url TEXT, locator TEXT NOT NULL, selection TEXT NOT NULL, derivation_json TEXT,
 UNIQUE(ticker,fiscal_year,metric)
);
CREATE VIEW verified_facts AS SELECT * FROM facts;
"""
COLUMNS=["fact_id","ticker","company","fiscal_year","metric","unit","value","period_start","period_end","accession","doc_id","tag","source_url","locator","selection","derivation_json"]

def normalize_snapshot(path,override_path=None,balance_sheet_review_path=None):
    m=checked_snapshot(path); verify_raw(path,m)
    overrides=load(override_path) if override_path else {}
    reviews=load(balance_sheet_review_path) if balance_sheet_review_path else {}
    source_hashes={r["path"]:r["sha256"] for r in m.get("fact_sources",[])}
    selected=[]; issues=[]; cache={}
    for doc in m["documents"]:
        if doc["facts_path"] not in cache: cache[doc["facts_path"]]=load(path/doc["facts_path"])
        facts,diagnostics=normalize_document(cache[doc["facts_path"]],doc,overrides,
                                             reviews.get(doc["doc_id"]),source_hashes.get(doc["facts_path"]))
        selected.extend(facts); issues.extend(diagnostics)
    db=path/"facts.sqlite"; temp=path/"facts.sqlite.tmp"
    temp.unlink(missing_ok=True)
    with closing(sqlite3.connect(temp)) as conn:
        conn.executescript(DDL)
        conn.executemany("INSERT INTO facts ("+",".join(COLUMNS)+") VALUES ("+",".join("?" for _ in COLUMNS)+")",
                         [[(json.dumps(row["derivation"],ensure_ascii=False) if "derivation" in row else None)
                           if c=="derivation_json" else row[c] for c in COLUMNS] for row in selected])
        conn.commit()
    temp.replace(db)
    jsonl(path/"facts.jsonl",selected)
    derived=[r for r in selected if "derivation" in r]
    report={"selected":len(selected),"directly_reported":len(selected)-len(derived),
            "derived":len(derived),"derived_facts":[{k:r[k] for k in ("doc_id","ticker","fiscal_year","metric","value","derivation")} for r in derived],
            "missing_or_ambiguous":len(issues),"issues":issues,
            "note":"Directly selected facts and reviewed balance-sheet calculations; manually cross-check live-demo values and tag semantics against filings."}
    dump(path/"facts_report.json",report)
    return report

class FactStore:
    def __init__(self,path,manifest):
        self.path=path/"facts.sqlite"
        self.scope={(d["ticker"],d["fiscal_year"]) for d in manifest["documents"]}
        if not self.path.is_file(): raise ValueError("Build facts first.")
    def fetch(self,tickers,years,metrics):
        if not tickers or len(tickers)>5 or not years or len(years)>10 or not metrics or not set(metrics)<=set(METRICS):
            raise ValueError("Invalid financial query plan")
        if not set(tickers)<={x[0] for x in self.scope} or not set(years)<={x[1] for x in self.scope}:
            raise ValueError("Out-of-scope financial query")
        marks=lambda seq:",".join("?" for _ in seq)
        sql=f"SELECT * FROM verified_facts WHERE ticker IN ({marks(tickers)}) AND fiscal_year IN ({marks(years)}) AND metric IN ({marks(metrics)}) ORDER BY ticker,fiscal_year,metric LIMIT 500"
        params=[*tickers,*years,*metrics]
        with closing(sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro",uri=True)) as con:
            con.row_factory=sqlite3.Row
            con.execute("PRAGMA query_only=ON")
            records=[dict(row) for row in con.execute(sql,params)]
        return records,sql,params

def fact_evidence(f):
    if f.get("tag")==DERIVED_LIABILITIES_TAG:
        text=f'{f["metric"]}: {f["value"]} {f["unit"]}; calculated from reviewed same-period assets less equity (not a separately reported total)'
        return {"id":f["fact_id"],"kind":"fact","ticker":f["ticker"],"fiscal_year":f["fiscal_year"],
                "doc_id":f["doc_id"],"source_url":f["source_url"],"locator":f["locator"],"text":text}
    return {"id":f["fact_id"],"kind":"fact","ticker":f["ticker"],"fiscal_year":f["fiscal_year"],"doc_id":f["doc_id"],
            "source_url":f["source_url"],"locator":f["locator"],"text":f'{f["metric"]}: {f["value"]} {f["unit"]} ({f["period_start"] or "instant"} to {f["period_end"]})'}

def calculate(metric,ticker,year,lookup):
    a,b,formula,unit=RATIOS[metric]
    left=lookup.get((ticker,year,a)); right=lookup.get((ticker,year-1 if metric=="revenue_growth_pct" else year,b))
    error=None
    if not left or not right: error="Required financial facts unavailable"
    elif left["unit"]!=right["unit"]: error="Unit mismatch"
    elif metric=="revenue_growth_pct":
        try:
            if (date.fromisoformat(left["period_start"])-date.fromisoformat(right["period_end"])).days!=1:
                error="Nonconsecutive fiscal periods"
        except (ValueError,TypeError): error="Missing fiscal start"
    elif (left["period_start"],left["period_end"])!=(right["period_start"],right["period_end"]): error="Incompatible periods"
    if not error:
        numerator=Decimal(left["value"]); denominator=Decimal(right["value"])
        if denominator<=0: error="Denominator must be positive"
    if error: return {"ticker":ticker,"fiscal_year":year,"metric":metric,"status":"missing","reason":error,"unit":unit}
    with localcontext() as ctx:
        ctx.prec=40
        if metric=="revenue_growth_pct": result=(numerator-denominator)/denominator*100
        else: result=numerator/denominator*(100 if unit=="percent" else 1)
        value=str(result.quantize(Decimal(".01")))
    return {"calculation_id":key(ticker,year,metric,left["fact_id"],right["fact_id"]),"ticker":ticker,"fiscal_year":year,
            "metric":metric,"status":"ok","value":value,"unit":unit,"period_end":left["period_end"],
            "formula":formula,"inputs":[left,right],"evidence_ids":[left["fact_id"],right["fact_id"]]}

def compare(store,tickers,years,metrics):
    base=set(); relevant_years=set(years)
    for m in metrics:
        if m in RATIOS:
            base.update(RATIOS[m][:2])
            if m=="revenue_growth_pct": relevant_years.update(y-1 for y in years if y-1 in {x[1] for x in store.scope})
        else: base.add(m)
    facts,sql,params=store.fetch(tickers,sorted(relevant_years),sorted(base))
    lookup={(f["ticker"],f["fiscal_year"],f["metric"]):f for f in facts}
    evidence={}; table=[]; calcs=[]
    for t in tickers:
        for y in sorted(years):
            for m in metrics:
                if m in RATIOS:
                    row=calculate(m,t,y,lookup)
                    if row["status"]=="ok":
                        calcs.append(row)
                        for f in row["inputs"]: evidence[f["fact_id"]]=fact_evidence(f)
                        row={k:v for k,v in row.items() if k!="inputs"}
                else:
                    f=lookup.get((t,y,m))
                    if f:
                        row={k:f[k] for k in ["ticker","fiscal_year","metric","unit","value","period_end"]}
                        row.update(status="ok",evidence_ids=[f["fact_id"]]); evidence[f["fact_id"]]=fact_evidence(f)
                        if f.get("tag")==DERIVED_LIABILITIES_TAG:
                            if not f.get("derivation_json"):
                                raise ValueError("Missing derivation lineage for calculated liabilities")
                            derivation=json.loads(f["derivation_json"])
                            inputs=derivation["inputs"]
                            ids=[i["fact_id"] for i in inputs]
                            for i in inputs: evidence[i["fact_id"]]=fact_evidence(i)
                            row.update(formula=derivation["formula"],calculation_id=f["fact_id"],
                                       evidence_ids=[f["fact_id"],*ids],value_type="derived")
                            calcs.append({**row,"inputs":inputs})
                    else: row={"ticker":t,"fiscal_year":y,"metric":m,"status":"missing","reason":"No unambiguous matching fact"}
                table.append(row)
    return table,calcs,evidence,{"sql":sql,"params":params}
