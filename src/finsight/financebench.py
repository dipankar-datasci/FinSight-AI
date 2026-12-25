"""Separate FinanceBench page-retrieval benchmark; exact source PDFs required."""
from pathlib import Path
from .common import read_jsonl,jsonl,dump,clean,key,sha
from .retrieval import build_index,Retriever
import re

def prepare(source:Path,out:Path,embedding,device):
    import pymupdf
    questions=read_jsonl(source/"data/financebench_open_source.jsonl")
    meta={x["doc_name"]:x for x in read_jsonl(source/"data/financebench_document_information.jsonl")}
    names={e["evidence_doc_name"] for q in questions for e in q["evidence"]}|{q["doc_name"] for q in questions}
    records=[]; missing=[]; pages=set(); docs={}
    out.mkdir(parents=True,exist_ok=True)
    for name in sorted(names):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name): raise ValueError("Invalid benchmark doc_name")
        file=source/"pdfs"/(name+".pdf")
        if not file.is_file(): missing.append(name); continue
        docs[name]=sha(file.read_bytes())
        with pymupdf.open(file) as pdf:
            for i,page in enumerate(pdf):
                text=clean(page.get_text()); words=text.split()
                if not words: continue
                pages.add((name,i))
                for j in range(0,len(words),190):
                    part=" ".join(words[j:j+230])
                    records.append({"chunk_id":key(name,i,j,part),"doc_id":name,"ticker":name,"company":meta.get(name,{}).get("company",name),
                    "fiscal_year":0,"period_end":"","accession":name,"source_url":meta.get(name,{}).get("doc_link"),"section":"pdf",
                    "section_title":"PDF","modality":"text","locator":f"PDF page {i+1}; zero-based index {i}","page_index":i,
                    "text":part,"search_text":part})
                    if j+230>=len(words): break
    if not records: raise ValueError("No extractable PDFs; follow FinanceBench repository instructions.")
    jsonl(out/"chunks.jsonl",records)
    cases=[]
    for q in questions:
        gold=sorted({(x["evidence_doc_name"],x["evidence_page_num"]) for x in q["evidence"]})
        cases.append({"case_id":str(q["financebench_id"]),"question":q["question"],"doc_name":q["doc_name"],
                      "gold_answer":q["answer"],"gold_pages":[list(x) for x in gold],
                      "covered":bool(gold) and all(x in pages for x in gold) and q["doc_name"] in docs})
    jsonl(out/"cases.jsonl",cases)
    dump(out/"coverage.json",{"total":len(cases),"covered":sum(q["covered"] for q in cases),"missing_documents":missing,"document_hashes":docs,
                              "note":"Coverage requires all annotated pages to exist and yield text; gold answers never included in index."})
    build_index(out,embedding,device)
    return {"cases":len(cases),"covered":sum(q["covered"] for q in cases),"chunks":len(records)}

def run(path,out,modes,reranker,device,k=5):
    retriever=Retriever(path,reranker,device); cases=read_jsonl(path/"cases.jsonl")
    byid={c["chunk_id"]:c for c in retriever.chunks}
    results=[]; metrics={}
    for mode in modes:
        for c in cases:
            # Closed document scope: all expected evidence docs and primary doc are supplied by benchmark metadata.
            # Use only primary doc as query scope, not gold evidence_doc_name (prevents leaking gold doc IDs).
            hits=retriever.search(c["question"],[c["doc_name"]],[0],mode=mode,k=k) if c["covered"] else []
            ranked_pages=[]
            for hit in hits:
                row=byid[hit["id"]]; p=[row["doc_id"],row["page_index"]]
                if p not in ranked_pages: ranked_pages.append(p)
            hit_ranks=[i for i,p in enumerate(ranked_pages,1) if p in c["gold_pages"]]
            results.append({"case_id":c["case_id"],"mode":mode,"covered":c["covered"],"gold_pages":c["gold_pages"],"retrieved_pages":ranked_pages,
                            "hit":bool(hit_ranks),"recall":len(hit_ranks)/len(c["gold_pages"]) if c["gold_pages"] else 0,
                            "rr":1/min(hit_ranks) if hit_ranks else 0})
        rr=[r for r in results if r["mode"]==mode and r["covered"]]; n=len(rr)
        metrics[mode]={"total":len(cases),"covered":n,"hit_at_k":sum(x["hit"] for x in rr)/n if n else None,
                       "page_recall_at_k":sum(x["recall"] for x in rr)/n if n else None,"mrr":sum(x["rr"] for x in rr)/n if n else None,"k_chunks":k}
    out.mkdir(parents=True,exist_ok=True);jsonl(out/"predictions.jsonl",results);dump(out/"metrics.json",metrics)
    return metrics
