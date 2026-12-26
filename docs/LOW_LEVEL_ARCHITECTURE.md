# Low-Level Architecture

This document details the internal module layout, LangGraph state schema, SQLite storage layout, retrieval cache design, and verification invariants inside `src/finsight/`.

---

## 1. Module Inventory (`src/finsight/`)

| File | Primary Symbols | Purpose |
|---|---|---|
| `common.py` | `root()`, `load()`, `dump()`, `checked_snapshot()`, `append_jsonl()` | Environment loading (`.env`), snapshot validation, atomic JSON/JSONL I/O |
| `schemas.py` | `Query`, `Plan`, `QuoteSelection`, `Quote` | Pydantic v2 validation models (`extra="forbid"`, strict literal types) |
| `ingest.py` | `ingest()` | Rate-limited SEC EDGAR submissions & CompanyFacts XBRL collector |
| `parse.py` | `parse_snapshot()`, `parse_html_sections()` | HTML cleaner, table heading recovery, Item 1A / Item 7 extractor |
| `facts.py` | `FactStore`, `compare()`, `normalize_snapshot()`, `ALL_METRICS` | SQLite XBRL storage, alias mapping, reviewed derivations, `Decimal` math |
| `retrieval.py` | `Retriever`, `Embedder`, `build_index()`, `bm25()`, `rerank()` | Chunking, BGE/hash encoding, cached BM25 search, RRF fusion, reranking |
| `query_understanding.py` | `route()`, `SemanticMapper`, `DomainCheck`, `scope_issue()` | Guarded hybrid router combining regex boundaries, BGE shortlisting, and LLM checks |
| `evidence.py` | `relevant()`, `rank_candidates()`, `merge_model_quotes()`, `fallback_quotes()` | Exact substring verification and company/year quote curation |
| `models.py` | `get_backend()`, `OllamaBackend`, `HFBackend`, `RuleBackend` | Model abstraction with schema-constrained Ollama JSON generation |
| `agent.py` | `Engine`, `State`, `scope_for()` | Bounded LangGraph orchestrator tying validation, planning, retrieval, and repair |
| `api.py` | `create_app()`, `_discover_reports()` | FastAPI app with CORS, single-flight lock, analytics, and report discovery |
| `evaluation.py` | `evaluate()`, `create_cases()` | Multi-mode evaluation runner with leakage checks and family breakdowns |
| `routing_eval.py` | `evaluate_routing()` | Dedicated routing/generalization benchmark harness |
| `financebench.py` | `prepare()`, `run()` | External FinanceBench retrieval evaluation adapter |
| `validate.py` | `validate()` | Snapshot integrity, SHA-256 verification, and sanity checks |
| `cli.py` | `main()` | Single CLI entrypoint (`python -m finsight <command>`) |

---

## 2. LangGraph State Machine (`agent.py`)

The `Engine` compiles a bounded LangGraph `StateGraph(State)` invoked with `recursion_limit=30`:

```mermaid
stateDiagram-v2
    [*] --> validate
    validate --> stop: "Scope missing / outside snapshot / unsupported forecast"
    validate --> plan: "Valid tickers & fiscal years"
    plan --> stop: "Clarification needed / outside domain / invalid metrics"
    plan --> execute: "Ready Plan (numeric | narrative | mixed | risk_delta)"
    execute --> assess: "SQLite facts + Hybrid chunks collected"
    assess --> rewrite: "Low narrative coverage & retries < 1"
    rewrite --> execute: "Expanded narrative query"
    assess --> compose: "Sufficient evidence or retry cap reached"
    compose --> verify: "Facts formatted + LLM/fallback quotes selected"
    verify --> repair: "Invalid quote/lineage & repaired < 1"
    repair --> verify: "Fallback deterministic quotes"
    verify --> finalize: "All quotes verbatim & lineage verified"
    stop --> [*]
    finalize --> [*]
```

### Key `State` Fields

- `request_id`: unique hex trace identifier per request.
- `tickers` & `years`: validated intersection of explicit query mentions and UI/API selection.
- `plan`: `{intent, metrics, narrative_query, reason}`.
- `evidence`: `dict[str, dict]` keyed by chunk ID or `fact:<id>` / `calc:<id>`.
- `table` & `calculations`: exact formatted rows and `Decimal` formula records.
- `quotes`: verbatim verified substrings (`quote.casefold()` or exact substring in normalized `evidence[id]["text"]`).
- `retries` (max `1`) and `repaired` (max `1`): hard loop bounds preventing runaway CPU usage.

---

## 3. Structured Database Schema (`facts.sqlite`)

```mermaid
erDiagram
    FACTS {
        TEXT id PK
        TEXT doc_id
        TEXT ticker
        INTEGER fiscal_year
        TEXT metric
        REAL value
        TEXT unit
        TEXT period_end
        TEXT tag
        TEXT taxonomy
        TEXT source
        TEXT provenance
    }
```

- **14 Approved Metrics (`ALL_METRICS`)**:
  - **9 Base XBRL Metrics**: `revenue`, `operating_income`, `net_income`, `assets`, `current_assets`, `current_liabilities`, `total_liabilities`, `operating_cash_flow`, `cash_and_equivalents`.
  - **5 Derived Ratios** (computed dynamically in Python `Decimal` by `compare()`): `revenue_growth_pct`, `operating_margin_pct`, `net_margin_pct`, `current_ratio`, `operating_cash_flow_margin_pct`.

---

## 4. Retrieval Optimization & Caching (`retrieval.py`)

In earlier versions, every BM25 search re-tokenized all `11,568` chunks in `sec_five_fy22_24` on every call. `Retriever._ensure_lexical_cache()` now lazily precomputes and caches:
- `_search_tokens`: normalized lowercase tokens per chunk.
- `_search_counters`: `Counter` objects per chunk.
- `_search_lengths`: document token lengths and average document length (`_avgdl`).
- `_search_doc_indices`: inverted lookup by `(ticker, fiscal_year)` and `section` (`Item 1A` vs `Item 7`).

This eliminates repeated per-query regex tokenization while maintaining backward compatibility for test doubles instantiated via `Retriever.__new__()`.
