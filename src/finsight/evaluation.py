"""Repeatable product evaluation. Fictional fixtures are not a real-world benchmark."""
from __future__ import annotations
from decimal import Decimal
from statistics import median
from pathlib import Path
from collections import defaultdict
import json,random,time,os,platform
from importlib.metadata import version
from .common import load,read_jsonl,jsonl,dump,sha,now,append_jsonl,clean,key
from .facts import METRICS,RATIOS
from .schemas import Query
from .agent import Engine
from .demo import COMPANIES,TOPICS,demo_values

def fixture_cases(split):
    years=[2022,2023] if split=="dev" else [2024]
    result=[]
    for i,t in enumerate(COMPANIES):
        for y in years:
            v=demo_values(i,y)
            for m in ["revenue","operating_income","net_income","assets","current_ratio","operating_margin_pct"]:
                if m=="current_ratio": val=Decimal(v["current_assets"])/v["current_liabilities"]; unit="ratio"
                elif m=="operating_margin_pct": val=Decimal(v["operating_income"])*100/v["revenue"]; unit="percent"
                else: val=Decimal(v[m]);unit="USD"
                result.append(case(f"{split}-{t}-{y}-{m}",f"Report {m.replace('_pct','').replace('_',' ')} for {t} FY{y}.",[t],[y],
                                   gold=[gold_row(t,y,m,val,unit)],family="numeric"))
            topic=["supply chain","cybersecurity","regulatory"][i]
            excerpt=TOPICS[t][1 if y==2024 else 0].split(". ")[0]+"."
            result.append(case(f"{split}-{t}-{y}-risk",f"What {topic} risks does {t} disclose in FY{y}?",[t],[y],
                               passages=[{"ticker":t,"fiscal_year":y,"contains":excerpt}],family="narrative"))
    if split=="test":
        for i,t in enumerate(COMPANIES):
            topic=["supply chain","cybersecurity","regulatory"][i]
            result.append(case(f"{split}-{t}-delta",f"How did {topic} risks change for {t}?",[t],[2023,2024],
                  passages=[{"ticker":t,"fiscal_year":y,"contains":TOPICS[t][ y==2024].split(". ")[0]+"."} for y in [2023,2024]],family="risk_delta"))
            v=demo_values(i,2024); old=demo_values(i,2023)
            val=(Decimal(v["revenue"])-old["revenue"])*100/old["revenue"]
            result.append(case(f"{split}-{t}-growth",f"Calculate revenue growth for {t} FY2024.",[t],[2024],
                               gold=[gold_row(t,2024,"revenue_growth_pct",val,"percent")],family="numeric"))
        result.append(case(f"{split}-mixed","Compare revenue and supply chain risks for ALP.",["ALP"],[2024],
                           gold=[gold_row("ALP",2024,"revenue",demo_values(0,2024)["revenue"],"USD")],
                           passages=[{"ticker":"ALP","fiscal_year":2024,"contains":TOPICS["ALP"][1].split(". ")[0]+"."}],family="mixed"))
    result.extend([case(f"{split}-unsupported","Forecast tomorrow's stock price",["ALP"],[years[0]],status="unsupported",family="abstention"),
                   case(f"{split}-clarify","What was revenue?",[],[],status="clarification_needed",family="abstention")])
    return result

def gold_row(t,y,m,value,unit):
    return {"ticker":t,"fiscal_year":y,"metric":m,"value":str(Decimal(str(value)).quantize(Decimal(".01")) if unit!="USD" else Decimal(str(value))),
            "unit":unit,"tolerance":"0.01" if unit!="USD" else "0"}

def case(id,q,ts,ys,gold=None,passages=None,status="answered",family="numeric",reviewed=True):
    return {"case_id":id,"family":family,"question":q,"tickers":ts,"fiscal_years":ys,
            "expected_status":status,"gold_numeric":gold or [],"gold_passages":passages or [],"reviewed":reviewed}

