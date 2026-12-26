# Project Status

**Branch:** `improve/query-robustness`  
**Last Verified:** 2026-12-25

## Feature Readiness Matrix

| Component | Status | Verification Evidence | Notes |
|---|---|---|---|
| **SEC EDGAR 10-K & XBRL Ingestion (`ingest.py`, `parse.py`, `facts.py`)** | **Implemented & Verified** | `sec_fy22_24` (9 filings, 7,090 chunks, 81 facts), `sec_five_fy22_24` (15 filings, 11,568 chunks, 135 facts, 0 unresolved) | Preserves full backward compatibility with pre-built `vectors.npy` and `facts.sqlite` snapshots |
| **Hybrid Retrieval & Caching (`retrieval.py`)** | **Implemented & Verified** | `pytest` unit tests + `100%` passage recall (`0.773` MRR) on `sec_five_benchmark_qwen_v2` | Lazy in-memory BM25 counter/token cache eliminates repeated per-query re-tokenization |
| **Unified Hybrid Query Router (`query_understanding.py`)** | **Implemented & Verified** | `100%` (`20/20`, `0` unsafe ready, `6.42 ms` median) on `generalization_v1.jsonl` with Ollama `qwen2.5:3b` | Consolidates guardrails (`SUB_ANNUAL`, `SUB_UNIT`, `AMBIGUOUS_MARGIN`, `DomainCheck`, smart `_clauses`, `current_ratio` composition) |
| **Bounded LangGraph Engine (`agent.py`, `evidence.py`)** | **Implemented & Verified** | `90.0%` task success (`100%` numeric & citation validity) on `sec_five_benchmark_qwen_v2` | Deterministic SQLite + `Decimal` arithmetic; verbatim quote verification with single bounded repair |
| **FastAPI Backend (`api.py`)** | **Implemented & Tested** | `pytest` `TestClient` suite (`tests/test_api_and_generalization.py`) | Endpoints: `/health`, `/api/v1/universe`, `/api/v1/analytics`, `/api/v1/query`, `/api/v1/evaluations` |
| **React 19 Financial Workbench (`frontend/`)** | **Implemented & Built** | `npm run build` (38 modules, 0 errors); live UI browser check pending final verification step | 5 tabs: Overview, AI Financial Assistant, Financial Analytics (SVG charts + CSV export), Evidence & Sources, Evaluation |
| **Documentation & Diagrams (`docs/`)** | **Complete** | 11 consolidated docs + `EXPERIMENT_LOG.md` + `evaluation_artifacts/` | Includes GitHub-compatible Mermaid architecture, sequence, state, ER, and routing diagrams |
| **Docker / Compose (`Dockerfile`, `compose.yaml`)** | **Configured** | Configured with `FINSIGHT_QUERY_ROUTER=semantic` default; local build check pending final step | Not deployed to a remote cloud URL by default |

## Known Limitations
- Full fiscal years only (`2022–2024`); quarterly, monthly, and segment numeric breakdowns intentionally request clarification.
- Risk-disclosure comparison (`risk_delta`) retrieves both years `100%` of the time (`6/6`), while 3B-model exact sentence alignment scored `33.3%` (`1/3`) in `sec_five_benchmark_qwen_v2`.
- Single-flight lock (`HTTP 429`) serializes `/api/v1/query` calls to keep CPU Ollama execution safely within 8 GB RAM.
