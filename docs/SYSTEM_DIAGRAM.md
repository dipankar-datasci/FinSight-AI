# System Architecture Diagram

This document presents the end-to-end visual topology of **FinSight AI**, illustrating the separation between immutable SEC EDGAR snapshots, the bounded Agentic RAG engine, the deterministic risk screener, and the persistent application SQLite store (`app_data/finsight.sqlite`).

---

## 1. End-to-End System Topology

```mermaid
flowchart TB
    subgraph Offline["Data Preparation Plane (CLI / Offline)"]
        EDGAR["SEC EDGAR Submissions & XBRL CompanyFacts API"]
        Ingest["ingest.py & parse.py (10-K Section Parser: Item 1A & Item 7)"]
        FactsNorm["facts.py (XBRL Mapper + Reviewed Derivations)"]
        Embedder["retrieval.py (550-word Chunker + BGE-small-en-v1.5 / Hash)"]
    end

    subgraph Snapshots["Read-Only Snapshot Storage (data/<snapshot>/)"]
        Manifest["manifest.json + raw/*.html"]
        SQLite[("facts.sqlite (Read-Only XBRL Facts)")]
        Vectors["vectors.npy + chunks.jsonl + index.faiss"]
    end

    subgraph QueryAndProduct["Online Backend (src/finsight/)"]
        API["FastAPI (api.py): Auth, Conversations, Filings, Analytics, Watchlists, Memos, Screening"]
        Auth["Auth & Session Service (auth.py: Argon2id + HttpOnly Cookies + CSRF)"]
        Conv["Conversational Adapter (conversations.py: Bounded Context + Follow-Up Resolver)"]
        Engine["Bounded LangGraph Engine (agent.py)"]
        Router["Unified Hybrid Query Router (query_understanding.py)"]
        Retriever["Hybrid Retriever (Dense IP + Cached BM25 + RRF)"]
        FactTool["Deterministic Calculator (facts.py + Python Decimal)"]
        Verifier["Verbatim Quote & Lineage Gate (evidence.py)"]
        Screener["Financial Risk Screener (screening.py + configs/risk_checks.json)"]
        Memos["Memo & Report Service (memos.py)"]
        AppStore["Owner-Isolated App Repository (app_store.py)"]
        LLM["Ollama (qwen2.5:3b) or HF / Rules Fallback"]
    end

    subgraph AppStorage["Writable App Storage (app_data/finsight.sqlite)"]
        AppDB[("users | sessions | conversations | messages | watchlists | memos | memo_items | caches")]
    end

    subgraph Client["Presentation Plane (frontend/src/)"]
        React["React 19 + Vite Workbench (Login, Dark/Light Theme, 7 Screens + Print PDF CSS)"]
    end

    EDGAR --> Ingest --> Embedder
    EDGAR --> FactsNorm
    Ingest --> Manifest
    FactsNorm --> SQLite
    Embedder --> Vectors

    React -->|"Cookie + X-CSRF-Token"| API
    API --> Auth
    Auth --> AppStore
    API --> Conv
    Conv --> Engine
    Conv --> AppStore
    API --> Engine
    API --> FactTool
    API --> Screener
    API --> Memos
    API --> AppStore
    Screener --> FactTool
    Screener --> Engine
    Memos --> FactTool
    Memos --> AppStore
    AppStore --> AppDB

    Engine --> Router
    Router --> LLM
    Router --> Embedder
    Engine --> FactTool
    Engine --> Retriever
    FactTool --> SQLite
    Retriever --> Vectors
    Engine --> LLM
    Engine --> Verifier
    API -->|"View in Filing Context"| Manifest
```

---

## 2. Module Responsibility Matrix

| Layer | Module | Core Responsibility |
|---|---|---|
| **Ingestion & Parsing** | `ingest.py`, `parse.py` | SEC EDGAR downloader, table-aware HTML cleaner, Item 1A / Item 7 extractor |
| **Structured XBRL** | `facts.py` | Read-only SQLite XBRL store, reviewed derivations, Python `Decimal` ratio engine |
| **Retrieval** | `retrieval.py` | Dense 384-d IP search + cached BM25 RRF + lexical/BGE reranker + `doc_id` filtering |
| **Query Understanding** | `query_understanding.py` | Scope/period/unit guards, catalog aliases, ratio composition, BGE + LLM disambiguation |
| **Orchestration** | `agent.py`, `evidence.py`, `conversations.py` | Bounded LangGraph workflow, strict single-filing `query_filing()`, bounded chat adapter & verbatim proof gate |
| **Authentication & Security** | `auth.py` | Argon2id password hashing, opaque SHA-256 sessions, HttpOnly cookies, CSRF & origin validation, throttling |
| **Application Persistence** | `app_store.py` | Separate owner-isolated SQLite DB for users, sessions, chats, watchlists, memos & caches |
| **Product Workflows** | `memos.py`, `screening.py` | Verified research memo assembly + Markdown renderer; deterministic & disclosure screening |
| **API & UI** | `api.py`, `frontend/src/` | FastAPI endpoints, concurrency lock, in-app filing locator, 7-screen React 19 UI |
