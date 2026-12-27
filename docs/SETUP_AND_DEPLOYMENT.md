# Setup, Local Execution & Deployment Guide

This guide covers cloning, local CPU execution, application persistence (`app_data/`), and Docker deployment.

---

## 1. Prerequisites

- **Python**: 3.12+
- **Node.js**: 20+ (to rebuild `frontend/dist`)
- **Ollama**: https://ollama.com (`ollama pull qwen2.5:3b`)
- **Hardware**: Verified on dual-core CPU laptop with 8 GB RAM (`FINSIGHT_DEVICE=cpu`).

---

## 2. Local Installation (Windows PowerShell)

```powershell
git clone https://github.com/dipankar-datasci/FinSight-AI.git
cd FinSight-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt -r requirements-dev.txt
pip install -r requirements-ml.txt

Copy-Item .env.example .env
```

### Environment Variables (`.env`)

| Variable | Default | Description |
|---|---|---|
| `SEC_USER_AGENT` | *(empty)* | Required only when ingesting fresh filings from SEC EDGAR |
| `FINSIGHT_HOME` | `data` | Root directory containing read-only snapshots |
| `FINSIGHT_SNAPSHOT` | `demo` | Active snapshot (`demo`, `sec_fy22_24`, or `sec_five_fy22_24`) |
| `FINSIGHT_APP_DB` | `app_data/finsight.sqlite` | Separate writable SQLite DB for users, sessions, chats, watchlists, memos, and provenance cache |
| `FINSIGHT_ALLOW_REGISTRATION` | `1` | Allow self-service signup (`0` disables open registration on remote demos) |
| `FINSIGHT_ALLOW_GUEST` | `0` | Enable isolated temporary guest workspaces for an intentional demo |
| `FINSIGHT_COOKIE_SECURE` | *(auto)* | Set `true` behind HTTPS reverse proxy; leave empty for local loopback HTTP |
| `FINSIGHT_DEMO_EMAIL` | *(empty)* | Optional env-provisioned demo account email (never hardcode passwords in Git) |
| `FINSIGHT_DEMO_PASSWORD` | *(empty)* | Password for optional env-provisioned demo account (`>= 8` characters) |
| `FINSIGHT_BACKEND` | `rules` | Inference backend (`rules`, `ollama`, or `hf`) |
| `FINSIGHT_OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama server URL |
| `FINSIGHT_OLLAMA_MODEL` | `qwen2.5:3b` | Ollama model tag |
| `FINSIGHT_QUERY_ROUTER` | `semantic` | Default Unified Hybrid Router (`legacy` reproduces baseline routing) |
| `FINSIGHT_RERANKER` | `lexical` | Fast CPU lexical reranker (`bge` optional cross-encoder) |
| `FINSIGHT_DEVICE` | `cpu` | Device (`cpu` or `cuda`) |
| `FINSIGHT_TOP_K` | `4` | Evidence chunks retrieved per query |

---

## 3. Running Locally

```powershell
# 1. Pull Ollama model & verify snapshot
ollama pull qwen2.5:3b
python -m finsight validate --snapshot sec_five_fy22_24

# 2. Build frontend production bundle (optional if dist/ already exists)
Push-Location frontend; npm ci; npm run build; Pop-Location

# 3. Run FastAPI (serves API + compiled UI on http://127.0.0.1:8000)
$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "ollama"
$env:FINSIGHT_OLLAMA_MODEL = "qwen2.5:3b"
$env:FINSIGHT_QUERY_ROUTER = "semantic"
uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

---

## 4. Docker & Compose Deployment

`compose.yaml` mounts persistent volumes for snapshot data (`finsight_data:/app/data`), persistent user watchlists & memos (`finsight_app_data:/app/app_data` via `FINSIGHT_APP_DB`), and read-only `reports/`:

```powershell
# Lightweight demo container
$env:FINSIGHT_SNAPSHOT = "demo"
$env:FINSIGHT_BACKEND = "rules"
docker compose up --build
```

