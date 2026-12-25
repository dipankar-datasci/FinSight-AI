from .common import checked_snapshot,read_jsonl,load,sha
from .ingest import verify_raw
from .facts import FactStore,METRICS
from decimal import Decimal
import sqlite3

def validate(path):
    m=checked_snapshot(path); verify_raw(path,m)
    docs={d["doc_id"]:d for d in m["documents"]}
    cs=read_jsonl(path/"chunks.jsonl")
    if not cs or len(cs)!=len({c["chunk_id"] for c in cs}): raise ValueError("Empty or duplicate chunks")
    for c in cs:
        d=docs[c["doc_id"]]
        if not c["text"] or any(c[k]!=d[k] for k in ["ticker","fiscal_year","accession","source_url"]):
            raise ValueError("Chunk scope or provenance mismatch")
    fs=read_jsonl(path/"facts.jsonl")
    if len(fs)!=len({x["fact_id"] for x in fs}): raise ValueError("Duplicate facts")
    for f in fs:
        d=docs[f["doc_id"]]
        if f["metric"] not in METRICS or f["unit"]!="USD" or not Decimal(f["value"]).is_finite() or any(f[k]!=d[k] for k in ["ticker","fiscal_year","accession","period_end"]):
            raise ValueError("Fact scope, unit or metric mismatch")
    with sqlite3.connect((path/"facts.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as con:
        if con.execute("PRAGMA integrity_check").fetchone()[0]!="ok":raise ValueError("SQLite integrity check failed")
        if con.execute("SELECT count(*) FROM verified_facts").fetchone()[0]!=len(fs):raise ValueError("SQLite fact count mismatch")
    index=load(path/"index.json")
    if index["chunks_sha256"]!=sha((path/"chunks.jsonl").read_bytes()) or index["vectors_sha256"]!=sha((path/"vectors.npy").read_bytes()) or index["rows"]!=len(cs):
        raise ValueError("Index mismatch")
    return {"status":"ok","snapshot":path.name,"kind":m["kind"],"documents":len(docs),"chunks":len(cs),"facts":len(fs),
            "unresolved_facts":load(path/"facts_report.json")["missing_or_ambiguous"],
            "note":"Structural validation is not independent manual verification of source values."}
