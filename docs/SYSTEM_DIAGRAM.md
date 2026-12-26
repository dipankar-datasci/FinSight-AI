# System Architecture Diagram

This document provides the end-to-end visual topology of **FinSight AI**, illustrating the separation between the offline SEC EDGAR data preparation plane, the bounded LangGraph query execution plane, the FastAPI serving layer, and the React financial intelligence workbench.

---

## 1. End-to-End System Topology

```mermaid
flowchart TB
    subgraph Offline["Data Preparation Plane (Offline / CLI)"]
        EDGAR["SEC EDGAR Submissions & XBRL CompanyFacts API"]
        Ingest["ingest.py (Rate-limited Downloader)"]
        Parse["parse.py (10-K Section Parser: Item 1A & Item 7)"]
        FactsNorm["facts.py (XBRL Mapper + Reviewed Derivations)"]
        Chunker["retrieval.py (550-word Chunker, 100-word Overlap)"]
        Embedder["BAAI/bge-small-en-v1.5 or Hash Embedder (384-d)"]
    end

    subgraph Storage["Snapshot Storage (data/<snapshot>/)"]
        Manifest["manifest.json (Issuers, Filings, URLs)"]
        SQLite[("facts.sqlite (Normalized XBRL Metrics)")]
        Vectors["vectors.npy & chunks.jsonl & index.json"]
        FAISS["index.faiss (Optional Exact IP Index)"]
    end

    subgraph QueryPlane["Online Agentic Query Plane (src/finsight/)"]
        API["FastAPI (api.py): /health, /universe, /analytics, /query, /evaluations"]
        Engine["LangGraph Workflow Engine (agent.py)"]
        Router["Unified Hybrid Query Router (query_understanding.py)"]
        Retriever["Hybrid Retriever (Dense + Cached BM25 + RRF + Lexical/BGE Reranker)"]
        FactTool["Deterministic Calculator (facts.py + Python Decimal)"]
        Verifier["Evidence Grounding & Quote Verifier (evidence.py)"]
        LLM["Local Ollama (qwen2.5:3b) or HuggingFace / Rules Fallback"]
    end

    subgraph Client["Presentation Plane (frontend/src/)"]
        React["React 19 + Vite Single-Page App"]
        Tabs["5 Workspaces: Overview | AI Assistant | Analytics | Sources | Evaluation"]
    end

    EDGAR --> Ingest
    Ingest --> Parse
    Ingest --> FactsNorm
    Parse --> Chunker
    Chunker --> Embedder
    Ingest --> Manifest
    FactsNorm --> SQLite
    Embedder --> Vectors
    Embedder --> FAISS

    React --> Tabs
    Tabs -->|"HTTP / JSON"| API
    API --> FactTool
    API --> Engine
    Engine --> Router
    Router --> LLM
    Router --> Embedder
    Engine --> FactTool
    Engine --> Retriever
    FactTool --> SQLite
    Retriever --> Vectors
    Retriever --> FAISS
    Engine --> LLM
    Engine --> Verifier
```

---

## 2. Component Responsibility Matrix

| Layer | Module | Core Responsibility | Deterministic vs Probabilistic |
|---|---|---|---|
| **Ingestion** | `src/finsight/ingest.py` | Downloads SEC EDGAR Form 10-K HTML and CompanyFacts XBRL JSON with required User-Agent header | Deterministic |
| **Parsing** | `src/finsight/parse.py` | Extracts Item 1A (Risk Factors) and Item 7 (MD&A) sections with table-aware heading recovery | Deterministic |
| **Structured Store** | `src/finsight/facts.py` | Normalizes 9 base USD facts + 5 Decimal ratios into SQLite; supports reviewed derivations | Deterministic |
| **Retrieval** | `src/finsight/retrieval.py` | Encodes 384-d vectors, caches BM25 IDF/counters, fuses via RRF, and reranks passages | Hybrid (Dense + Sparse) |
| **Query Routing** | `src/finsight/query_understanding.py` | Validates scope, enforces period/unit/domain boundaries, maps metrics via catalog + BGE + schema LLM | Guarded Hybrid |
| **Orchestration** | `src/finsight/agent.py` | Executes bounded LangGraph state machine (`validate -> plan -> execute -> assess -> compose -> verify -> finalize`) | Deterministic State Machine |
| **Verification** | `src/finsight/evidence.py` | Enforces exact verbatim substring matching for extracted quotes and lineage checks for table cells | Deterministic |
| **LLM Interface** | `src/finsight/models.py` | Calls local Ollama `/api/chat` (`qwen2.5:3b`) with Pydantic JSON schemas or CPU fallback backends | Bounded Probabilistic |
| **API & UI** | `src/finsight/api.py`, `frontend/` | Exposes REST endpoints, serves compiled React bundle, enforces single-flight concurrency lock | Deterministic |

---

## 3. Technology Stack

| Category | Technology | Role in FinSight AI |
|---|---|---|
| **Language & Runtime** | Python 3.12 | Core backend, RAG pipeline, and CLI |
| **Workflow Engine** | LangGraph 1.3+ | Bounded cyclic graph with retry/repair caps (`recursion_limit=30`) |
| **API Framework** | FastAPI + Pydantic v2 | Request validation, structured LLM schema constraints, OpenAPI endpoints |
| **Structured Data** | SQLite + `decimal.Decimal` | Normalized XBRL storage and exact financial ratio arithmetic |
| **Dense Embeddings** | `BAAI/bge-small-en-v1.5` (384-d) | Semantic vector search and metric concept shortlisting on CPU |
| **Vector Search** | NumPy exact IP / optional `faiss-cpu` | Portable CPU cosine search over normalized 384-d vectors |
| **Sparse Retrieval** | Cached in-memory BM25 | Exact lexical matching for SEC filing terminology and numeric phrases |
| **Local LLM** | Ollama (`qwen2.5:3b`) | Schema-constrained disambiguation, domain classification, and quote selection |
| **Frontend** | React 19 + Vite 7 + Custom SVG | Interactive 5-tab financial dashboard with zero heavy chart-library overhead |
| **Testing & Packaging** | `pytest` + Docker + Compose | 137 automated tests and reproducible CPU container builds |
