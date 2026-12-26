# Architectural Design Decisions & Trade-Offs

This document records the concrete engineering decisions made in FinSight AI, grounded in measured local benchmarks rather than hype.

---

## 1. Unified Hybrid Router vs LLM-First General Router

- **Context**: An earlier `general_routing.py` experiment tried replacing pattern/BGE routing with a single schema-constrained `qwen2.5:3b` call producing a 22-operation structured plan for every input.
- **Measured Evidence**: On `generalization_v1.jsonl` (`n=20`), LLM-first `general` scored `50.0%` routing success at `19,278.9 ms` median latency. Meanwhile, consolidating `semantic` with deterministic domain/period/unit boundaries, compound-phrase clause splitting, ratio composition rules, BGE shortlisting, and LLM `DomainCheck` / `MetricProposal` fallback achieved **`100.0%` routing success (`0` unsafe ready) at `6.42 ms` median latency**.
- **Decision**: Removed `general_routing.py` (`legacy` kept only for historical benchmark reproduction) and promoted the Unified Hybrid Router (`semantic`) as default.

---

## 2. Deterministic SQLite + `Decimal` Arithmetic vs LLM Math

- **Context**: Financial ratios (`operating_margin_pct`, `net_margin_pct`, `current_ratio`, `revenue_growth_pct`, `operating_cash_flow_margin_pct`) and USD figures require exact reproducibility.
- **Decision**: The LLM is **never** allowed to output or compute numbers. All numeric outputs come from `FactStore` (`facts.sqlite`) and `facts.compare()` using Python `decimal.Decimal` with explicit numerator/denominator calculation IDs (`calc:<id>`).
- **Trade-off**: Restricts quantitative calculations to the 14 audited `ALL_METRICS` concepts, trading open-ended metric invention for **100.0% numeric accuracy** across every evaluated benchmark.

---

## 3. Hybrid Dense + Cached BM25 + Lexical Rerank vs Heavy Cross-Encoders / GraphRAG

- **Context**: Target runtime is an 8 GB RAM CPU laptop without GPU acceleration.
- **Decision**:
  - Precompute `BAAI/bge-small-en-v1.5` (384-d) vectors offline (`vectors.npy`), compatible with NumPy exact inner product or optional `faiss-cpu`.
  - Precompute and cache tokenized BM25 counters inside `Retriever._ensure_lexical_cache()`.
  - Fuse with Reciprocal Rank Fusion (`RRF`) and rerank with lightweight lexical overlap by default (optional BGE cross-encoder supported via `FINSIGHT_RERANKER=bge`).
- **Trade-off**: Avoids GraphRAG entity-extraction overhead and heavy cross-encoder CPU latency (~30s/query seen in `sec_dev_retrieval_bge`) while achieving `100%` passage recall on the 5-company benchmark (`sec_five_benchmark_qwen_v2`).

---

## 4. Verbatim Quote Proof Gate (`evidence.py`)

- **Context**: Small local LLMs (`qwen2.5:3b`) can paraphrase or extrapolate beyond what an SEC filing states.
- **Decision**: `Engine.verify()` checks every LLM-selected quote against the retrieved evidence text verbatim (`normalized substring match`). Invalid quotes trigger a single bounded `repair()` pass that inserts deterministically ranked `fallback_quotes()`.
- **Trade-off**: Occasional conservative rejection when the LLM alters punctuation, guaranteeing **`100.0%` citation ID validity** and zero fabricated citations.

---

## 5. Single-Flight API Lock & Pure-SVG Frontend Charts

- **Decision**: `api.py` enforces a non-blocking `threading.Lock()` on `POST /api/v1/query` (`HTTP 429` if busy) to protect CPU/RAM when Ollama runs locally, and the React 19 UI implements custom responsive SVG trend and peer comparison charts with zero external charting dependencies.
