# FinSight AI — Evidence-Grounded Agentic Financial Research & Risk Intelligence Platform

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Bounded_Agent-1C3C3C)
![React 19](https://img.shields.io/badge/React-19_%2B_Vite-61DAFB?logo=react&logoColor=black)
![Ollama](https://img.shields.io/badge/Local_LLM-Ollama_qwen2.5%3A3b-111827)
![Embeddings](https://img.shields.io/badge/Embeddings-BAAI%2Fbge--small--en--v1.5-2563EB)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

FinSight AI is a local-first, CPU-compatible **Hybrid Agentic RAG & Financial Research Workbench** over historical SEC Form 10-K filings and XBRL CompanyFacts. It pairs **deterministic SQLite + Python `Decimal` financial calculations** with **hybrid BGE + BM25 filing retrieval**, **authenticated personal workspaces (`Argon2id` + HttpOnly cookies + CSRF)**, **persistent Dark/Light themes**, **multi-turn conversational research**, **strict single-filing Q&A**, **configurable risk screening**, and **exportable research memos**.

> **Scope Notice:** Historical SEC filings only (`FY2022–FY2024`, `AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META` in `sec_five_fy22_24`). Evidence-grounded design reduces unsupported claims — it is **not** a guarantee of zero errors, legal compliance certification, live market pricing, or investment advice.

---

## Business Problem & Product Solution

Analysts reviewing annual reports must extract verified figures, compare peer cohorts, screen risks, check original filing context, and compile deliverables. Standard LLM chatbots either invent/miscalculate financial ratios or retrieve off-topic text without clear boundaries.

**FinSight AI completes the research-to-report workflow:**
1. **Deterministic Numeric Engine:** `14` standardized metrics (`9` base USD XBRL facts + `5` `Decimal`-computed ratios) come exclusively from read-only SQLite (`facts.sqlite`) — never from LLM text generation.
2. **Guarded Unified Hybrid Router:** Enforces issuer/year, sub-annual, segment, forecast, and out-of-domain boundaries while using `BAAI/bge-small-en-v1.5` + schema-constrained Ollama (`qwen2.5:3b`) for unfamiliar paraphrases.
3. **End-to-End Analyst Workbench (7 Integrated Screens):**
   - **Account Workspace & Theme (`F10`, `F11`):** Session authentication (`Argon2id` + `HttpOnly` cookie + CSRF token), strict owner isolation per user, profile editing, and persistent `Dark` / `Light` theme toggle (`finsight.theme`).
   - **Dashboard:** Snapshot coverage, latest fiscal company KPIs (with error retry), and scope-checked research templates.
   - **AI Research Copilot (`F1`, `F12`):** Multi-turn persistent conversations with safe context follow-ups (*"What about 2023?"*, *"And net income?"*), **locked single-filing (`doc_id`)** Q&A, verbatim quote proof, exact in-filing **View in Filing** modal, and **Save to Memo**.
   - **Financials & Comps:** Synchronized **2×2 chart grid** (`Revenue`, `Operating Margin`, `Net Income`, `Operating Cash Flow`), persistent **Watchlists**, CSV export, and **Create Comparison Memo**.
   - **SEC Filings:** Complete Form 10-K registry with EDGAR links, passage search, and one-click **Ask AI** per filing.
   - **Risk Screener:** Deterministic threshold checks (`liquidity`, `revenue_decline`) + opt-in sequential `Item 1A` disclosure drill-downs (`cyber`, `regulatory`, `supply_chain`) with honest `Pass` / `Flagged` / `Review` / `Insufficient evidence` / `Not evaluated` states.
   - **Research Memos:** SQLite-backed **Company Research Brief** and **Peer Comparison Brief** memos with server-verified provenance, analyst commentary separation, **PDF (Print)** export, and **Markdown (`.md`)** download.
   - **Model Governance:** Live inspection of `reports/` and `docs/evaluation_artifacts/` benchmarks with explicit snapshot/dataset labeling.

---

## System Architecture

```mermaid
flowchart TB
    Analyst["Financial Research Analyst (Dark/Light React 19 UI)"] -->|"Cookie + X-CSRF-Token"| API["FastAPI Server (api.py)"]

    API -->|"Auth & Sessions"| Auth["Argon2id + Session Store (auth.py)"]
    API -->|"Multi-Turn Copilot"| Conv["Bounded Context Adapter (conversations.py)"]
    API -->|"F2 / F4 Numeric"| FactTool["FactStore + Decimal Engine (facts.py)"]
    API -->|"Q&A / F1 / F4 Disclosure"| Graph["Bounded LangGraph Engine (agent.py)"]
    API -->|"Owner-Scoped State"| AppDB[("Separate App SQLite (app_data/finsight.sqlite)")]
    Conv --> Graph
    Conv --> AppDB
    Auth --> AppDB
    API -->|"F4 Rules"| Screener["Risk Screener (screening.py + risk_checks.json)"]

    Graph --> Router["Unified Hybrid Query Router (query_understanding.py)"]
    Router -->|"Paraphrase / Domain Check"| Ollama["Ollama (qwen2.5:3b) + BGE Concepts"]
    Graph --> FactTool
    Graph --> Ret["Hybrid Retriever: Dense IP + Cached BM25 + RRF (retrieval.py)"]
    Graph --> Ver["Verbatim Quote & Lineage Gate (evidence.py)"]

    FactTool --> XBRL[("Read-only XBRL facts.sqlite")]
    Ret --> Vec["vectors.npy + chunks.jsonl (384-d BGE)"]
    API -->|"In-App Locator"| RawHTML["Cached 10-K HTML (raw/*.html)"]
    AppDB --> Export["Report Preview (Print PDF & Export .md)"]
```

Detailed diagrams and module docs live in [SYSTEM_DIAGRAM.md](docs/SYSTEM_DIAGRAM.md), [HIGH_LEVEL_ARCHITECTURE.md](docs/HIGH_LEVEL_ARCHITECTURE.md), [LOW_LEVEL_ARCHITECTURE.md](docs/LOW_LEVEL_ARCHITECTURE.md), and [API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md).

---

## Repository Structure

```text
FinSight-AI/
├── src/finsight/
│   ├── agent.py                 # Bounded LangGraph workflow + strict single-filing doc_id mode
│   ├── api.py                   # FastAPI REST endpoints, auth, lock, evidence viewer & report discovery
│   ├── app_store.py             # Owner-isolated SQLite store (users, sessions, chats, watchlists, memos, caches)
│   ├── auth.py                  # Argon2id password hashing, HttpOnly sessions, CSRF & login throttle
│   ├── cli.py                   # CLI (`python -m finsight <cmd>`)
│   ├── common.py                # Env loading, snapshot checks & atomic JSON helpers
│   ├── conversations.py         # Bounded multi-turn copilot adapter & deterministic follow-up resolver
│   ├── demo.py                  # Synthetic 3-company demo snapshot builder
│   ├── evaluation.py            # End-to-end answer & retrieval evaluation runner
│   ├── evidence.py              # Excerpt ranking & verbatim substring verification
│   ├── facts.py                 # SQLite XBRL normalizer, reviewed derivations & Decimal compare()
│   ├── financebench.py          # External FinanceBench retrieval evaluation adapter
│   ├── ingest.py                # SEC EDGAR Submissions & CompanyFacts downloader
│   ├── memos.py                 # Validated Research Memo assembly & deterministic Markdown renderer
│   ├── models.py                # Ollama, HuggingFace & Rules LLM backends
│   ├── parse.py                 # 10-K HTML cleaner & Item 1A / Item 7 section splitter
│   ├── query_understanding.py   # Guarded Unified Hybrid Router
│   ├── retrieval.py             # Chunker, Embedder, cached BM25, RRF & reranker
│   ├── routing_eval.py          # Query routing & generalization benchmark evaluator
│   ├── schemas.py               # Strict Pydantic v2 input/output schemas
│   ├── screening.py             # Deterministic threshold & scoped disclosure risk screener
│   └── validate.py              # Snapshot integrity validator
├── configs/
│   ├── universe.json            # SEC issuer definitions
│   ├── reviewed_balance_sheets.json # Reviewed derived balance-sheet definitions
│   ├── risk_checks.json         # Allowlisted screening rules v1.0.0
│   └── robustness/              # dev.jsonl, challenge.jsonl, generalization_v1.jsonl, release_holdout.jsonl
├── frontend/src/                # React 19 + Vite workbench (App.jsx, api.js, components/)
├── docs/                        # Consolidated Mermaid docs, EXPERIMENT_LOG & evaluation_artifacts
├── reports/                     # Measured evaluation outputs & configs
├── tests/                       # 150 passing unit, auth, copilot, API, scope, app_store, memo & screening tests
├── Dockerfile & compose.yaml    # CPU container setup with persistent app_data volume
└── .env.example                 # Environment template
```

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Setup Python environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
pip install -r requirements-ml.txt
Copy-Item .env.example .env

# 2. Pull local CPU model (Ollama)
ollama pull qwen2.5:3b

# 3. Validate SEC snapshot & run tests
python -m finsight validate --snapshot sec_five_fy22_24
python -m pytest -q

# 4. Build frontend static UI (optional if frontend/dist is already built)
Push-Location frontend; npm ci; npm run build; Pop-Location

# 5. Start FinSight AI server (http://127.0.0.1:8000)
$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "ollama"
$env:FINSIGHT_OLLAMA_MODEL = "qwen2.5:3b"
$env:FINSIGHT_QUERY_ROUTER = "semantic"
uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

*(Synthetic quick-start without Ollama or SEC data: `python -m finsight demo-init --snapshot demo` and run with `FINSIGHT_SNAPSHOT=demo`, `FINSIGHT_BACKEND=rules`.)*

---

## Verified Release Evaluation & Test Results

Measured locally on CPU (`BAAI/bge-small-en-v1.5`, Ollama `qwen2.5:3b`, `lexical` reranker):

| Benchmark | Snapshot / Suite | n | Key Measured Metrics | Artifact |
|---|---|---:|---|---|
| **Release 5-Company End-to-End** | `sec_five_fy22_24` (`agentic`) | 30 | **86.67%** task success (`26/30`), **96.67%** status acc., **95.65%** numeric acc. (`22/23`), **100%** passage recall (`14/14`), **100%** citation ID validity, `72.68 ms` median (`65.86s` p95) | `reports/release_benchmark` |
| *Archived 5-Company Baseline (v2)* | `sec_five_fy22_24` (`agentic`) | 30 | **90.0%** task success (`27/30`), **100%** numeric acc. (`23/23`), **100%** passage recall | `docs/evaluation_artifacts/five_company/v2` |
| **Generalization Routing Regression** | `generalization_v1.jsonl` (`semantic`) | 20 | **100.0%** (`20/20`) routing success, **0** unsafe ready, `9.15 ms` median | `reports/release_router_regression` |
| **Frozen Unseen Routing Holdout** | `release_holdout.jsonl` (`semantic`) | 20 | **90.0%** (`18/20`) routing success, **95.0%** status acc., **0** unsafe ready, `4.38 ms` median | `reports/release_router_holdout` |
| **Automated `pytest` Suite** | Synthetic fixture + API + F1–F4 | 146 | **145 passed, 1 skipped** (optional GPU/model test) | `tests/` |

Detailed failure analysis and per-family breakdowns are in [EVALUATION.md](docs/EVALUATION.md).

---

## Documentation Index

| Document | Focus |
|---|---|
| [SYSTEM_DIAGRAM.md](docs/SYSTEM_DIAGRAM.md) | End-to-end topology, app DB & stack overview |
| [HIGH_LEVEL_ARCHITECTURE.md](docs/HIGH_LEVEL_ARCHITECTURE.md) | Architectural planes, alternatives & domain scope |
| [LOW_LEVEL_ARCHITECTURE.md](docs/LOW_LEVEL_ARCHITECTURE.md) | Modules, LangGraph state machine, XBRL & App SQLite schemas |
| [PIPELINE_ARCHITECTURE.md](docs/PIPELINE_ARCHITECTURE.md) | Unified Hybrid Router, retrieval & verbatim verification |
| [DATA_PIPELINE.md](docs/DATA_PIPELINE.md) | SEC EDGAR ingestion, HTML parsing & XBRL derivations |
| [API_ARCHITECTURE.md](docs/API_ARCHITECTURE.md) | REST endpoints (`/query`, `/filings/query`, `/watchlists`, `/memos`, `/screening`), schemas & security |
| [EVALUATION.md](docs/EVALUATION.md) | Release benchmarks, frozen holdout results & failure analysis |
| [DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md) | Key engineering trade-offs & storage separation |
| [SETUP_AND_DEPLOYMENT.md](docs/SETUP_AND_DEPLOYMENT.md) | Local install, Docker Compose, persistence & troubleshooting |
| [LIMITATIONS.md](docs/LIMITATIONS.md) | Supported scope, fiscal calendar offsets & CPU constraints |
| [INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md) | 6-minute end-to-end demo script & technical Q&A |

## License

MIT License — see [LICENSE](LICENSE).
