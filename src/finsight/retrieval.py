"""Exact scoped dense search + BM25 + RRF + optional neural cross-encoder."""
from __future__ import annotations
from collections import Counter
from math import log
from pathlib import Path
import hashlib, os
import numpy as np
from .common import tokens,read_jsonl,load,dump,sha
from .evidence import focused_lexical_scores
BGE="BAAI/bge-small-en-v1.5"
RERANK="BAAI/bge-reranker-base"
STOP=set("the a an to of for in is was are were did does do what how and or on at compare between from with which this company disclosed report fiscal year risks risk show tell me".split())

def faiss_enabled():
    """Keep the optional native acceleration opt-in; NumPy is exact and portable."""
    return os.getenv("FINSIGHT_USE_FAISS","").strip().casefold() in {"1","true","yes"}

class Embedder:
    def __init__(self,kind,device="cpu"):
        if kind not in {"hash","bge"}: raise ValueError("Unknown embedding backend")
        self.kind=kind; self.device=device; self.model=None
        if kind=="bge":
            from sentence_transformers import SentenceTransformer
            self.model=SentenceTransformer(BGE,device=device,revision=os.getenv("FINSIGHT_BGE_REVISION") or None)
    def encode(self,texts,query=False):
        if self.model:
            if query: texts=["Represent this sentence for searching relevant passages: "+t for t in texts]
            return np.asarray(self.model.encode(texts,batch_size=16,normalize_embeddings=True,show_progress_bar=False),dtype=np.float32)
        # Lightweight feature hashing, NOT a pretrained semantic embedding model.
        out=np.zeros((len(texts),1024),dtype=np.float32)
        for i,text in enumerate(texts):
            ts=tokens(text); features=ts+[" ".join(ts[j:j+2]) for j in range(len(ts)-1)]
            for term,n in Counter(features).items():
                h=int.from_bytes(hashlib.blake2b(term.encode(),digest_size=8).digest(),"little")
                out[i,h%1024]+= (1 if h>>63 else -1)*(1+log(n))
        norms=np.linalg.norm(out,axis=1,keepdims=True); out/=np.maximum(norms,1e-12)
        return out

def build_index(path,kind="hash",device="cpu"):
    chunks=read_jsonl(path/"chunks.jsonl")
    if not chunks: raise ValueError("Empty chunk corpus")
    emb=Embedder(kind,device)
    vectors=emb.encode([r["search_text"] for r in chunks])
    np.save(path/"vectors.npy",vectors,allow_pickle=False)
    faiss_used=False
    if faiss_enabled():
        try:
            import faiss
            index=faiss.IndexFlatIP(vectors.shape[1]); index.add(vectors); faiss.write_index(index,str(path/"index.faiss")); faiss_used=True
        except ImportError: pass
    meta={"embedding":kind,"model":BGE if kind=="bge" else "hash-1024-v1","revision":os.getenv("FINSIGHT_BGE_REVISION") or "default",
          "rows":len(chunks),"dim":vectors.shape[1],
          "chunks_sha256":sha((path/"chunks.jsonl").read_bytes()),"vectors_sha256":sha((path/"vectors.npy").read_bytes()),"faiss_exported":faiss_used}
    dump(path/"index.json",meta); return meta

def bm25(query,docs):
    q=set(tokens(query)); ds=[Counter(tokens(t)) for t in docs]; n=len(ds)
    avg=max(1,sum(sum(d.values()) for d in ds)/max(1,n)); df=Counter(t for d in ds for t in d)
    out=[]
    for d in ds:
        length=sum(d.values()); score=0.0
        for t in q:
            f=d[t]; idf=log(1+(n-df[t]+.5)/(df[t]+.5))
            if f: score+=idf*f*2.5/(f+1.5*(.25+.75*length/avg))
        out.append(score)
    return out
def ranked(scores,ids,k):
    return sorted(zip(ids,scores),key=lambda r:(-float(r[1]),r[0]))[:k]
def rrf(lists,k=60):
    scores={}
    for entries in lists:
        for rank,(i,_) in enumerate(entries,1): scores[i]=scores.get(i,0)+1/(k+rank)
    return sorted(scores.items(),key=lambda r:(-r[1],r[0]))

