# Changelog

All notable engineering milestones in FinSight AI are documented here.

## [2.2.0] - 2026-12-26 — Authentication (`F10`), Dual Dark/Light Themes (`F11`), Conversational Copilot (`F12`) & Modern FinTech Layout

### Added
- **F10 — Authenticated Workspaces & Owner Isolation**: Added `src/finsight/auth.py` (Argon2id hashing via `argon2-cffi`, SHA-256 opaque session tokens, `HttpOnly`/`SameSite=Lax` cookies, session-bound `X-CSRF-Token` validation, trusted origin enforcement, login throttle), upgraded `src/finsight/app_store.py` to `SCHEMA_VERSION = 2` with `users`, `sessions`, and strict `user_id` ownership across all persisted resources, added `/api/v1/auth/*` routes, built `frontend/src/components/LoginPage.jsx` + header profile menu, and added `tests/test_auth.py`.
- **F11 — Dark/Light Theme & FinTech Icon Rail**: Restyled the workspace with a left vertical icon rail (`App.jsx`), midnight-navy dark theme (matching the target design aesthetic) plus daylight institutional `[data-theme="light"]` tokens (`style.css`), `localStorage` (`finsight.theme`) persistence, and white-paper `@media print` CSS override.
- **F12 — Conversational AI Research Copilot**: Added `src/finsight/conversations.py` (`resolve_follow_up`, `updated_context_from_result`), `conversations` & `messages` tables with idempotent `client_turn_id`, `/api/v1/conversations*` routes, upgraded `AssistantTab.jsx` to a multi-turn copilot preserving filing locks and **Save to Memo**, and added `tests/test_conversations.py` (`>=15` cases).

---

## [2.1.0] - 2026-12-26 — Product Research MVP (`F1–F4`), Provenance Store & Release Verification

### Added
- **F1 — Filing-Specific AI Assistant**: Added `FilingQuery` (`POST /api/v1/filings/query`), `doc_id` filtering in `Retriever.search()` and `Engine.verify()`, single-filing `revenue_growth_pct` guard, **Ask AI** buttons in `SourcesTab.jsx`, locked-filing banner in `AssistantTab.jsx`, and `tests/test_filing_scope.py`.
- **F2 — Watchlists & 2×2 Financial Analytics**: Added `src/finsight/app_store.py` (`FINSIGHT_APP_DB`, separate from `facts.sqlite`), `/api/v1/watchlists` endpoints, synchronized 2×2 chart grid (`revenue`, `operating_margin_pct`, `net_income`, `operating_cash_flow`), saved watchlist selector in `AnalyticsTab.jsx`, and `tests/test_app_store.py`.
- **F3 — Persistent Research Memos & Report Export**: Added `src/finsight/memos.py`, server-side bounded provenance caches (`query_cache`, `screening_cache`), `/api/v1/memos*` CRUD, attachment, and UTF-8 Markdown export (`export.md`), `ResearchMemosTab.jsx`, `MemoReportPreview.jsx` with dedicated `@media print` PDF export CSS, **Save to Memo** in `AssistantTab.jsx`, and `tests/test_memos.py`.
- **F4 — Financial Risk Screener**: Added allowlisted `configs/risk_checks.json` (`liquidity`, `revenue_decline`, `cyber`, `regulatory`, `supply_chain`), `src/finsight/screening.py`, `/api/v1/screening/*` endpoints, `RiskScreenerTab.jsx`, and `tests/test_screening.py`.
- **Exact Filing Context Viewer**: Added `GET /api/v1/evidence/{evidence_id}` resolving cached Form 10-K HTML financial statement rows and surrounding section context, plus the interactive **View in Filing** modal in `EvidenceDrawer.jsx`.
- **Release Evaluation Artifacts**: Added frozen `configs/robustness/release_holdout.jsonl` (`90.0%` routing success, `0` unsafe ready) and generated `reports/release_router_regression` (`100%`) and `reports/release_benchmark` (`86.67%` task success, `95.65%` numeric accuracy, `100%` passage recall & citation validity).

### Fixed
- **Release Blockers**: Updated `.gitignore` for `app_data/`, expanded `_discover_reports()` in `api.py` to include `docs/evaluation_artifacts/` and flag snapshot/dataset mismatches, added analytics retry banner and snapshot-scope template disabling in `DashboardTab.jsx`, clarified `HTTP 429` messaging and disclosure-excerpt comparison wording, and fixed `norm()` hyphen handling + `CATALOG["assets"]` keyword overlap in `query_understanding.py`.

---

## [2.0.0] - 2026-12-25 — Complete Audit, Unified Hybrid Router, API Expansion & Frontend Redesign
- Consolidated `semantic` as default `FINSIGHT_QUERY_ROUTER` (`general_routing.py` removed), added cached BM25 tokens (`retrieval.py`), added `/api/v1/analytics` and `/api/v1/evaluations`, modularized React 19 UI, and wrote Mermaid architecture docs.

## [1.5.0] — Five-Company SEC Expansion (`sec_five_fy22_24`)
- Expanded corpus to 5 issuers (`AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META`), 15 Form 10-K filings (`11,568` chunks, `135` facts).
