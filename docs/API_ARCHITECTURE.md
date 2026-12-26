# Backend API Architecture

FinSight AI serves both its REST API and the compiled React single-page application from a single FastAPI server (`src/finsight/api.py`).

---

## 1. Request Lifecycle & Concurrency Model

```mermaid
sequenceDiagram
    participant UI as React Frontend
    participant CORS as CORS Middleware
    participant API as FastAPI Router (api.py)
    participant Lock as Single-Flight Lock
    participant FS as FactStore / Reports
    participant Eng as LangGraph Engine

    UI->>CORS: GET /api/v1/analytics?tickers=AAPL,MSFT
    CORS->>API: Origin allowed?
    API->>FS: Validate ticker/metric allowlists & load SQLite
    FS-->>API: Verified facts + Decimal ratios
    API-->>UI: 200 OK JSON (rows, calculations, citations)

    UI->>CORS: POST /api/v1/query (question, tickers, years, mode)
    CORS->>API: Validate Pydantic Query (extra="forbid")
    API->>Lock: acquire(blocking=False)
    alt Busy (another query running on CPU)
        API-->>UI: 429 Too Many Requests
    else Acquired
        API->>Eng: Lazy-load & invoke Engine.query()
        Eng-->>API: Grounded answer + trace + latency
        API->>Lock: release()
        API-->>UI: 200 OK JSON
    end
```

---

## 2. Endpoints Specification

| Method | Endpoint | Purpose | Success Code | Error Codes |
|---|---|---|---|---|
| `GET` | `/health` | Readiness check, snapshot status, active backend/reranker/router | `200` | — |
| `GET` | `/api/v1/universe` | Issuers, fiscal years, `doc_id`, EDGAR URLs, chunk/fact counts, metric allowlist | `200` | `503` (missing/corrupt snapshot) |
| `GET` | `/api/v1/analytics` | Multi-company XBRL & Decimal ratio matrix, calculation formulas, citations | `200` | `400` (invalid ticker/metric or `> 5` tickers), `503` |
| `POST` | `/api/v1/query` | Execute Agentic RAG or retrieval-baseline pipeline (`agentic`, `reranked`, `hybrid`, `dense`, `sparse`) | `200` | `422` (Pydantic validation), `429` (busy), `503` |
| `GET` | `/api/v1/evaluations` | Auto-discovers answer benchmarks & routing suites under `reports/`; supports `?report_id=` | `200` | `404` (unknown or routing-only `report_id`) |
| `GET` | `/*` | Serves compiled `frontend/dist` static UI when present | `200` | `404` |

---

## 3. Request & Response Schemas

### `POST /api/v1/query` Request (`schemas.Query`)
```json
{
  "question": "Compare operating margin and net income for AAPL and MSFT in FY2024.",
  "tickers": ["AAPL", "MSFT"],
  "fiscal_years": [2024],
  "mode": "agentic"
}
```
- `extra="forbid"` rejects undocumented JSON keys.
- `question`: `min_length=3, max_length=1000`.
- `tickers`: optional list (`max_length=5`); auto-detected if mentioned in `question`.
- `fiscal_years`: optional list (`max_length=5`, `2000–2030`); auto-detected if mentioned in `question`.
- `mode`: `"agentic" | "reranked" | "hybrid" | "dense" | "sparse"`.

### `POST /api/v1/query` Key Response Fields
- `status`: `"answered" | "partial" | "clarification_needed" | "unsupported" | "insufficient_evidence"`.
- `scope`: `{"tickers": [...], "fiscal_years": [...]}`.
- `intent`: `"numeric" | "narrative" | "mixed" | "risk_delta" | null`.
- `table`: structured numeric cells (`ticker`, `fiscal_year`, `metric`, `value`, `unit`, `status`, `period_end`, `tag`, `reason`, `evidence_ids`).
- `calculations`: Python `Decimal` formula lineage (`id`, `metric`, `ticker`, `fiscal_year`, `formula`, `value`, `unit`, `inputs`).
- `claims`: verbatim source excerpts with `evidence_ids`, `ticker`, and `fiscal_year`.
- `risk_comparison`: side-by-side earlier vs later fiscal-year quotes with qualification notice.
- `citations`: full evidence records (`id`, `kind`, `ticker`, `fiscal_year`, `section`, `source_url`, `text`).
- `trace` & `duration_ms`: node-by-node execution timings and routing metadata for UI transparency.

---

## 4. Security Controls

- **Allowlisted Evaluation Discovery**: `GET /api/v1/evaluations` scans only valid `run_config.json` + `metrics.json` directories inside `FINSIGHT_REPORTS_DIR` (`reports/`), preventing path traversal via `?report_id=`.
- **Bounded Concurrency**: Non-blocking mutex (`threading.Lock`) protects an 8 GB CPU host from concurrent Ollama OOM crashes (`HTTP 429`).
- **Restricted CORS**: `FINSIGHT_CORS_ORIGINS` defaults strictly to `http://localhost:5173,http://127.0.0.1:5173` with `allow_credentials=False` and `allow_methods=["GET", "POST"]`.
- **Sanitized Errors**: Unexpected internal exceptions log server-side stack traces via Python `logging` and return a concise `HTTP 503` without leaking filesystem internals.