class Retriever:
    def __init__(self,path,reranker="lexical",device="cpu"):
        self.chunks=read_jsonl(path/"chunks.jsonl"); meta=load(path/"index.json")
        if sha((path/"chunks.jsonl").read_bytes())!=meta["chunks_sha256"] or sha((path/"vectors.npy").read_bytes())!=meta["vectors_sha256"]:
            raise ValueError("Index/chunk mismatch: rebuild index")
        self.vectors=np.load(path/"vectors.npy",allow_pickle=False)
        if self.vectors.shape!=(len(self.chunks),meta["dim"]): raise ValueError("Bad vector shape")
        self.meta=meta; self.embed=Embedder(meta["embedding"],device)
        self.reranker=reranker; self.cross=None; self.device=device
        if reranker not in {"lexical","bge"}: raise ValueError("Unknown reranker")
    def search(self,query,tickers,years,mode="reranked",section=None,k=4):
        if mode not in {"dense","sparse","hybrid","reranked","agentic"}: raise ValueError("Invalid retrieval mode")
        ids=[i for i,c in enumerate(self.chunks) if c["ticker"] in tickers and c["fiscal_year"] in years and (section is None or c["section"]==section)]
        if not ids: return []
        docs=[self.chunks[i]["search_text"] for i in ids]
        qvec=self.embed.encode([query],query=True)[0]
        # FAISS IndexFlatIP scoped to allowed rows; exact NumPy fallback.
        if faiss_enabled():
            try:
                import faiss
                idx=faiss.IndexFlatIP(len(qvec)); idx.add(np.ascontiguousarray(self.vectors[ids]))
                scores,order=idx.search(np.asarray([qvec],dtype=np.float32),min(20,len(ids)))
                dense=[(ids[int(i)],float(s)) for i,s in zip(order[0],scores[0]) if i>=0]
                dense=sorted(dense,key=lambda p:(-p[1],p[0]))
            except ImportError:
                dense=ranked(self.vectors[ids]@qvec,ids,20)
        else:
            dense=ranked(self.vectors[ids]@qvec,ids,20)
        sparse=ranked(bm25(query,docs),ids,20)
        sparse=[p for p in sparse if p[1]>0]
        order={"dense":dense,"sparse":sparse}.get(mode)
        focus_scores=None
        if mode=="agentic" and self.reranker=="lexical":
            scope=tuple({str(self.chunks[i].get(field,"")) for i in ids for field in ("ticker","company")})
            focus_scores=focused_lexical_scores(query,[self.chunks[i]["text"] for i in ids],scope)
        if focus_scores is not None and any(score>0 for score in focus_scores):
            # Three bounded candidate lists. Keep their full union before
            # reranking so a focused lexical candidate cannot disappear at
            # the earlier RRF truncation step.
            topic_sparse=[p for p in ranked(focus_scores,ids,20) if p[1]>0]
            combined=rrf([dense,sparse,topic_sparse])
            topic_by_id=dict(zip(ids,focus_scores))
            max_topic=max(focus_scores)
            max_rrf=max(score for _,score in combined)
            order=sorted([(i,0.8*topic_by_id[i]/max_topic+0.2*score/max_rrf)
                          for i,score in combined],key=lambda p:(-p[1],p[0]))
        else:
            focus_scores=None
            if order is None: order=rrf([dense,sparse])[:24]
        query_terms=set(tokens(query))-STOP
        if mode in {"reranked","agentic"}:
            if self.reranker=="bge":
                if self.cross is None:
                    from sentence_transformers import CrossEncoder
                    self.cross=CrossEncoder(RERANK,device=self.device,revision=os.getenv("FINSIGHT_RERANK_REVISION") or None)
                scores=self.cross.predict([(query,self.chunks[i]["search_text"]) for i,_ in order],batch_size=8,show_progress_bar=False)
                order=ranked(np.asarray(scores).reshape(-1),[i for i,_ in order],24)
            elif focus_scores is None:
                # Explicitly labelled deterministic fallback; not a learned reranker.
                order=sorted([(i, len(query_terms&set(tokens(self.chunks[i]["text"])))/max(1,len(query_terms))+0.01*s)
                              for i,s in order],key=lambda p:(-p[1],p[0]))
        result=[]
        for i,score in order[:k]:
            c=self.chunks[i]
            result.append({"id":c["chunk_id"],"kind":c["modality"],"ticker":c["ticker"],"fiscal_year":c["fiscal_year"],
                           "doc_id":c["doc_id"],"source_url":c["source_url"],"locator":f'{c["section_title"]}; {c["locator"]}',
                           "section":c["section"],"text":c["text"],"score":float(score),
                           "term_hits":len(query_terms & set(tokens(c["text"])))})
        return result
