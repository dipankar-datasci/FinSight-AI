"""FinSight CLI. Every README command maps to implemented code."""
import argparse,json,os,sys
from pathlib import Path
from .common import root

def main():
    p=argparse.ArgumentParser(prog="finsight",description="FinSight AI data, retrieval, agent, benchmark and demo utilities.")
    sub=p.add_subparsers(dest="cmd",required=True)
    def command(name,snapshot=True):
        a=sub.add_parser(name)
        if snapshot: a.add_argument("--snapshot",default=None); a.add_argument("--home",default=None)
        return a
    def embed(a):
        a.add_argument("--embedding",choices=["hash","bge"],default="hash")
        a.add_argument("--device",default=os.getenv("FINSIGHT_DEVICE","cpu"))
    def inference(a):
        a.add_argument("--backend",choices=["rules","ollama","hf"],default=os.getenv("FINSIGHT_BACKEND","rules"))
        a.add_argument("--reranker",choices=["lexical","bge"],default=os.getenv("FINSIGHT_RERANKER","lexical"))
    a=command("demo-init");embed(a)
    a=command("ingest")
    a.add_argument("--tickers",nargs="+",default=["AAPL","MSFT","GOOGL"]);a.add_argument("--years",nargs="+",type=int,default=[2022,2023,2024])
    command("parse")
    a=command("normalize-facts");a.add_argument("--overrides",type=Path);a.add_argument("--balance-sheet-reviews",type=Path)
    a=command("build-index");embed(a)
    command("validate")
    a=command("ask");inference(a)
    a.add_argument("--question",required=True);a.add_argument("--tickers",nargs="*",default=[]);a.add_argument("--years",nargs="*",type=int,default=[])
    a.add_argument("--mode",choices=["dense","sparse","hybrid","reranked","agentic"],default="agentic")
    a.add_argument("--output",type=Path)
    a=command("facts");a.add_argument("--tickers",nargs="+",required=True);a.add_argument("--years",nargs="+",type=int,required=True);a.add_argument("--metrics",nargs="+",required=True)
    a=command("make-eval");a.add_argument("--out",type=Path,required=True)
    a=command("evaluate");inference(a);a.add_argument("--cases",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    a.add_argument("--modes",nargs="+",choices=["dense","sparse","hybrid","reranked","agentic"],default=["dense","hybrid","reranked","agentic"])
    a.add_argument("--limit",type=int);a.add_argument("--allow-draft",action="store_true");a.add_argument("--benchmark-role",choices=["development","frozen_challenge"],default="development")
    a=command("routing-eval");inference(a);a.add_argument("--cases",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    a.add_argument("--router",choices=["legacy","semantic"],required=True)
    a=command("financebench-prepare",False);a.add_argument("--source",type=Path,required=True);a.add_argument("--out",type=Path,required=True);embed(a)
    a=command("financebench-eval",False);a.add_argument("--data",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    a.add_argument("--modes",nargs="+",choices=["dense","sparse","hybrid","reranked"],default=["dense","hybrid","reranked"])
    a.add_argument("--reranker",choices=["lexical","bge"],default="lexical");a.add_argument("--device",default="cpu");a.add_argument("--k",type=int,default=5)
    args=p.parse_args()
    try:
        if args.cmd=="financebench-prepare":
            from .financebench import prepare
            result=prepare(args.source,args.out,args.embedding,args.device)
        elif args.cmd=="financebench-eval":
            from .financebench import run
            result=run(args.data,args.out,args.modes,args.reranker,args.device,args.k)
        else:
            path=root(args.snapshot or ("demo" if args.cmd=="demo-init" else None),args.home)
            if args.cmd=="demo-init":
                from .demo import init_demo
                from .retrieval import build_index
                from .validate import validate
                init_demo(path);build_index(path,args.embedding,args.device);result=validate(path)
            elif args.cmd=="ingest":
                from .ingest import ingest
                result=ingest(path,[t.upper() for t in args.tickers],args.years)
            elif args.cmd=="parse":
                from .parse import parse_snapshot
                result=parse_snapshot(path)
            elif args.cmd=="normalize-facts":
                from .facts import normalize_snapshot
                result=normalize_snapshot(path,args.overrides,args.balance_sheet_reviews)
            elif args.cmd=="build-index":
                from .retrieval import build_index
                result=build_index(path,args.embedding,args.device)
            elif args.cmd=="validate":
                from .validate import validate
                result=validate(path)
            elif args.cmd=="ask":
                from .agent import Engine
                from .schemas import Query
                result=Engine(path,args.backend,args.reranker).query(Query(question=args.question,tickers=args.tickers,fiscal_years=args.years,mode=args.mode))
                if args.output:
                    from .common import dump
                    dump(args.output,result)
            elif args.cmd=="facts":
                from .facts import compare,FactStore,ALL_METRICS
                from .common import checked_snapshot
                if not set(args.metrics)<=ALL_METRICS: raise ValueError("Unknown metric. Allowed: "+", ".join(sorted(ALL_METRICS)))
                table,calcs,evidence,details=compare(FactStore(path,checked_snapshot(path)),args.tickers,args.years,args.metrics)
                result={"table":table,"calculations":calcs,"citations":list(evidence.values()),"query":details}
            elif args.cmd=="routing-eval":
                from .routing_eval import evaluate_routing
                result=evaluate_routing(path,args.cases,args.out,args.backend,args.reranker,args.router)
            elif args.cmd=="make-eval":
                from .evaluation import create_cases
                result=create_cases(path,args.out)
            elif args.cmd=="evaluate":
                from .evaluation import evaluate
                result=evaluate(path,args.cases,args.out,args.modes,args.backend,args.reranker,args.limit,args.allow_draft,args.benchmark_role)
        print(json.dumps(result,indent=2,ensure_ascii=False))
    except Exception as e:
        print(f"FinSight error: {type(e).__name__}: {e}",file=sys.stderr);sys.exit(1)
