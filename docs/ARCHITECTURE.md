# Architecture and design decisions

FinSight AI separates numerical research, unstructured disclosure retrieval, and private application state. The target is a single-worker, CPU-compatible research workbench, rather than an autonomous trading or general-purpose finance agent.

## Runtime topology

```mermaid
flowchart TB
    UI["React / Vite workbench"] --> API["FastAPI + request guard"]
    API --> AUTH["Session auth, CSRF and owner checks"]
    AUTH --> DB[("Application SQLite")]
    API --> CONV["Conversation context adapter"]
    CONV --> ENG["LangGraph research engine"]
    API --> ENG
    API --> SCREEN["Screening and memo services"]
    SCREEN --> ENG
    SCREEN --> FACT
    SCREEN --> DB
    CONV --> DB
    ENG --> ROUTER["Scope / intent / metric router"]
    ROUTER -. optional .-> MODEL["Ollama or HF"]
    ENG --> FACT["FactStore + Decimal"]
    FACT --> SQL[("Read-only snapshot facts.sqlite")]
    ENG --> RET["Scoped hybrid retrieval"]
    RET --> INDEX[("chunks.jsonl / vectors.npy")]
    RET --> V["Evidence verifier"]
    FACT --> V
    ENG --> V
    API --> RAW["Cached filing context / manifest"]
    V --> API
```

## Responsibility by module

| Component | Files | Responsibility |
|---|---|---|
| Ingestion and parsing | `ingest.py`, `parse.py`, `validate.py` | Download approved SEC inputs, parse filings, build chunks, check snapshot structure and integrity |
| Structured research | `facts.py` | Canonical facts, reviewed derivations, read-only queries, ratio calculations |
| Query routing | `query_understanding.py`, `schemas.py` | Scope, intent, metric aliases, supported operations and structured plans |
| Retrieval and models | `retrieval.py`, `models.py` | Dense and sparse retrieval, reciprocal rank fusion, lexical or neural reranking; rules/Ollama/HF backends |
| Orchestration | `agent.py`, `evidence.py`, `conversations.py` | Bounded execution, source selection/verification, follow-up scope |
| API and security | `api.py`, `auth.py`, `request_guard.py` | HTTP endpoints, authentication, CSRF, request/resource bounds, report discovery |
| Workspace | `app_store.py`, `memos.py`, `screening.py` | Owner-scoped state, verified memo items, threshold screens and disclosure review |
| Evaluation | `evaluation.py`, `routing_eval.py`, `financebench.py` | Answer/retrieval evaluation, separate routing metrics, optional external PDF retrieval experiments |

## Bounded workflow

```mermaid
flowchart TD
    A[Validate scope] --> B{Valid request?}
    B -->|No| S[Stop with reason]
    B -->|Yes| C[Plan intent and metrics]
    C --> D{Supported and clear?}
    D -->|No| S
    D -->|Yes| E[Execute structured and/or narrative tools]
    E --> F{Missing narrative groups?}
    F -->|Retry budget available| G[Rewrite query]
    G --> E
    F -->|Otherwise| H[Compose answer]
    H --> I[Verify evidence and scope]
    I -->|Repair needed, budget available| J[Repair excerpts]
    J --> I
    I -->|Finish| K[Finalize verified output or abstain]
```

The graph supports numeric, narrative, mixed and risk-comparison requests. Agentic narrative retrieval permits up to two rewrites, followed by at most one repair. A failed verification does not authorize unsupported answer content. Single-filing mode applies document scope to retrieval and verification. The conversational adapter carries bounded scope and resolves follow-ups without rewriting unsupported requests into supported ones.

The semantic router combines deterministic guards/metric mapping with optional model-assisted classification for uncertain cases. In rules mode it can answer supported paraphrases but may ask for clarification. The model is not an unrestricted SQL or Python executor; tool outputs supply financial values.

## Retrieval, calculation and verification

- The real index uses normalized 384-dimensional BGE vectors. The synthetic fixture uses 1024-dimensional feature hashing, not learned semantic embeddings.
- Dense exact inner-product search (NumPy; optional FAISS) and cached BM25 provide complementary signals. Reciprocal rank fusion combines candidates; lexical reranking is the default, with an optional BGE cross-encoder.
- Scope restricts eligible issuer/year and, when requested, document IDs. Narrative selection considers query relationships and relevant excerpts.
- Canonical values come from stored annual observations and documented reviewed derivations. `Decimal` ratios carry operand evidence IDs, formulas and period information.
- Verified citation IDs and supported source excerpts constrain output. Retrieved filing text is treated as evidence, not executable instructions. These checks do not guarantee semantic completeness or eliminate all prompt-injection risks.

## Storage and isolation

| Store | Access | Contents |
|---|---|---|
| `data/<snapshot>/` | Read during serving; built offline | Manifest, raw filings, chunks, vector index and normalized facts |
| `app_data/finsight.sqlite` | Writable, private | Users, hashed session tokens, conversations, messages, watchlists, memos, query/screening provenance caches |
| `reports/`, `docs/evaluation_artifacts/` | Read for the evaluation screen | Run metrics, configuration, failures and selected benchmark labels |

Memo attachment resolves server-owned query/screening IDs or recomputes analytics. It does not trust arbitrary client-provided numbers or citations. Dataset kind, snapshot identity and scope are retained in exports and memo items.

## Why this design?

| Alternative | Decision |
|---|---|
| LLM-generated financial values or free-form SQL | Use explicit fact/ratio tools instead, so calculations and source linkage can be tested. |
| Retrieval-only QA | Keep dense/sparse/hybrid retrieval as baselines and subsystems; use the graph for numerical tools, scoped evidence and abstention. |
| LLM-first routing | Prefer deterministic domain and operation guards; optional model fallback is bounded. Earlier experiments showed routing ambiguity and CPU latency with small local models. |
| Heavy reranker or unrestricted multi-agent orchestration | Prefer lightweight lexical reranking and a bounded graph for this limited corpus. No claim that multi-agent or graph-based systems were exhaustively benchmarked. |
| One mutable database | Separate offline financial artifacts from user workspaces, simplifying provenance and privacy. |
| Multiple analysis workers | Use a single-flight analysis lock and bounded HTTP requests for the portfolio runtime. This limits concurrency and is not a substitute for production load testing. |

Measured outcomes and failures are in [Evaluation](EVALUATION.md). See [API and security](API_ARCHITECTURE.md), [data pipeline](DATA_PIPELINE.md) and [deployment](SETUP_AND_DEPLOYMENT.md).
