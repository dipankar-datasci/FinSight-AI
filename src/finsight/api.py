"""Local research API, bounded concurrent inference, optional static frontend."""
from pathlib import Path
from threading import Lock
import os
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .common import root,checked_snapshot,load
from .schemas import Query
from .agent import Engine
from .facts import ALL_METRICS

def create_app(snapshot=None,home=None,backend=None,reranker=None,static_dir=None):
    app=FastAPI(title="FinSight AI",version="1.0.0",description="Historical filing research; not an investment adviser.")
    path=root(snapshot,home)
    lock=Lock(); holder={"engine":None}
    origins=[origin.strip() for origin in os.getenv("FINSIGHT_CORS_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]
    app.add_middleware(CORSMiddleware,allow_origins=origins,
                       allow_credentials=False,allow_methods=["GET","POST"],allow_headers=["Content-Type"])
    def engine():
        if holder["engine"] is None:
            holder["engine"]=Engine(path,backend,reranker,trace_dir=path/"logs")
        return holder["engine"]
    @app.get("/health")
    def health():
        ready=all((path/f).is_file() for f in ["manifest.json","chunks.jsonl","facts.sqlite","vectors.npy","index.json"])
        return {"status":"ok" if ready else "setup_required","snapshot":path.name,
                "artifacts_present":ready,"engine_loaded":holder["engine"] is not None,
                "backend":backend or os.getenv("FINSIGHT_BACKEND","rules"),
                "reranker":reranker or os.getenv("FINSIGHT_RERANKER","lexical"),
                "query_router":os.getenv("FINSIGHT_QUERY_ROUTER","legacy")}
    @app.get("/api/v1/universe")
    def universe():
        try: m=checked_snapshot(path)
        except ValueError as e: raise HTTPException(503,str(e))
        companies={}
        for d in m["documents"]:
            c=companies.setdefault(d["ticker"],{"ticker":d["ticker"],"name":d["company"],"years":[]})
            c["years"].append({"year":d["fiscal_year"],"period_end":d["period_end"]})
        return {"snapshot":m["snapshot_id"],"kind":m["kind"],"companies":list(companies.values()),"metrics":sorted(ALL_METRICS),
                "embedding":load(path/"index.json")["embedding"] if (path/"index.json").exists() else None}
    @app.post("/api/v1/query")
    def query(request:Query):
        if not lock.acquire(blocking=False):raise HTTPException(429,"An analysis is already running. Try again shortly.")
        try:
            return engine().query(request)
        except (ValueError,FileNotFoundError) as e: raise HTTPException(503,str(e))
        except Exception as e:
            # Do not expose raw model/network logs or secrets over HTTP.
            raise HTTPException(503,f"Analysis failed ({type(e).__name__}). Check server console and setup.")
        finally: lock.release()
    @app.get("/api/v1/evaluations")
    def evaluations():
        report=os.getenv("FINSIGHT_EVAL_REPORT")
        if not report:return {"available":False,"message":"Run evaluation and set FINSIGHT_EVAL_REPORT to metrics.json."}
        p=Path(report)
        try:
            config=load(p.parent/"run_config.json")
            if config.get("evaluation_type")=="routing_only":
                return {"available":False,"message":"Routing-only results are separate. Select a full answer-evaluation report."}
            return {"available":True,"metrics":load(p),"config":config}
        except (ValueError,OSError):return {"available":False,"message":"Evaluation report unavailable."}
    static=Path(static_dir or os.getenv("FINSIGHT_STATIC_DIR","frontend/dist"))
    if static.is_dir():app.mount("/",StaticFiles(directory=static,html=True),name="frontend")
    return app

app=create_app()
