"""Repeatable product evaluation. Fictional fixtures are not a real-world benchmark."""
from __future__ import annotations
from decimal import Decimal, InvalidOperation
from contextlib import closing
import sqlite3
from statistics import median
from pathlib import Path
from collections import defaultdict
import json,random,time,os,platform
from importlib.metadata import version
from .common import load,read_jsonl,jsonl,dump,sha,now,append_jsonl,clean,key
from .facts import METRICS,RATIOS,fact_evidence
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

SCORING_VERSION = "strict-v2"
ANSWER_STATUSES = {"answered", "partial"}
ABSTENTION_STATUSES = {"unsupported", "clarification_needed", "insufficient_evidence"}


def numeric_key(row):
    return (row["ticker"], row["fiscal_year"], row["metric"])


def finite_decimal(value):
    try:
        number = Decimal(str(value))
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None


def validate_cases(cases, allow_draft=False):
    """Reject malformed/empty gold labels instead of awarding vacuous success."""
    if not cases:
        raise ValueError("No benchmark cases found.")
    seen = set()
    for c in cases:
        cid = c.get("case_id")
        if not isinstance(cid, str) or not cid.strip() or cid in seen:
            raise ValueError("Missing or duplicate case ID.")
        seen.add(cid)
        if not allow_draft and c.get("reviewed") is not True:
            raise ValueError(f"{cid}: unreviewed case; verify it or explicitly --allow-draft.")
        status = c.get("expected_status")
        if status not in ANSWER_STATUSES | ABSTENTION_STATUSES:
            raise ValueError(f"{cid}: invalid expected status.")
        gold, passages = c.get("gold_numeric"), c.get("gold_passages")
        if not isinstance(gold, list) or not isinstance(passages, list):
            raise ValueError(f"{cid}: gold_numeric and gold_passages must be lists.")
        if status in ANSWER_STATUSES and not (gold or passages):
            raise ValueError(f"{cid}: answer case has no reference labels.")
        if status in ABSTENTION_STATUSES and (gold or passages):
            raise ValueError(f"{cid}: abstention case cannot expect answer content.")
        keys = set()
        for g in gold:
            k = numeric_key(g)
            value, tol = finite_decimal(g.get("value")), finite_decimal(g.get("tolerance"))
            if k in keys or g.get("unit") not in {"USD", "ratio", "percent"} or value is None or tol is None or tol < 0:
                raise ValueError(f"{cid}: invalid or duplicate numeric label: {k}.")
            keys.add(k)
        passage_keys = set()
        for g in passages:
            text = clean(g.get("contains", "") or "").casefold()
            k = (g["ticker"], g["fiscal_year"], text)
            if not text or k in passage_keys:
                raise ValueError(f"{cid}: empty or duplicate passage label.")
            passage_keys.add(k)