def create_cases(path,output):
    manifest=load(path/"manifest.json"); output.mkdir(parents=True,exist_ok=True)
    if manifest["kind"]=="synthetic":
        for split in ["dev","test"]:
            target=output/f"{split}.jsonl"
            if target.exists(): raise ValueError(f"{target} exists; use another output directory.")
            jsonl(target,fixture_cases(split))
        return {"kind":"synthetic","dev":len(fixture_cases("dev")),"test":len(fixture_cases("test"))}
    # Draft question candidates, NOT independent reference labels. Must be cross-checked against original filings.
    fs=read_jsonl(path/"facts.jsonl"); bydoc=defaultdict(list)
    for f in fs: bydoc[(f["ticker"],f["fiscal_year"])].append(f)
    latest=max(y for _,y in bydoc)
    sets={"dev":[],"test":[]}
    for (t,y),rows in sorted(bydoc.items()):
        dest="test" if y==latest else "dev"
        for r in rows:
            aliases=r["metric"].replace("_"," ")
            if r["metric"]=="assets": aliases="total assets"
            sets[dest].append(case(f"draft-{t}-{y}-{r['metric']}",f"What was {aliases} for {t} FY{y}?",[t],[y],
                                    gold=[gold_row(t,y,r["metric"],r["value"],"USD")],reviewed=False))
        lookup={r["metric"]:r for r in rows}
        for m in ["operating_margin_pct","net_margin_pct","current_ratio","operating_cash_flow_margin_pct"]:
            a,b,_,unit=RATIOS[m]
            if a in lookup and b in lookup and Decimal(lookup[b]["value"])>0:
                val=Decimal(lookup[a]["value"])/Decimal(lookup[b]["value"])*(100 if unit=="percent" else 1)
                sets[dest].append(case(f"draft-{t}-{y}-{m}",f"Calculate {m.replace('_pct','').replace('_',' ')} for {t} FY{y}.",[t],[y],
                                        gold=[gold_row(t,y,m,val,unit)],reviewed=False))
        old={r["metric"]:r for r in bydoc.get((t,y-1),[])}
        if "revenue" in old and "revenue" in lookup and Decimal(old["revenue"]["value"])>0:
            val=(Decimal(lookup["revenue"]["value"])-Decimal(old["revenue"]["value"]))*100/Decimal(old["revenue"]["value"])
            sets[dest].append(case(f"draft-{t}-{y}-growth",f"Calculate revenue growth for {t} FY{y}.",[t],[y],
                                   gold=[gold_row(t,y,"revenue_growth_pct",val,"percent")],reviewed=False))
    for split,records in sets.items():
        target=output/f"{split}.jsonl"
        if target.exists(): raise ValueError(f"{target} exists; use a new output directory.")
        jsonl(target,records)
    return {"kind":"unreviewed_SEC_drafts","dev":len(sets["dev"]),"test":len(sets["test"]),
            "next":"Review every expected value against original filing; add manual narrative/mixed/risk/abstention cases; set reviewed:true only after verification."}

def score_case(c,r,chunk_lookup):
    gold=c["gold_numeric"]; table={(x["ticker"],x["fiscal_year"],x["metric"]):x for x in r["table"] if x["status"]=="ok"}
    hits=0
    for g in gold:
        row=table.get((g["ticker"],g["fiscal_year"],g["metric"]))
        if row and row["unit"]==g["unit"] and abs(Decimal(row["value"])-Decimal(g["value"]))<=Decimal(g["tolerance"]): hits+=1
    passages=c["gold_passages"]
    def matching(g,text,t,y): return g["ticker"]==t and g["fiscal_year"]==y and clean(g["contains"]).lower() in clean(text).lower()
    matched=0; recall=0; first=[]
    for g in passages:
        ranks=[i for i,cid in enumerate(r["retrieved"],1) if cid in chunk_lookup and matching(g,chunk_lookup[cid]["text"],chunk_lookup[cid]["ticker"],chunk_lookup[cid]["fiscal_year"])]
        if ranks: recall+=1; first.extend(ranks)
        if any(matching(g,x["text"],x["ticker"],x["fiscal_year"]) for x in r["claims"]): matched+=1
    # Citation validity is structural; quote match measures only reference passage coverage.
    citation_ids={e["id"] for e in r["citations"]}
    refs=[eid for claim in r["claims"] for eid in claim["evidence_ids"]]+[eid for row in table.values() for eid in row["evidence_ids"]]
    valid_refs=sum(x in citation_ids for x in refs)
    success=r["status"]==c["expected_status"] and hits==len(gold) and matched==len(passages) and valid_refs==len(refs)
    return {"success":bool(success),"status_correct":r["status"]==c["expected_status"],"numeric_hits":hits,"numeric_total":len(gold),
            "passage_hits":matched,"passage_total":len(passages),"retrieval_hits":recall,"retrieval_total":len(passages),
            "reciprocal_rank":1/min(first) if first else 0,"citation_ids_valid":valid_refs,"citation_ids_total":len(refs),
            "latency_ms":r["duration_ms"]}

