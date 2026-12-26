# Low-Level Architecture

This document details internal modules, LangGraph state transitions, and the dual SQLite database schemas (`facts.sqlite` vs `app_data/finsight.sqlite`).

---

## 1. Module Inventory (`src/finsight/`)

| File | Primary Symbols | Purpose |
|---|---|---|
| `common.py` | `root()`, `load()`, `dump()`, `checked_snapshot()`, `append_jsonl()` | Environment loading, snapshot validation, JSON/JSONL helpers |
| `schemas.py` | `Query`, `FilingQuery`, `WatchlistCreate`, `MemoCreate`, `MemoUpdate`, `MemoAttachItem`, `NumericScreenRequest`, `DisclosureScreenRequest` | Strict Pydantic v2 validation (`extra="forbid"`) |
| `ingest.py` / `parse.py` | `ingest()`, `parse_snapshot()` | SEC EDGAR acquisition and HTML Item 1A / Item 7 extraction |
| `facts.py` | `FactStore`, `compare()`, `normalize_snapshot()`, `ALL_METRICS` | Read-only SQLite XBRL storage and `Decimal` calculations |
| `retrieval.py` | `Retriever`, `Embedder`, `build_index()` | Chunking, BGE/hash encoding, cached BM25, RRF, `doc_id` scoping |
| `query_understanding.py` | `route()`, `SemanticMapper`, `DomainCheck`, `scope_issue()` | Unified Hybrid Router and boundary enforcement |
| `evidence.py` | `relevant()`, `rank_candidates()`, `merge_model_quotes()` | Exact substring verification and fallback selection |
| `models.py` | `get_backend()`, `OllamaBackend`, `HFBackend`, `RuleBackend` | Schema-constrained Ollama `/api/chat` and CPU fallbacks |
| `agent.py` | `Engine`, `State`, `scope_for()` | Bounded LangGraph orchestrator + `query_filing()` wrapper |
| `app_store.py` | `AppStore` | Separate writable SQLite persistence for watchlists, memos & provenance cache |
| `memos.py` | `validate_memo_scope()`, `build_analytics_payload()`, `build_verified_query_payload()`, `render_memo_markdown()` | Server-verified memo attachment & UTF-8 Markdown renderer |
| `screening.py` | `load_risk_rules()`, `screen_numeric()`, `screen_disclosure()` | Allowlisted deterministic boundary rules & sequential disclosure drill-down |
| `api.py` | `create_app()`, `_discover_reports()`, `evidence_context()` | FastAPI REST service, single-flight lock, filing context HTML lookup |
| `evaluation.py` / `routing_eval.py` | `evaluate()`, `evaluate_routing()` | Answer/retrieval & routing evaluation harnesses |

---

## 2. LangGraph State Machine (`agent.py`)

```mermaid
stateDiagram-v2
    [*] --> validate
    validate --> stop: "Scope missing / outside snapshot / doc_id conflict"
    validate --> plan: "Valid tickers, fiscal years & optional doc_id"
    plan --> stop: "Clarification needed / outside domain / single-filing growth"
    plan --> execute: "Ready Plan (numeric | narrative | mixed | risk_delta)"
    execute --> assess: "SQLite facts + Hybrid chunks (filtered by doc_id if locked)"
    assess --> rewrite: "Low narrative coverage & retries < 2"
    rewrite --> execute: "Expanded narrative query"
    assess --> compose: "Sufficient evidence or retry cap reached"
    compose --> verify: "Facts formatted + LLM/fallback quotes selected"
    verify --> repair: "Invalid quote/doc_id/lineage & repaired < 1"
    repair --> verify: "Fallback deterministic quotes"
    verify --> finalize: "All quotes verbatim & doc_id/lineage verified"
    stop --> [*]
    finalize --> [*]
```

---

## 3. Dual SQLite Storage Architecture

FinSight isolates **immutable financial snapshots** (`data/<snapshot>/facts.sqlite`, opened read-only with `PRAGMA query_only=ON`) from **application persistence** (`app_data/finsight.sqlite`).

```mermaid
erDiagram
    MEMOS ||--o{ MEMO_ITEMS : contains
    MEMOS {
        TEXT id PK
        TEXT title
        TEXT template
        TEXT snapshot_id
        TEXT snapshot_fingerprint
        TEXT dataset_kind
        TEXT scope_json
        TEXT notes
        TEXT tags_json
        TEXT created_at
        TEXT updated_at
        INTEGER schema_version
    }
    MEMO_ITEMS {
        TEXT id PK
        TEXT memo_id FK
        TEXT item_type
        TEXT source_request_id
        TEXT payload_json
        TEXT created_at
    }
    WATCHLISTS {
        TEXT id PK
        TEXT name
        TEXT tickers_json
        TEXT years_json
        TEXT snapshot_id
        TEXT updated_at
    }
    QUERY_CACHE {
        TEXT request_id PK
        TEXT snapshot_id
        TEXT snapshot_fingerprint
        TEXT dataset_kind
        TEXT payload_json
        TEXT created_at
    }
    SCREENING_CACHE {
        TEXT screening_id PK
        TEXT snapshot_id
        TEXT snapshot_fingerprint
        TEXT dataset_kind
        TEXT payload_json
        TEXT created_at
    }
```
