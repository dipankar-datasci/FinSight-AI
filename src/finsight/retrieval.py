"""Exact scoped dense search + BM25 + RRF + optional neural cross-encoder."""
from __future__ import annotations

from collections import Counter
import hashlib
from math import log
import os
import numpy as np

from .common import dump, load, read_jsonl, sha, tokens
from .evidence import focused_lexical_scores, topic_words

BGE = "BAAI/bge-small-en-v1.5"
RERANK = "BAAI/bge-reranker-base"
STOP = set(
    "the a an to of for in is was are were did does do what how and or on at "
    "compare between from with which this company disclosed report fiscal year "
    "risks risk show tell me".split()
)


def faiss_enabled() -> bool:
    """Keep optional native acceleration opt-in; NumPy is exact and portable."""
    return os.getenv("FINSIGHT_USE_FAISS", "").strip().casefold() in {"1", "true", "yes"}


class Embedder:
    def __init__(self, kind: str, device: str = "cpu"):
        if kind not in {"hash", "bge"}:
            raise ValueError("Unknown embedding backend")
        self.kind = kind
        self.device = device
        self.model = None
        if kind == "bge":
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(
                BGE,
                device=device,
                revision=os.getenv("FINSIGHT_BGE_REVISION") or None,
            )

    def encode(self, texts: list[str], query: bool = False) -> np.ndarray:
        if self.model:
            if query:
                texts = ["Represent this sentence for searching relevant passages: " + t for t in texts]
            return np.asarray(
                self.model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )
        # Lightweight feature hashing, NOT a pretrained semantic embedding model.
        out = np.zeros((len(texts), 1024), dtype=np.float32)
        for i, text in enumerate(texts):
            ts = tokens(text)
            features = ts + [" ".join(ts[j : j + 2]) for j in range(len(ts) - 1)]
            for term, n in Counter(features).items():
                h = int.from_bytes(hashlib.blake2b(term.encode(), digest_size=8).digest(), "little")
                out[i, h % 1024] += (1 if h >> 63 else -1) * (1 + log(n))
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        out /= np.maximum(norms, 1e-12)
        return out


def build_index(path, kind: str = "hash", device: str = "cpu") -> dict:
    chunks = read_jsonl(path / "chunks.jsonl")
    if not chunks:
        raise ValueError("Empty chunk corpus")
    emb = Embedder(kind, device)
    vectors = emb.encode([r["search_text"] for r in chunks])
    np.save(path / "vectors.npy", vectors, allow_pickle=False)
    faiss_used = False
    if faiss_enabled():
        try:
            import faiss

            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            faiss.write_index(index, str(path / "index.faiss"))
            faiss_used = True
        except ImportError:
            pass
    meta = {
        "embedding": kind,
        "model": BGE if kind == "bge" else "hash-1024-v1",
        "revision": os.getenv("FINSIGHT_BGE_REVISION") or "default",
        "rows": len(chunks),
        "dim": vectors.shape[1],
        "chunks_sha256": sha((path / "chunks.jsonl").read_bytes()),
        "vectors_sha256": sha((path / "vectors.npy").read_bytes()),
        "faiss_exported": faiss_used,
    }
    dump(path / "index.json", meta)
    return meta


def bm25_from_counters(query: str, doc_counters: list[Counter], doc_lengths: list[int]) -> list[float]:
    q = set(tokens(query))
    n = len(doc_counters)
    if not n:
        return []
    avg = max(1.0, sum(doc_lengths) / n)
    df = Counter(t for d in doc_counters for t in d if t in q)
    out = []
    for d, length in zip(doc_counters, doc_lengths):
        score = 0.0
        for t in q:
            f = d[t]
            if f:
                idf = log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * length / avg))
        out.append(score)
    return out


def bm25(query: str, docs: list[str]) -> list[float]:
    counters = [Counter(tokens(t)) for t in docs]
    lengths = [sum(c.values()) for c in counters]
    return bm25_from_counters(query, counters, lengths)


def ranked(scores, ids, k: int):
    return sorted(zip(ids, scores), key=lambda r: (-float(r[1]), r[0]))[:k]


def rrf(lists, k: int = 60):
    scores = {}
    for entries in lists:
        for rank, (i, _) in enumerate(entries, 1):
            scores[i] = scores.get(i, 0) + 1 / (k + rank)
    return sorted(scores.items(), key=lambda r: (-r[1], r[0]))