def aggregate(rows):
    def rate(a,b): return round(a/b,4) if b else None
    sums=lambda f:sum(r["score"][f] for r in rows)
    lat=sorted(r["score"]["latency_ms"] for r in rows)
    narr=[r for r in rows if r["score"]["retrieval_total"]]
    output={"n":len(rows),"task_success":rate(sums("success"),len(rows)),"status_accuracy":rate(sums("status_correct"),len(rows)),
            "numeric_accuracy":rate(sums("numeric_hits"),sums("numeric_total")),
            "gold_passage_coverage":rate(sums("passage_hits"),sums("passage_total")),
            "retrieval_passage_recall":rate(sums("retrieval_hits"),sums("retrieval_total")),
            "mrr_over_narrative_queries":rate(sum(r["score"]["reciprocal_rank"] for r in narr),len(narr)),
            "citation_id_validity":rate(sums("citation_ids_valid"),sums("citation_ids_total")),
            "numeric_fields":sums("numeric_total"),"passage_labels":sums("passage_total"),
            "median_latency_ms":round(median(lat),2) if lat else None,
            "p95_latency_ms":lat[max(0,__import__("math").ceil(len(lat)*.95)-1)] if lat else None}
    return output

def evaluate(path,case_path,out,modes,backend,reranker,limit=None,allow_draft=False):
    cases=read_jsonl(case_path)
    if len({c["case_id"] for c in cases})!=len(cases): raise ValueError("Duplicate case IDs")
    if not allow_draft and any(not c.get("reviewed") for c in cases): raise ValueError("Unreviewed cases; verify them first or explicitly --allow-draft.")
    if limit: cases=cases[:limit]
    engine=Engine(path,backend=backend,reranker=reranker)
    chunks={c["chunk_id"]:c for c in engine.retriever.chunks}
    config={"snapshot":path.name,"dataset_kind":engine.manifest["kind"],"case_sha256":sha(case_path.read_bytes()),"index_sha256":sha((path/"index.json").read_bytes()),
            "manifest_sha256":sha((path/"manifest.json").read_bytes()),"facts_sha256":sha((path/"facts.sqlite").read_bytes()),
            "backend":backend,"query_router":engine.query_router,"reranker":reranker,"embedding":engine.retriever.meta,"modes":modes,"limit":limit,
            "model_settings":{k:os.getenv(k) for k in ["FINSIGHT_OLLAMA_MODEL","FINSIGHT_HF_MODEL","FINSIGHT_HF_REVISION","FINSIGHT_BGE_REVISION","FINSIGHT_RERANK_REVISION","FINSIGHT_DEVICE","FINSIGHT_TOP_K","FINSIGHT_QUERY_ROUTER"]},
            "code_sha256":sha(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))),
            "python":platform.python_version(),"langgraph_version":version("langgraph"),
            "allow_draft":allow_draft,"created_at":now()}
    out.mkdir(parents=True,exist_ok=True)
    cfg=out/"run_config.json"; predictions=out/"predictions.jsonl"
    if cfg.exists():
        old=load(cfg)
        if {k:v for k,v in old.items() if k!="created_at"}!={k:v for k,v in config.items() if k!="created_at"}:
            raise ValueError("Run configuration changed; choose new output directory.")
    else: dump(cfg,config)
    rows=read_jsonl(predictions) if predictions.exists() else []
    done={(r["mode"],r["case_id"]) for r in rows}
    for mode in modes:
        for c in cases:
            if (mode,c["case_id"]) in done: continue
            query=Query(question=c["question"],tickers=c["tickers"],fiscal_years=c["fiscal_years"],mode=mode)
            started=time.perf_counter()
            try: response=engine.query(query); error=None
            except Exception as exc:
                error=type(exc).__name__+": "+str(exc)[:250]
                response={"status":"error","table":[],"claims":[],"retrieved":[],"citations":[],"duration_ms":(time.perf_counter()-started)*1000}
            score=score_case(c,response,chunks)
            row={"mode":mode,"case_id":c["case_id"],"family":c["family"],"case":c,"response":response,"score":score,"error":error}
            append_jsonl(predictions,row); rows.append(row)
    metrics={}
    for mode in modes:
        group=[r for r in rows if r["mode"]==mode]
        m=aggregate(group); m["by_family"]={f:aggregate([r for r in group if r["family"]==f]) for f in sorted({r["family"] for r in group})}
        metrics[mode]=m
    dump(out/"metrics.json",metrics)
    failures=[r for r in rows if not r["score"]["success"]]
    (out/"failure_analysis.md").write_text("# Cases requiring review\n\nThese are automatically flagged, not human diagnoses.\n\n"+"\n".join(f"- {r['mode']} / {r['case_id']}: expected {r['case']['expected_status']}, received {r['response']['status']}; numeric {r['score']['numeric_hits']}/{r['score']['numeric_total']}, passages {r['score']['passage_hits']}/{r['score']['passage_total']}; {r['error'] or 'inspect predictions.jsonl'}" for r in failures),encoding="utf-8")
    import csv
    with (out/"comparison.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["mode","n","task_success","numeric_accuracy","gold_passage_coverage","retrieval_passage_recall","mrr_over_narrative_queries","median_latency_ms","p95_latency_ms"]
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for mode,m in metrics.items():w.writerow({"mode":mode,**m})
    return metrics