def source_fact_lookup(path):
    """Read normalized fact records directly from the immutable SQLite snapshot."""
    with closing(sqlite3.connect((path / "facts.sqlite").resolve().as_uri() + "?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        rows = [dict(row) for row in con.execute("SELECT * FROM facts")]
    lookup = {f["fact_id"]: f for f in rows}
    # A derived total-liabilities record cites its reviewed balance-sheet inputs;
    # those component observations may not be standalone normalized metrics.
    for f in rows:
        if f.get("derivation_json"):
            for item in json.loads(f["derivation_json"]).get("inputs", []):
                lookup.setdefault(item["fact_id"], item)
    return lookup


def normalized_text(text):
    return clean(text or "").casefold()


def score_case(c, r, chunk_lookup, fact_lookup):
    gold = {numeric_key(g): g for g in c["gold_numeric"]}
    passages = c["gold_passages"]
    groups = {(g["ticker"], g["fiscal_year"]) for g in passages}
    status = r.get("status")
    status_correct = status == c["expected_status"]

    # Non-valued missing rows are diagnostics on partial/abstaining responses;
    # they cannot be used as successful predictions.
    table_rows = r.get("table", [])
    predicted = [row for row in table_rows if row.get("status") == "ok" or row.get("value") is not None]
    by_key = defaultdict(list)
    for row in predicted:
        by_key[numeric_key(row)].append(row)
    hits = 0
    for k, g in gold.items():
        rows = by_key.get(k, [])
        if len(rows) != 1:
            continue
        row = rows[0]
        value = finite_decimal(row.get("value"))
        expected = finite_decimal(g["value"])
        tolerance = finite_decimal(g["tolerance"])
        if row.get("status") == "ok" and row.get("unit") == g["unit"] and value is not None and expected is not None and tolerance is not None and abs(value - expected) <= tolerance:
            hits += 1
    unexpected = sum(len(rows) for k, rows in by_key.items() if k not in gold)
    duplicates = sum(len(rows) - 1 for rows in by_key.values())
    scope_correct = not unexpected and not duplicates
    if status == "answered" and len(table_rows) != len(predicted):
        scope_correct = False

    # Verify citation metadata against actual snapshot records, not merely IDs
    # present in the response. This is a source/lineage check, not human review.
    citations = r.get("citations", [])
    citation_map = {e["id"]: e for e in citations}
    duplicate_citations = len(citations) - len(citation_map)
    used_ids = set()
    refs_total = refs_valid = source_refs_valid = 0
    items_total = items_grounded = 0

    def valid_source(eid):
        e = citation_map.get(eid)
        if not e:
            return False
        if e.get("kind") == "fact":
            f = fact_lookup.get(eid)
            if not f:
                return False
            expected = fact_evidence(f)
        else:
            ch = chunk_lookup.get(eid)
            if not ch:
                return False
            expected = {**ch, "kind": ch["modality"]}
        return all(e.get(k) == expected.get(k) for k in ("kind", "ticker", "fiscal_year", "doc_id", "source_url")) and normalized_text(e.get("text")) == normalized_text(expected.get("text"))

    def check_item(item, is_claim):
        nonlocal refs_total, refs_valid, source_refs_valid, items_total, items_grounded
        refs = item.get("evidence_ids") or []
        items_total += 1
        refs_total += len(refs)
        refs_valid += sum(eid in citation_map for eid in refs)
        source_refs_valid += sum(valid_source(eid) for eid in refs)
        used_ids.update(refs)
        if not refs or len(refs) != len(set(refs)) or not all(valid_source(eid) for eid in refs):
            return False
        t, y = item["ticker"], item["fiscal_year"]
        if is_claim:
            text = normalized_text(item.get("text"))
            ok = bool(text) and all(
                eid in chunk_lookup and citation_map[eid].get("kind") != "fact"
                and (chunk_lookup[eid]["ticker"], chunk_lookup[eid]["fiscal_year"]) == (t, y)
                and text in normalized_text(chunk_lookup[eid]["text"])
                for eid in refs
            )
        else:
            if any(eid not in fact_lookup or citation_map[eid].get("kind") != "fact" for eid in refs):
                return False
            facts = [fact_lookup[eid] for eid in refs]
            metric = item["metric"]
            if metric in RATIOS:
                a, b, _, _ = RATIOS[metric]
                expected_keys = {(t, y, a), (t, y - 1 if metric == "revenue_growth_pct" else y, b)}
                ok = len(facts) == len(expected_keys) and {numeric_key(f) for f in facts} == expected_keys
            else:
                matches = [f for f in facts if numeric_key(f) == numeric_key(item)]
                ok = len(matches) == 1
                if ok:
                    fact = matches[0]
                    required = {fact["fact_id"]}
                    if fact.get("derivation_json"):
                        required.update(i["fact_id"] for i in json.loads(fact["derivation_json"])["inputs"])
                    ok = set(refs) == required and fact.get("unit") == item.get("unit") and finite_decimal(fact.get("value")) is not None and finite_decimal(fact["value"]) == finite_decimal(item.get("value"))
        items_grounded += int(ok)
        return bool(ok)

    for row in predicted:
        check_item(row, False)

    claims = r.get("claims", [])
    grounded_claims = []
    outside_claims = 0
    for claim in claims:
        if (claim["ticker"], claim["fiscal_year"]) not in groups:
            outside_claims += 1
        if check_item(claim, True):
            grounded_claims.append(claim)

    def matching(g, text, ticker, year):
        return g["ticker"] == ticker and g["fiscal_year"] == year and normalized_text(g["contains"]) in normalized_text(text)

    matched = recall = 0
    first = []
    for g in passages:
        ranks = [
            rank for rank, cid in enumerate(r.get("retrieved", []), 1)
            if cid in chunk_lookup and matching(g, chunk_lookup[cid]["text"], chunk_lookup[cid]["ticker"], chunk_lookup[cid]["fiscal_year"])
        ]
        if ranks:
            recall += 1
            first.extend(ranks)
        if any(matching(g, claim.get("text"), claim["ticker"], claim["fiscal_year"]) for claim in grounded_claims):
            matched += 1

    unused_citations = len(set(citation_map) - used_ids)
    content_correct = not (status == "answered" and (r.get("missing") or not (predicted or claims))) and not (
        c["expected_status"] in ABSTENTION_STATUSES
        and (predicted or claims or citations or r.get("calculations") or r.get("risk_comparison"))
    )
    success = (
        status_correct and hits == len(gold) and matched == len(passages)
        and scope_correct and not outside_claims and content_correct
        and items_grounded == items_total and not duplicate_citations and not unused_citations
    )
    return {
        "success": bool(success), "status_correct": status_correct,
        "numeric_hits": hits, "numeric_total": len(gold), "numeric_predictions": len(predicted),
        "unexpected_numeric_rows": unexpected, "duplicate_numeric_rows": duplicates,
        "numeric_scope_correct": scope_correct, "outside_claims": outside_claims,
        "passage_hits": matched, "passage_total": len(passages),
        "retrieval_hits": recall, "retrieval_total": len(passages),
        "reciprocal_rank": 1 / min(first) if first else 0,
        "citation_ids_valid": refs_valid, "citation_ids_total": refs_total,
        "citation_sources_valid": source_refs_valid, "grounded_items": items_grounded,
        "grounding_items_total": items_total, "duplicate_citations": duplicate_citations,
        "unused_citations": unused_citations, "content_correct": content_correct,
        "latency_ms": r["duration_ms"],
    }


def aggregate(rows):
    def rate(a,b): return round(a/b,4) if b else None
    sums=lambda f:sum(r["score"][f] for r in rows)
    lat=sorted(r["score"]["latency_ms"] for r in rows)
    narr=[r for r in rows if r["score"]["retrieval_total"]]
    output={"n":len(rows),"task_success":rate(sums("success"),len(rows)),"status_accuracy":rate(sums("status_correct"),len(rows)),
            "numeric_accuracy":rate(sums("numeric_hits"),sums("numeric_total")),
            "numeric_precision":rate(sums("numeric_hits"),sums("numeric_predictions")),
            "numeric_scope_accuracy":rate(sums("numeric_scope_correct"),len(rows)),
            "unexpected_numeric_rows":sums("unexpected_numeric_rows"),
            "duplicate_numeric_rows":sums("duplicate_numeric_rows"),
            "outside_claims":sums("outside_claims"),
            "gold_passage_coverage":rate(sums("passage_hits"),sums("passage_total")),
            "retrieval_passage_recall":rate(sums("retrieval_hits"),sums("retrieval_total")),
            "mrr_over_narrative_queries":rate(sum(r["score"]["reciprocal_rank"] for r in narr),len(narr)),
            "citation_id_validity":rate(sums("citation_ids_valid"),sums("citation_ids_total")),
            "citation_source_validity":rate(sums("citation_sources_valid"),sums("citation_ids_total")),
            "item_grounding_rate":rate(sums("grounded_items"),sums("grounding_items_total")),
            "grounding_items":sums("grounding_items_total"),
            "numeric_fields":sums("numeric_total"),"passage_labels":sums("passage_total"),
            "median_latency_ms":round(median(lat),2) if lat else None,
            "p95_latency_ms":lat[max(0,__import__("math").ceil(len(lat)*.95)-1)] if lat else None}
    return output

def evaluate(path,case_path,out,modes,backend,reranker,limit=None,allow_draft=False,benchmark_role="development"):
    if not modes or len(set(modes)) != len(modes):
        raise ValueError("Evaluation modes must be nonempty and unique.")
    cases=read_jsonl(case_path)
    validate_cases(cases, allow_draft)
    if limit is not None:
        if limit <= 0: raise ValueError("Evaluation limit must be positive.")
        cases=cases[:limit]
    engine=Engine(path,backend=backend,reranker=reranker)
    chunks={c["chunk_id"]:c for c in engine.retriever.chunks}
    facts=source_fact_lookup(path)
    role = "synthetic_fixture" if engine.manifest["kind"] == "synthetic" else "draft" if allow_draft else benchmark_role
    config={"scoring_version":SCORING_VERSION,"benchmark_role":role,"case_count":len(cases),"snapshot":path.name,"dataset_kind":engine.manifest["kind"],"case_sha256":sha(case_path.read_bytes()),"index_sha256":sha((path/"index.json").read_bytes()),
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
    else:
        if predictions.exists():
            raise ValueError("Predictions exist without run configuration; choose a new output directory.")
        dump(cfg,config)
    rows=read_jsonl(predictions) if predictions.exists() else []
    expected={c["case_id"]:c for c in cases}
    done=set()
    for r in rows:
        k=(r["mode"],r["case_id"])
        if k in done or k[0] not in modes or k[1] not in expected or r.get("case")!=expected[k[1]]:
            raise ValueError("Duplicate or incompatible saved prediction; choose a new output directory.")
        done.add(k)
        r["score"]=score_case(expected[k[1]],r["response"],chunks,facts)
    for mode in modes:
        for c in cases:
            if (mode,c["case_id"]) in done: continue
            query=Query(question=c["question"],tickers=c["tickers"],fiscal_years=c["fiscal_years"],mode=mode)
            started=time.perf_counter()
            try: response=engine.query(query); error=None
            except Exception as exc:
                error=type(exc).__name__+": "+str(exc)[:250]
                response={"status":"error","table":[],"claims":[],"retrieved":[],"citations":[],"duration_ms":(time.perf_counter()-started)*1000}
            score=score_case(c,response,chunks,facts)
            row={"mode":mode,"case_id":c["case_id"],"family":c["family"],"case":c,"response":response,"score":score,"error":error}
            append_jsonl(predictions,row); rows.append(row)
    metrics={}
    for mode in modes:
        group=[r for r in rows if r["mode"]==mode]
        m=aggregate(group); m["by_family"]={f:aggregate([r for r in group if r["family"]==f]) for f in sorted({r["family"] for r in group})}
        metrics[mode]=m
    dump(out/"metrics.json",metrics)
    failures=[r for r in rows if not r["score"]["success"]]
    (out/"failure_analysis.md").write_text("# Cases requiring review\n\nThese are automatically flagged, not human diagnoses.\n\n"+"\n".join(f"- {r['mode']} / {r['case_id']}: expected {r['case']['expected_status']}, received {r['response']['status']}; numeric {r['score']['numeric_hits']}/{r['score']['numeric_total']}, passages {r['score']['passage_hits']}/{r['score']['passage_total']}; unexpected rows {r['score']['unexpected_numeric_rows']}, duplicate rows {r['score']['duplicate_numeric_rows']}, out-of-scope claims {r['score']['outside_claims']}, grounded items {r['score']['grounded_items']}/{r['score']['grounding_items_total']}; {r['error'] or 'inspect predictions.jsonl'}" for r in failures),encoding="utf-8")
    import csv
    with (out/"comparison.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["mode","n","task_success","numeric_accuracy","numeric_precision","numeric_scope_accuracy","item_grounding_rate","gold_passage_coverage","retrieval_passage_recall","mrr_over_narrative_queries","median_latency_ms","p95_latency_ms"]
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader()
        for mode,m in metrics.items():w.writerow({"mode":mode,**m})
    return metrics
