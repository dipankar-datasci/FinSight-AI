# High-Level Architecture

FinSight AI is an **evidence-grounded historical corporate financial research system** engineered for reliability on commodity CPU hardware (8 GB RAM, no paid APIs). Rather than allowing an LLM to recall financial figures from pretraining weights or compute ratios in text, FinSight isolates **numerical truth** in SQLite + Python `Decimal` and **qualitative evidence** in verified verbatim Form 10-K excerpts.

---

## 1. Architectural Planes & Boundaries

```mermaid
flowchart LR
    subgraph Input["Untrusted External Input"]
        UserQ["User Natural Language Query"]
        Filings["SEC 10-K Text Chunks"]
    end

    subgraph Guardrails["Deterministic Boundary Layer"]
        Scope["Issuer & Fiscal Year Scope Validation"]
        Limits["Sub-Annual / Segment / Forecast Rejection"]
        Domain["Out-of-Domain Classifier"]
    end

    subgraph DualEngine["Dual Execution Paths"]
        SQL["Structured Path: SQLite XBRL + Decimal Ratios"]
        RAG["Unstructured Path: Hybrid BGE + BM25 + Lexical Rerank"]
    end

    subgraph OutputGate["Verification & Response Assembly"]
        Lineage["Fact & Calculation ID Verification"]
        QuoteCheck["Verbatim Substring Proof Check"]
        Response["Structured JSON Response + Limitations"]
    end

    UserQ --> Scope --> Limits --> Domain
    Domain -->|"numeric / mixed"| SQL
    Domain -->|"narrative / risk_delta / mixed"| RAG
    Filings -.->|"treated as untrusted data"| RAG
    SQL --> Lineage --> Response
    RAG --> QuoteCheck --> Response
```

---

## 2. Architecture Alternatives Analysis

During engineering and auditing, multiple RAG and routing architectures were benchmarked under identical local hardware constraints (`qwen2.5:3b` on CPU):

| Architecture Alternative | Advantages | Disadvantages | Measured Evidence | Decision |
|---|---|---|---|---|
| **Naive Dense RAG** | Simple implementation | Fails multi-step comparisons, returns imprecise numbers, misses exact terms like Item 1A risks | 33.3% task success, 0.0% numeric accuracy (`sec_dev_retrieval_lexical`) | Rejected |
| **Hybrid RRF + Reranked RAG** | Improves passage recall and MRR on narrative queries | Still cannot execute deterministic financial calculations or abstain cleanly | 33.3% overall task success, 100% passage recall on narrative (`sec_dev_retrieval_lexical`) | Used as **retrieval subsystem** only |
| **Unconstrained LLM-First Routing (General V2)** | Handles broad phrasing in theory without explicit patterns | Small local models (`qwen2.5:3b`) confuse raw dollar metrics with ratios and suffer ~19s routing latency | 50.0% routing success, 19,279 ms median routing latency (`route_generalization_qwen_v2`) | Rejected |
| **Multi-Agent Framework / GraphRAG** | Expressive for complex cross-document entity graphs | High latency, token overhead, nondeterministic loops, excessive complexity for 10-K pairs | Unjustified cost/latency for CPU solo deployment | Rejected |
| **Unified Hybrid Agentic RAG (Selected)** | Fast deterministic guardrails (<10 ms common path), BGE + LLM fallback for unseen paraphrases, SQLite + Decimal arithmetic, LangGraph bounded verification | Requires curated metric allowlist (`14` metrics) and explicit snapshot scope | **90.0%** 5-company benchmark task success, **100%** numeric accuracy, **100%** (`20/20`) `generalization_v1` routing at **6.42 ms** median | **Selected Architecture** |

---

## 3. Supported Domain & Non-Goals

FinSight enforces strict domain honesty:

- **Supported Domain**: Historical corporate financial metrics (`9` XBRL base metrics and `5` derived ratios) and SEC Form 10-K qualitative disclosures (`Item 1A` Risk Factors, `Item 7` MD&A) for ingested snapshots (`sec_fy22_24`, `sec_five_fy22_24`, `demo`).
- **Explicit Non-Goals**:
  - Live stock quotes, intraday pricing, or market capitalization.
  - Forward-looking financial forecasts or buy/sell investment recommendations.
  - Sub-annual (quarterly Q1-Q4, monthly) or segment/product-line financial breakdowns (unless disclosed qualitatively in prose).
  - Unbounded SQL generation or arbitrary Python code execution by the LLM.
