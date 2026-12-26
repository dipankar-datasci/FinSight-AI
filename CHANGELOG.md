# Changelog

All notable engineering milestones and audit improvements in FinSight AI are documented here.

## [2.0.0] - 2026-12-25 — Complete Audit, Unified Hybrid Router, API Expansion & Frontend Redesign

### Added
- **Unified Hybrid Query Router (`src/finsight/query_understanding.py`)**:
  - Added `SUB_ANNUAL` (quarterly/YTD/monthly) and `SUB_UNIT` (segment/division/product-line) boundary guards.
  - Added `AMBIGUOUS_MARGIN` and `"total loss"` clarification guards.
  - Added compound-phrase preservation in `_clauses()` (`"after every expense and tax"`, `"short-term and long-term"`, `"current assets and current liabilities"`).
  - Added `current_ratio` composition and ratio-filtered BGE candidate validation.
  - Added `DomainCheck` schema-constrained out-of-domain classifier (`outside_domain` -> `unsupported`).
  - Fixed `_is_risk_delta()` to recognize `FY2022 versus FY2024` phrasing.
- **Expanded Backend API (`src/finsight/api.py`)**:
  - Added `GET /api/v1/analytics` serving verified multi-company XBRL & `Decimal` metrics, formula lineage, and citations.
  - Upgraded `GET /api/v1/evaluations` with safe allowlisted report discovery under `reports/`, `?report_id=` selection, and separation of answer benchmarks vs `routing_benchmarks`.
  - Enriched `GET /api/v1/universe` with `chunks_count`, `facts_count`, `embedding_model`, `doc_id`, and `source_url`.
- **Redesigned React 19 Workbench (`frontend/src/`)**:
  - Modularized into `api.js`, `format.js`, `App.jsx`, and `components/` (`DashboardTab`, `AssistantTab`, `AnalyticsTab`, `SourcesTab`, `EvaluationTab`, `Charts`, `EvidenceDrawer`).
  - Added pure-SVG multi-year trend and grouped comparison bar charts, CSV export, session conversation history, System Transparency strip, and calculation audit panels.
- **Tests (`tests/test_api_and_generalization.py`)**:
  - Added API endpoint tests and routing generalization regression tests (`137 passed, 1 skipped`).
- **Consolidated Architecture Documentation (`docs/`)**:
  - Added 11 Mermaid-backed technical documents covering system architecture, RAG pipelines, API schemas, data ingestion, evaluation, design decisions, setup/deployment, limitations, and interview walkthroughs.

### Changed & Removed
- Removed experimental `general_routing.py` (`50.0%` routing success, `19.3s` median latency) and promoted the upgraded `semantic` Unified Hybrid Router as the default `FINSIGHT_QUERY_ROUTER=semantic` across `agent.py`, `cli.py`, `.env.example`, and `compose.yaml`.
- Added lazy in-memory BM25 caching (`Retriever._ensure_lexical_cache`) in `src/finsight/retrieval.py`.
- Updated local `.env` `FINSIGHT_OLLAMA_MODEL` from `qwen2.5:7b` to `qwen2.5:3b` to match the installed Ollama runtime.
- Cleaned up 5 temporary review ZIP bundles, one-off `APPLY_*.md` instructions, `tools/update_five_company_release_docs.py`, and 24 fragmented/overlapping docs in `docs/`.

---

## [1.5.0] — Five-Company SEC Expansion (`sec_five_fy22_24`)
- Expanded corpus to 5 issuers (`AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META`), 15 Form 10-K filings (`11,568` chunks, `135` facts including `3` reviewed derived Amazon liabilities).
- Improved HTML table-heading recovery (`parse.py`) and context-relevance filtering (`evidence.py`), raising 5-company benchmark task success from `80.0%` to `90.0%` (`100%` passage recall).

## [1.0.0] — Initial 3-Company Agentic RAG Release (`sec_fy22_24`)
- Delivered LangGraph bounded orchestrator, SQLite XBRL + `Decimal` calculator, BGE + BM25 RRF retrieval, FastAPI backend, and evaluation harness.