The image includes the risk-rule configuration and a fresh synthetic fixture benchmark under `/app/bundled_reports`. Compose defaults to that benchmark directory; set `FINSIGHT_DOCKER_REPORTS_DIR=/app/reports` to browse your read-only host benchmark reports instead.

For real SEC snapshots (`sec_five_fy22_24`), build with `INSTALL_ML=true`, bind-mount your prepared `./data:/app/data:ro`, set `FINSIGHT_SNAPSHOT=sec_five_fy22_24`, and choose `FINSIGHT_BACKEND=rules` or configure Ollama at `host.docker.internal:11434`. The BGE index requires the ML dependencies even with the rules backend. The model may need to be downloaded on first analysis.

`GET /live` checks process liveness. `GET /health` returns HTTP 503 if required artifacts, metadata, risk rules or configured ML dependencies are missing/invalid. It does not load models or perform full integrity verification; run `finsight validate` and a smoke query separately. API disk trace logging is disabled by default; if needed, configure a private writable directory outside the dataset using `FINSIGHT_TRACE_DIR` (or `FINSIGHT_DOCKER_TRACE_DIR` in Compose). Trace files can contain research questions.

> Validate each deployment with a fresh container build and smoke test. Default Compose serving binds to `127.0.0.1` loopback (host port configurable via `FINSIGHT_DOCKER_PORT`); protect non-local deployments behind HTTPS/authentication.


### Optional recruiter guest access

For local smoke testing, enable `FINSIGHT_ALLOW_GUEST=1` and set
`FINSIGHT_ALLOW_REGISTRATION=0`. The login screen offers **Explore as Guest**
without email or password. Each browser session owns its own temporary
conversations, watchlists, memos and cached research. Existing registered users
retain their accounts.

Guest sessions expire after two hours (absolute; activity does not extend them).
Each allows 60 authenticated state-changing/research request attempts, excluding
logout. Failed attempts that pass authentication and CSRF may also count. Reads
and exports remain available until expiration. At most 20 guest accounts may
be issued within their overlapping session lifetimes, even after logout or
application restart. Expired guest-owned data is removed on application startup
or a subsequent guest-session creation, after a one-hour grace period; it is
not an immediate deletion guarantee. Do not enter personal or confidential data.

For a public deployment use HTTPS, secure cookies, an isolated demo database,
disabled open registration, and no disk traces. Guest quotas and the application-level HTTP guard limit the workload, but do
not replace ingress protection, network and connection limits, or monitoring. Do not expose the local Compose
service directly to the internet.

### Single-worker public-demo request bounds

The API enforces a 64 KiB request-body limit, 4 KiB request-target limit, and
10-second body-read timeout before parsing. The process-local guard allows up
to 300 API request attempts per minute globally and 120 per client peer per
minute. Guest entry is capped at four attempts per peer per 15 minutes; password
login and registration share 12 attempts per peer per minute and 30 globally
per minute. The service admits at most 16 simultaneous API operations, including
at most two password-authentication operations. The existing single-flight
analysis lock and SQLite guest quotas remain separate protections. Requests
may receive HTTP 429 with a Retry-After header when the guard is full.

These fixed limits are conservative defaults for a single-worker portfolio
demo, not distributed or persistent rate limiting. In-memory counters reset on
process restart; guest issuance and action quotas remain in SQLite. A shared
reverse proxy may group visitors under one peer unless the server is configured
to trust that specific proxy. Configure forwarding only for known proxy
addresses; never trust arbitrary client forwarding headers. In remote HTTPS
hosting explicitly use `FINSIGHT_COOKIE_SECURE=1`, and configure
`FINSIGHT_CORS_ORIGINS` to the exact required origins (wildcards are rejected).
The health probes and static assets are outside the API traffic budgets.
Use provider-level ingress limits and monitoring for public access.
