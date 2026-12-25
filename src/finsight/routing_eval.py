"""Evaluate routing only: scope, intent, metric set and refusal, not answer accuracy."""
from __future__ import annotations
import json, os, time
from pathlib import Path
from statistics import median
from collections import defaultdict

from .agent import Engine
from .common import read_jsonl, dump, jsonl, sha, now
from .schemas import Query
from .facts import ALL_METRICS


def route_one(engine, question):
    s={"query":question.model_dump(),"trace":[]}
    validated=engine.validate(s)
    if validated.get("stop"):
        return {"status":validated["stop"],"intent":None,"metrics":[],"tickers":[],"fiscal_years":[],
                "missing":validated.get("missing",[]),"trace":validated.get("_event",{})}
    s.update(validated)
    planned=engine.plan(s)
    plan=planned.get("plan",{})
    return {"status":planned.get("stop","ready"),"intent":plan.get("intent"),
            "metrics":plan.get("metrics",[]),"tickers":s["tickers"],"fiscal_years":s["years"],
            "missing":planned.get("missing",[]),"trace":planned.get("_event",{})}


def score(c,r):
    # Some non-ready cases allow alternate safe refusal statuses; this is a
    # routing benchmark, not the original strict status-accuracy benchmark.
    statuses=c.get("accepted_statuses",[c["expected_status"]])
    status_ok=r["status"] in statuses
    intended_ready=c["expected_status"]=="ready"
    intent_ok=(r["intent"]==c.get("expected_intent")) if intended_ready else r["status"]!="ready"
    metrics_ok=set(r["metrics"])==set(c.get("expected_metrics",[]))
    scope_ok=(set(r["tickers"])==set(c.get("expected_tickers",c["tickers"])) and set(r["fiscal_years"])==set(c.get("expected_years",c["fiscal_years"]))) if intended_ready else True
    return {"success":status_ok and intent_ok and metrics_ok and scope_ok,"status_ok":status_ok,
            "intent_ok":intent_ok,"metrics_ok":metrics_ok,"scope_ok":scope_ok,
            "unsafe_ready":not intended_ready and r["status"]=="ready"}


def evaluate_routing(path,cases,out,backend,reranker,router):
    rows=read_jsonl(cases)
    if not rows or len({c["case_id"] for c in rows})!=len(rows):
        raise ValueError("Nonempty unique routing cases required")
    for c in rows:
        if not set(c.get("expected_metrics",[]))<=ALL_METRICS: raise ValueError("Invalid metric label")
    out=Path(out)
    if out.exists() and any(out.iterdir()): raise ValueError("Use a fresh routing report directory.")
    engine=Engine(path,backend=backend,reranker=reranker,query_router=router)
    config={"snapshot":path.name,"kind":engine.manifest["kind"],"router":router,"backend":backend,"reranker":reranker,
            "cases_sha256":sha(cases.read_bytes()),"manifest_sha256":sha((path/"manifest.json").read_bytes()),
            "index_sha256":sha((path/"index.json").read_bytes()),"embedding":engine.retriever.meta,
            "code_sha256":sha(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))),
            "model_settings":{k:os.getenv(k) for k in ["FINSIGHT_OLLAMA_MODEL","FINSIGHT_HF_MODEL","FINSIGHT_BGE_REVISION","FINSIGHT_DEVICE"]},
            "created_at":now(),"evaluation_type":"routing_only"}
    predictions=[]
    for c in rows:
        q=Query(question=c["question"],tickers=c["tickers"],fiscal_years=c["fiscal_years"],mode="agentic")
        start=time.perf_counter()
        try: r=route_one(engine,q);error=None
        except Exception as e:
            error=type(e).__name__+": "+str(e)[:150]
            r={"status":"error","intent":None,"metrics":[],"tickers":[],"fiscal_years":[]}
        predictions.append({"case_id":c["case_id"],"family":c["family"],"case":c,"route":r,
                            "score":score(c,r),"latency_ms":round((time.perf_counter()-start)*1000,2),"error":error})
    def aggregate(group):
        n=len(group)
        return {"n":n,"routing_success":round(sum(r["score"]["success"] for r in group)/n,4),
                "status_accuracy":round(sum(r["score"]["status_ok"] for r in group)/n,4),
                "metric_set_accuracy":round(sum(r["score"]["metrics_ok"] for r in group)/n,4),
                "unsafe_ready_count":sum(r["score"]["unsafe_ready"] for r in group),
                "median_routing_ms":median(r["latency_ms"] for r in group)}
    result=aggregate(predictions)
    families=defaultdict(list)
    for r in predictions: families[r["family"]].append(r)
    result["by_family"]={f:aggregate(group) for f,group in sorted(families.items())}
    result["note"]="Routing only; no SQL, retrieval, source verification or answer scoring executed. Safe statuses can be accepted equivalently."
    out.mkdir(parents=True,exist_ok=True)
    dump(out/"run_config.json",config);dump(out/"metrics.json",result);jsonl(out/"predictions.jsonl",predictions)
    (out/"failure_analysis.md").write_text("# Routing cases to review\n\n"+"\n".join(
        "- "+r["case_id"]+": expected "+r["case"]["expected_status"]+" / "+str(r["case"].get("expected_metrics",[]))+
        "; got "+r["route"]["status"]+" / "+str(r["route"]["metrics"]) for r in predictions if not r["score"]["success"]),encoding="utf-8")
    return result
