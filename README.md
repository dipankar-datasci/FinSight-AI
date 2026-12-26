# FinSight AI

**Evidence-Grounded Corporate Financial Intelligence & Comparative SEC Form 10-K Research Workbench**

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Bounded_Agent-1C3C3C)
![React 19](https://img.shields.io/badge/React-19_%2B_Vite-61DAFB?logo=react&logoColor=black)
![Ollama](https://img.shields.io/badge/Local_LLM-Ollama_qwen2.5%3A3b-111827)
![Embeddings](https://img.shields.io/badge/Embeddings-BAAI%2Fbge--small--en--v1.5-2563EB)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

FinSight AI is a local-first, CPU-compatible **Hybrid Agentic RAG** application built to answer quantitative, qualitative, and mixed analytical questions over SEC Form 10-K annual reports and XBRL CompanyFacts. It pairs **deterministic SQLite + Python `Decimal` arithmetic** with **hybrid BGE + BM25 passage retrieval** and **verbatim quote verification** inside a bounded LangGraph workflow.

> **Scope Notice:** Historical SEC filings only (`FY2022–FY2024`). FinSight is a research & audit workbench — **not** a live stock price terminal, forecast engine, or investment adviser.

---

## Business Problem & Solution

Generic RAG chatbots fail financial analysis in two critical ways:
1. **Unreliable Math & Hallucinated Numbers:** LLMs frequently misread table columns, mix reporting units, or miscalculate financial ratios in prose.
2. **Unsafe Answering Outside Scope:** Standard vector search retrieves loosely related paragraphs for unsupported queries (quarterly revenue, segment figures, stock predictions, or out-of-domain trivia) instead of abstaining safely.

**FinSight AI solves both problems through strict architectural separation:**
- **Zero LLM-Generated Numbers:** All `14` supported financial metrics (`9` base USD XBRL facts + `5` derived ratios) are queried from normalized SQLite (`facts.sqlite`) and calculated in Python `decimal.Decimal` with full formula lineage.
- **Guarded Unified Hybrid Router (`6.4 ms` median):** Validates company/year scope, rejects sub-annual/segment/forecast requests deterministically, preserves compound accounting phrases, and applies `BAAI/bge-small-en-v1.5` shortlisting + schema-constrained Ollama (`qwen2.5:3b`) checks only for unfamiliar paraphrases or domain checks.
- **Verbatim Quote Verification:** Every qualitative claim extracted by the LLM is verified as an exact substring of its cited Form 10-K passage (`Item 1A` or `Item 7`), triggering a deterministic fallback repair if verification fails.

---

## Key Features

- **Real SEC EDGAR Data Coverage:** Pre-indexed 5-company corpus (`AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META`) spanning `15` Form 10-K filings (`11,568` text chunks, `135` verified XBRL facts including `3` audit-reviewed Amazon derived liabilities), plus a 3-company corpus (`sec_fy22_24`) and synthetic CI fixture (`demo`).
- **Hybrid Retrieval & Caching:** Dense 384-d `BAAI/bge-small-en-v1.5` vectors fused via Reciprocal Rank Fusion (`RRF`) with cached in-memory BM25 and lexical/BGE reranking.
- **Bounded LangGraph Orchestration:** Explicit `validate -> plan -> execute -> assess -> compose -> verify -> finalize` state machine with bounded retry/repair (`max 1` each, `recursion_limit=30`).
- **Interactive 5-Tab React 19 Workbench:**
  - **Overview & Coverage:** Snapshot KPIs, issuer-year filing matrix, metric allowlist, and one-click analytical scenarios.
  - **AI Financial Assistant:** Scope toggles, pipeline mode selector (`agentic`, `reranked`, `hybrid`, `dense`, `sparse`), conversation history, **System Transparency Strip**, calculation audit cards, risk-disclosure comparisons, and highlighted citations.
  - **Financial Analytics:** Live multi-company SVG trend charts, grouped comparison bar charts, financial matrix, calculation formulas, and CSV export powered by `GET /api/v1/analytics`.
  - **Evidence & Sources:** Full filing registry with SEC EDGAR links and live passage search.
  - **Evaluation & Benchmarks:** Interactive explorer of measured answer benchmarks and query-routing generalization suites directly from `reports/`.

---

## System Architecture

```mermaid
flowchart TB
    UI["React 19 Workbench (5 Tabs + SVG Charts)"] -->|"HTTP / JSON"| API["FastAPI Server (api.py)"]
    API -->|"GET /analytics"| Calc["FactStore + Decimal Ratio Engine (facts.py)"]
    API -->|"POST /query (Lock)"| Graph["Bounded LangGraph Engine (agent.py)"]

    Graph --> Router["Unified Hybrid Query Router (query_understanding.py)"]
    Router -->|"Fast Guards + Catalog"| Plan["Plan: numeric | narrative | mixed | risk_delta | clarify | unsupported"]
    Router -->|"Unfamiliar Paraphrase / Domain"| LocalLLM["Ollama (qwen2.5:3b) + BGE Agreement"]

    Plan -->|"numeric / mixed"| Calc
    Calc --> SQLite[("facts.sqlite (XBRL)")]

    Plan -->|"narrative / risk_delta / mixed"| Ret["Hybrid Retriever: Dense IP + Cached BM25 + RRF"]
    Ret --> Vec["vectors.npy + chunks.jsonl (384-d BGE)"]

    Ret --> Ver["Quote Extractor + Verbatim Substring Gate (evidence.py)"]
    LocalLLM --> Ver
    Calc --> Final["Structured Response + Citations + Lineage + Trace"]
    Ver --> Final
```

Detailed architectural diagrams and module specs live in [SYSTEM_DIAGRAM.md](docs/SYSTEM_DIAGRAM.md), [HIGH_LEVEL_ARCHITECTURE.md](docs/HIGH_LEVEL_ARCHITECTURE.md), [LOW_LEVEL_ARCHITECTURE.md](docs/LOW_LEVEL_ARCHITECTURE.md), and [PIPELINE_ARCHITECTURE.md](docs/PIPELINE_ARCHITECTURE.md).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend & Orchestration** | Python 3.12, FastAPI, Pydantic v2, LangGraph 1.3+ |
| **Structured Store & Math** | SQLite (`facts.sqlite`), Python `decimal.Decimal`, SEC XBRL CompanyFacts |
| **Retrieval & Embeddings** | `BAAI/bge-small-en-v1.5` (CPU/optional CUDA), NumPy exact IP / optional `faiss-cpu`, Cached BM25 + RRF |
| **Local LLM Inference** | Ollama (`qwen2.5:3b` Q4_K_M), optional HuggingFace `Qwen/Qwen2.5-7B-Instruct`, or deterministic `rules` mode |
| **Frontend** | React 19, Vite 7, custom responsive SVG charts (zero heavy chart dependencies) |
| **Testing & Packaging** | `pytest`, `fastapi.testclient`, Docker, Docker Compose, GitHub Actions |

---

## Repository Structure

```text
FinSight-AI/
├── src/finsight/
│   ├── agent.py                 # Bounded LangGraph StateGraph orchestrator
│   ├── api.py                   # FastAPI REST endpoints, concurrency lock, report discovery
│   ├── cli.py                   # Unified CLI (`python -m finsight <cmd>`)
│   ├── common.py                # Env loading, snapshot checks, atomic JSON/JSONL I/O
│   ├── demo.py                  # Synthetic 3-company CI/demo snapshot generator
│   ├── evaluation.py            # End-to-end answer & retrieval evaluation runner
│   ├── evidence.py              # Quote ranking & verbatim substring verification
│   ├── facts.py                 # SQLite XBRL normalizer, reviewed derivations & Decimal compare()
│   ├── financebench.py          # External FinanceBench retrieval evaluation adapter
│   ├── ingest.py                # SEC EDGAR Submissions & CompanyFacts downloader
│   ├── models.py                # Ollama, HuggingFace, and Rules backends
│   ├── parse.py                 # 10-K HTML cleaner & Item 1A / Item 7 section splitter
│   ├── query_understanding.py   # Guarded Unified Hybrid Router + BGE/LLM disambiguation
│   ├── retrieval.py             # Chunker, Embedder, cached BM25, RRF & reranker
│   ├── routing_eval.py          # Query routing & boundary generalization evaluator
│   ├── schemas.py               # Strict Pydantic v2 input/output schemas
│   └── validate.py              # Snapshot SHA-256 & integrity validator
├── frontend/src/                # React 19 UI (App.jsx, api.js, format.js, components/)
├── configs/                     # Universe config, reviewed balance sheets, robustness suites
├── data/                        # Snapshots: demo, sec_fy22_24, sec_five_fy22_24
├── docs/                        # 11 consolidated Mermaid docs + EXPERIMENT_LOG + evaluation_artifacts
├── reports/                     # Reproducible JSON evaluation metrics & run configs
├── tests/                       # Unit, pipeline, router, derivation, and API test suite
├── Dockerfile & compose.yaml    # Multi-stage CPU container build & Compose setup
├── .env.example                 # Environment template
└── pyproject.toml               # Package & pytest configuration
```

---

## Quick Start

### 1. Install Dependencies (Windows PowerShell)

```powershell
git clone <your-repo-url> FinSight-AI
cd FinSight-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt

# Optional ML stack for real BGE embeddings & SEC snapshots:
pip install -r requirements-ml.txt

Copy-Item .env.example .env
```

### 2. Run Quick Demo (No Ollama or SEC Download Required)

```powershell
python -m finsight demo-init --snapshot demo
python -m finsight validate --snapshot demo
uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

### 3. Run Full 5-Company SEC Snapshot with Local Ollama (`qwen2.5:3b`)

```powershell
ollama pull qwen2.5:3b
$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "ollama"
$env:FINSIGHT_OLLAMA_MODEL = "qwen2.5:3b"
$env:FINSIGHT_QUERY_ROUTER = "semantic"

uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in your browser. (If rebuilding the frontend UI, run `cd frontend; npm install; npm run build`.)

---

## CLI Usage & API Overview

```powershell
# Ask a comparative question via CLI
python -m finsight ask --snapshot sec_five_fy22_24 --backend ollama `
  --question "Compare operating margin across AAPL and MSFT in FY2024" `
  --tickers AAPL MSFT --years 2024

# Query deterministic XBRL metrics directly
python -m finsight facts --snapshot sec_five_fy22_24 --tickers AAPL MSFT --years 2023 2024 --metrics revenue operating_margin_pct
```

| Endpoint | Description |
|---|---|
| `GET /health` | Snapshot readiness, active backend, reranker, and query router |
| `GET /api/v1/universe` | Indexed issuers, fiscal years, `doc_id`, EDGAR URLs, chunk/fact counts, metric allowlist |
| `GET /api/v1/analytics` | Multi-company XBRL & `Decimal` metric rows, formula lineage, and citations (`?tickers=...&metrics=...`) |
| `POST /api/v1/query` | Executes bounded Agentic RAG or retrieval baselines (`agentic`, `reranked`, `hybrid`, `dense`, `sparse`) |
| `GET /api/v1/evaluations` | Returns verified benchmark metrics (`reports/`) and routing generalization runs |

Full schemas and sequence diagrams are in [API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md).

---

## Verified Evaluation Results

All results below were measured locally on CPU using `BAAI/bge-small-en-v1.5` embeddings and Ollama `qwen2.5:3b`.

### End-to-End Answer Benchmarks

| Benchmark | Router / Mode | n | Task Success | Numeric Acc. | Passage Recall | MRR | Citation Validity |
|---|---|---:|---:|---:|---:|---:|---:|
| `sec_five_benchmark_qwen_v1` (5 companies, pre-fix) | `semantic` / `agentic` | 30 | 80.0% | 100.0% | 64.3% | 0.591 | 100.0% |
| **`sec_five_benchmark_qwen_v2` (5 companies, post-fix)** | **`semantic` / `agentic`** | **30** | **90.0%** | **100.0%** | **100.0%** | **0.773** | **100.0%** |
| `sec_test_semantic_v2_qwen` (3 companies held-out) | `semantic` / `agentic` | 54 | 87.0% | 100.0% | 73.3% | 0.595 | 100.0% |
| `sec_dev_retrieval_lexical` (retrieval-only baseline) | `hybrid` (no SQL tools) | 12 | 33.3% | **0.0%** | 100.0% | 0.806 | 100.0% |

### Query Understanding & Generalization Benchmarks (`routing-eval`, Ollama `qwen2.5:3b`)

| Benchmark Suite | Router Architecture | n | Routing Success | Status Acc. | Metric Set Acc. | Unsafe Ready | Median Routing |
|---|---|---:|---:|---:|---:|---:|---:|
| `dev.jsonl` | `legacy` (`ollama`) | 30 | 46.7% | 70.0% | 50.0% | 4 | 7,424.0 ms |
| `dev.jsonl` | `semantic` (v2) | 30 | **100.0%** | **100.0%** | **100.0%** | **0** | **3.3 ms** |
| `challenge.jsonl` | `legacy` (`ollama`) | 30 | 43.3% | 76.7% | 46.7% | 4 | 7,670.0 ms |
| `challenge.jsonl` | `semantic` (v2) | 30 | **93.3%** | **93.3%** | **93.3%** | **0** | **4.0 ms** |
| `generalization_v1.jsonl` (unseen) | `general` (LLM-first V2) | 20 | 50.0% | 55.0% | 60.0% | 0 | 19,278.9 ms |
| `generalization_v1.jsonl` (unseen) | `semantic` (pre-audit) | 20 | 65.0% | 75.0% | 75.0% | 2 | 7.1 ms |
| **`generalization_v1.jsonl` (unseen)** | **Unified Hybrid (Final Default)** | **20** | **100.0%** | **100.0%** | **100.0%** | **0** | **6.4 ms** |

See [EVALUATION.md](docs/EVALUATION.md) for per-family breakdowns and failure analysis.

---

## Documentation Index

| Document | Focus |
|---|---|
| [SYSTEM_DIAGRAM.md](docs/SYSTEM_DIAGRAM.md) | End-to-end topology diagram, responsibilities, tech stack |
| [HIGH_LEVEL_ARCHITECTURE.md](docs/HIGH_LEVEL_ARCHITECTURE.md) | Architectural planes, alternatives comparison, supported domain |
| [LOW_LEVEL_ARCHITECTURE.md](docs/LOW_LEVEL_ARCHITECTURE.md) | Module internals, LangGraph state machine, SQLite ER schema, BM25 cache |
| [PIPELINE_ARCHITECTURE.md](docs/PIPELINE_ARCHITECTURE.md) | Query routing decision tree, retrieval/verification sequence, prompt injection guards |
| [DATA_PIPELINE.md](docs/DATA_PIPELINE.md) | SEC EDGAR ingestion, 10-K HTML parsing, XBRL derivations, snapshot inventory |
| [API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md) | FastAPI endpoints, Pydantic schemas, concurrency & security controls |
| [EVALUATION.md](docs/EVALUATION.md) | Benchmarks, anti-leakage methodology, failure analysis |
| [DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md) | Trade-offs behind Unified Hybrid Routing, Decimal math & local CPU sizing |
| [SETUP_AND_DEPLOYMENT.md](docs/SETUP_AND_DEPLOYMENT.md) | Local Windows/Linux setup, fresh ingestion, Docker & troubleshooting |
| [LIMITATIONS.md](docs/LIMITATIONS.md) | Supported scope boundaries, calendar alignment & hardware constraints |
| [INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md) | Structured live demonstration script and technical Q&A |

---

## License

MIT License — see [LICENSE](LICENSE).
