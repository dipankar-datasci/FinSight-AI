# API, security and persistence

FinSight AI serves its REST API and compiled React 19 UI from FastAPI (`src/finsight/api.py`). Interactive OpenAPI documentation is available locally at `/docs`. See [Architecture](ARCHITECTURE.md) for the broader system design.

---

## 1. Request Lifecycle & Single-Flight Protection

```mermaid
sequenceDiagram
    participant UI as React Workbench
    participant API as FastAPI Router (api.py)
    participant Lock as Single-Flight Lock
    participant FS as FactStore / Screening
    participant Eng as LangGraph Engine
    participant DB as AppStore (finsight.sqlite)

    UI->>API: POST /api/v1/filings/query (doc_id, question)
    API->>API: Resolve unique doc_id in manifest (404 / 409)
    API->>Lock: acquire(blocking=False)
    alt Busy on CPU
        API-->>UI: 429 Too Many Requests
    else Acquired
        API->>Eng: Engine.query_filing(request)
        Eng-->>API: Grounded filing-scoped result
        API->>DB: Cache verified result in query_cache
        API->>Lock: release()
        API-->>UI: 200 OK JSON
    end

    UI->>API: POST /api/v1/memos (title, template, source_request_id)
    API->>FS: Compute verified analytics_snapshot via FactStore
    API->>DB: Validate source_request_id fingerprint & scope, persist memo
    API-->>UI: 200 OK Enriched Memo JSON
```

---

### Request guard

`request_guard.py` applies fixed request-size, request-target, body-read,
traffic, and concurrency bounds before API parsing. It also marks API
responses `Cache-Control: no-store` to prevent compliant HTTP caches from
retaining private research or session data. Browser responses include
anti-framing, content-type and referrer-policy headers. The guard is
process-local; the existing SQLite guest budgets and owner checks are
independent. For limits and proxy configuration, see
[Setup and deployment](SETUP_AND_DEPLOYMENT.md).

Guarded API routes may additionally return `408`, `413`, `414` or `429`
when its request exceeds the guard's bounds. Rate or concurrency rejections
include `Retry-After`.

## 2. Endpoints Specification

| Method | Endpoint | Purpose | Error Codes |
|---|---|---|---|
| `GET` | `/live` | Process liveness, independent of dataset availability (public) | — |
| `GET` | `/health` | Lightweight readiness checks: artifact metadata, risk rules and configured ML dependencies (public; HTTP 503 when incomplete). Engine loading remains lazy. | — |
| `GET` | `/api/v1/auth/config` | Returns registration and guest availability plus the guest write limit | — |
| `POST` | `/api/v1/auth/guest` | Opt-in, isolated two-hour temporary workspace; JSON body, session cookie and CSRF token; existing valid session is reused | `403`, `415`, `429` |
| `POST` | `/api/v1/auth/register` | Validate email/name/password, Argon2id hash, create account + session cookie + CSRF token | `400`, `403`, `409`, `415`, `422` |
| `POST` | `/api/v1/auth/login` | Throttled login check, Argon2id verify, HttpOnly session cookie + CSRF token | `401`, `403`, `415`, `429` |
| `GET` / `PATCH` | `/api/v1/auth/me`, `/api/v1/auth/profile` | Verify active session or update display name (`PATCH` enforces CSRF) | `401`, `403` |
| `POST` | `/api/v1/auth/logout` | Invalidate server session hash and clear cookie (`CSRF` protected) | `401`, `403` |
| `GET` | `/api/v1/universe` | Companies, fiscal years, `doc_id`, EDGAR URLs, chunk/fact counts, metric allowlist | `401`, `503` |
| `GET` | `/api/v1/analytics` | Multi-company XBRL & `Decimal` ratio rows, formulas, citations (`?tickers=&metrics=`) | `400`, `401`, `503` |
| `POST` | `/api/v1/query` | Multi-company/year Agentic RAG or retrieval baselines | `401`, `403`, `422`, `429`, `503` |
| `POST` | `/api/v1/filings/query` | Strict single-filing query locked to manifest `doc_id` | `401`, `403`, `404`, `409`, `422`, `429`, `503` |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/conversations` (`/{id}`, `/{id}/messages`) | Owner-isolated conversational copilot with bounded context resolution & idempotent `client_turn_id` | `400`, `401`, `403`, `404`, `409`, `429`, `503` |
| `GET` | `/api/v1/evidence/{evidence_id}` | In-app filing context locator (cached 10-K HTML table line or adjacent chunks) | `400`, `401`, `404`, `503` |
| `GET` / `POST` / `DELETE` | `/api/v1/watchlists` (`/{id}`) | Owner-scoped persistent watchlists annotated for snapshot compatibility | `400`, `401`, `403`, `404`, `503` |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/memos` (`/{id}`, `/{id}/items`, `/{id}/items/{item_id}`) | Owner-scoped Research Memos (`company_brief`, `peer_comparison`) | `400`, `401`, `403`, `404`, `409`, `503` |
| `GET` | `/api/v1/memos/{id}/export.md` | UTF-8 Markdown deliverable rendered from frozen memo payload | `400`, `401`, `404` |
| `GET` | `/api/v1/screening/rules` | Returns allowlisted `configs/risk_checks.json` criteria | `401`, `503` |
| `POST` | `/api/v1/screening/numeric` | Deterministic `Decimal` threshold screen across `1–5` companies (`1` FY) | `400`, `401`, `403`, `503` |
| `POST` | `/api/v1/screening/disclosure` | Sequential opt-in `Item 1A` disclosure drill-down (`1–2` companies, `1` topic) | `400`, `401`, `403`, `422`, `429`, `503` |
| `GET` | `/api/v1/evaluations` | Discovers `reports/` & `docs/evaluation_artifacts/` with `snapshot_match` provenance | `401`, `404` |

---

## 3. Provenance & Security Controls

- **Session Auth, CSRF & Owner Isolation**: Passwords hash with Argon2id (`argon2-cffi`); opaque session tokens store only SHA-256 hashes in `sessions`; cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` when HTTPS; mutations validate trusted `Origin` and session-bound `X-CSRF-Token`. Private conversations, messages, watchlists, memos, memo items and provenance caches are owner-scoped; foreign resources are not exposed.
- **Server-verified memo attachment**: `POST /api/v1/memos` and `POST /api/v1/memos/{id}/items` never accept raw numbers, statuses, or quote text from the browser. Analytics items recompute directly from `FactStore`; query and screening items look up server-cached `request_id`/`screening_id` owned by the same user and require identical `snapshot_id`, `snapshot_fingerprint`, `dataset_kind`, and subset scope.
- **Strict `doc_id` Isolation**: `POST /api/v1/filings/query` rejects conflicting cross-company/year questions, blocks cross-filing `revenue_growth_pct`, filters `Retriever.search()` by `doc_id`, and verifies every cited chunk/fact ID matches `doc_id`.
- **Allowlisted Screening Rules**: Thresholds validate finite bounds (`min_threshold..max_threshold`), never allowing dynamic SQL or code execution.
- **Restricted CORS & Concurrency Mutex**: `allow_methods=["GET", "POST", "PATCH", "DELETE"]`; non-blocking `Lock()` limits overlapping analysis work via `HTTP 429`.
