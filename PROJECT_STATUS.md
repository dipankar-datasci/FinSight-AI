# Project Status

**Branch:** `feature/research-product-mvp`  
**Last Verified:** 2026-12-26

## Feature Readiness Matrix

| Component | Status | Verification Evidence | Notes |
|---|---|---|---|
| **SEC EDGAR 10-K & XBRL Ingestion (`ingest.py`, `parse.py`, `facts.py`)** | **Implemented & Verified** | `sec_fy22_24` (9 filings, 7,090 chunks, 81 facts), `sec_five_fy22_24` (15 filings, 11,568 chunks, 135 facts, 0 unresolved) | Read-only immutable snapshots preserved; zero breaking index changes |
| **Hybrid Retrieval & Quote Verification (`retrieval.py`, `evidence.py`)** | **Implemented & Verified** | `100%` passage recall (`0.773` MRR) on 5-company benchmark; `100%` citation ID validity | Cached BM25 + BGE dense RRF + lexical reranking + verbatim substring gate |
| **Unified Hybrid Query Router (`query_understanding.py`)** | **Implemented & Verified** | `generalization_v1.jsonl`: **100%** (`20/20`, `0` unsafe ready); frozen `release_holdout.jsonl`: **90.0%** (`18/20`, `0` unsafe ready) | Deterministic boundaries + BGE concept shortlisting + schema-constrained Ollama fallback |
| **F10: Auth, Sessions & Owner Isolation (`auth.py`, `LoginPage.jsx`)** | **Implemented & Tested** | `tests/test_auth.py` + API endpoints | Argon2id password hashes, `HttpOnly` session cookies, CSRF validation, throttled login, and strict `user_id` isolation across all private data |
| **F11: Dark / Light Theme (`style.css`, `App.jsx`, `LoginPage.jsx`)** | **Implemented & Built** | `npm run build` (`42 modules`) + `@media print` | Midnight-navy dark default + light institutional mode (`finsight.theme` in `localStorage`), crisp white PDF print override |
| **F12: Conversational Copilot (`conversations.py`, `AssistantTab.jsx`)** | **Implemented & Tested** | `tests/test_conversations.py` (`>=15` cases) | Persistent multi-turn chat, bounded deterministic reference resolution, filing locks, and idempotent turns |
| **F1: Filing-Specific AI Assistant (`POST /api/v1/filings/query`)** | **Implemented & Tested** | `tests/test_filing_scope.py` + live UI **Ask AI** flow | Strictly locks `doc_id`, rejects cross-company/year leaks and single-filing `revenue_growth_pct` |
| **F2: 2×2 Peer Analytics & Watchlists (`/api/v1/analytics`, `/api/v1/watchlists`)** | **Implemented & Tested** | `tests/test_app_store.py` + live 4-chart `AnalyticsTab` | Persists per user in separate `app_data/finsight.sqlite` (`facts.sqlite` untouched) |
| **F3: Research Memos & PDF/Markdown Export (`memos.py`, `/api/v1/memos*`)** | **Implemented & Tested** | `tests/test_memos.py` + `ResearchMemosTab` / `MemoReportPreview` | Owner-isolated server provenance cache, analyst note separation, print CSS PDF & `.md` download |
| **F4: Financial Risk Screener (`screening.py`, `/api/v1/screening/*`)** | **Implemented & Tested** | `tests/test_screening.py` + `RiskScreenerTab` | Deterministic `Decimal` rules (`liquidity`, `revenue_decline`) + sequential Item 1A disclosure review |
| **Exact Filing Location Viewer (`/api/v1/evidence/{id}`)** | **Implemented & Tested** | `tests/test_api_and_generalization.py` + live `8ae23b1de1b76ebe7e78ece6` (`96,995`) verification | Resolves cached HTML table/text context for both XBRL facts and text chunks |
| **Automated Test & Build Suite** | **Verified** | `pytest`: **`150 passed, 1 skipped`**; `npm run build`: 42 modules | Skipped test is optional local GPU/model test |
| **Docker / Compose (`Dockerfile`, `compose.yaml`)** | **Configured (`config` OK)** | `docker compose config --quiet` passed; `docker build` untested (Docker Desktop daemon stopped) | Includes persistent `finsight_app_data` volume for `FINSIGHT_APP_DB` |

## Known Limitations
- Historical full fiscal years only (`2022–2024`, `14` allowlisted metrics); quarterly, segment, forecast, and investment-advice requests abstain safely.
- In `reports/release_benchmark` (`n=30`), `task_success` is `86.67%` (`26/30`), `numeric_accuracy` is `95.65%` (`22/23`), and `risk_delta` scored `33.33%` (`1/3`) due to 3B-model exact sentence alignment and one `120s` CPU read timeout that degraded cleanly to deterministic fallback.
- Citation ID validity verifies ID existence in evidence records; analysts should inspect the **View in Filing** drawer for semantic relevance.
- Single-flight lock (`HTTP 429`) serializes LLM inference on 8 GB CPU hosts.