class Retriever:
    def __init__(self, path, reranker: str = "lexical", device: str = "cpu"):
        self.chunks = read_jsonl(path / "chunks.jsonl")
        meta = load(path / "index.json")
        if (
            sha((path / "chunks.jsonl").read_bytes()) != meta["chunks_sha256"]
            or sha((path / "vectors.npy").read_bytes()) != meta["vectors_sha256"]
        ):
            raise ValueError("Index/chunk mismatch: rebuild index")
        self.vectors = np.load(path / "vectors.npy", allow_pickle=False)
        if self.vectors.shape != (len(self.chunks), meta["dim"]):
            raise ValueError("Bad vector shape")
        self.meta = meta
        self.embed = Embedder(meta["embedding"], device)
        self.reranker = reranker
        self.cross = None
        self.device = device
        if reranker not in {"lexical", "bge"}:
            raise ValueError("Unknown reranker")
        self._search_counters: list[Counter] | None = None
        self._search_lengths: list[int] | None = None
        self._text_tokens: list[set[str]] | None = None

    def _ensure_lexical_cache(self) -> None:
        if getattr(self, "_search_counters", None) is None:
            counters = [Counter(tokens(c["search_text"])) for c in self.chunks]
            self._search_counters = counters
            self._search_lengths = [sum(c.values()) for c in counters]
            self._text_tokens = [set(tokens(c["text"])) for c in self.chunks]

    def search(
        self,
        query: str,
        tickers: list[str],
        years: list[int],
        mode: str = "reranked",
        section: str | None = None,
        k: int = 4,
        doc_id: str | None = None,
    ):
        if mode not in {"dense", "sparse", "hybrid", "reranked", "agentic"}:
            raise ValueError("Invalid retrieval mode")
        ids = [
            i
            for i, c in enumerate(self.chunks)
            if c["ticker"] in tickers
            and c["fiscal_year"] in years
            and (section is None or c["section"] == section)
            and (doc_id is None or c.get("doc_id") == doc_id)
        ]
        if not ids:
            return []
        self._ensure_lexical_cache()
        qvec = self.embed.encode([query], query=True)[0]
        if faiss_enabled():
            try:
                import faiss

                idx = faiss.IndexFlatIP(len(qvec))
                idx.add(np.ascontiguousarray(self.vectors[ids]))
                scores, order = idx.search(np.asarray([qvec], dtype=np.float32), min(20, len(ids)))
                dense = [(ids[int(i)], float(s)) for i, s in zip(order[0], scores[0]) if i >= 0]
                dense = sorted(dense, key=lambda p: (-p[1], p[0]))
            except ImportError:
                dense = ranked(self.vectors[ids] @ qvec, ids, 20)
        else:
            dense = ranked(self.vectors[ids] @ qvec, ids, 20)

        sparse_scores = bm25_from_counters(
            query,
            [self._search_counters[i] for i in ids],
            [self._search_lengths[i] for i in ids],
        )
        sparse = [p for p in ranked(sparse_scores, ids, 20) if p[1] > 0]
        order = {"dense": dense, "sparse": sparse}.get(mode)
        focus_scores = None
        if mode == "agentic" and self.reranker == "lexical":
            scope = tuple({str(self.chunks[i].get(field, "")) for i in ids for field in ("ticker", "company")})
            focus_scores = focused_lexical_scores(query, [self.chunks[i]["text"] for i in ids], scope)
        if focus_scores is not None and any(score > 0 for score in focus_scores):
            topic_sparse = [p for p in ranked(focus_scores, ids, 20) if p[1] > 0]
            combined = rrf([dense, sparse, topic_sparse])
            topic_by_id = dict(zip(ids, focus_scores))
            max_topic = max(focus_scores)
            max_rrf = max(score for _, score in combined)
            order = sorted(
                [(i, 0.8 * topic_by_id[i] / max_topic + 0.2 * score / max_rrf) for i, score in combined],
                key=lambda p: (-p[1], p[0]),
            )
        else:
            focus_scores = None
            if order is None:
                order = rrf([dense, sparse])[:24]

        query_terms = set(tokens(query)) - STOP
        if mode in {"reranked", "agentic"}:
            if self.reranker == "bge":
                if self.cross is None:
                    from sentence_transformers import CrossEncoder

                    self.cross = CrossEncoder(
                        RERANK,
                        device=self.device,
                        revision=os.getenv("FINSIGHT_RERANK_REVISION") or None,
                    )
                scores = self.cross.predict(
                    [(query, self.chunks[i]["search_text"]) for i, _ in order],
                    batch_size=8,
                    show_progress_bar=False,
                )
                order = ranked(np.asarray(scores).reshape(-1), [i for i, _ in order], 24)
            elif focus_scores is None:
                order = sorted(
                    [
                        (
                            i,
                            len(query_terms & self._text_tokens[i]) / max(1, len(query_terms)) + 0.01 * s,
                        )
                        for i, s in order
                    ],
                    key=lambda p: (-p[1], p[0]),
                )

        result = []
        for i, score in order[:k]:
            c = self.chunks[i]
            result.append(
                {
                    "id": c["chunk_id"],
                    "kind": c["modality"],
                    "ticker": c["ticker"],
                    "fiscal_year": c["fiscal_year"],
                    "doc_id": c["doc_id"],
                    "source_url": c["source_url"],
                    "locator": f'{c["section_title"]}; {c["locator"]}',
                    "section": c["section"],
                    "text": c["text"],
                    "score": float(score),
                    "term_hits": len(query_terms & self._text_tokens[i]),
                }
            )
        return result
