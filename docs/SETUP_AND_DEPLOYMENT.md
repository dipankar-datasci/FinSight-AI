# Setup and deployment

All commands assume the repository root. Python 3.12 and Node.js 22 are recommended for native execution; Docker Compose is sufficient for the bundled demo. Use the base install before optional ML dependencies. No paid model API is required.

## Local native setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pip check

if (-not (Test-Path .env)) { Copy-Item .env.example .env }

python -m finsight demo-init --snapshot demo
python -m finsight validate --snapshot demo

Push-Location frontend
npm ci
node --test
npm run build
Pop-Location

$env:FINSIGHT_HOME = "data"
$env:FINSIGHT_SNAPSHOT = "demo"
$env:FINSIGHT_BACKEND = "rules"
$env:FINSIGHT_RERANKER = "lexical"
$env:FINSIGHT_ALLOW_GUEST = "1"
$env:FINSIGHT_ALLOW_REGISTRATION = "0"
$env:FINSIGHT_COOKIE_SECURE = "0"
$env:FINSIGHT_CORS_ORIGINS = "http://127.0.0.1:8000"
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and select **Explore as Guest**. The built React UI is served by FastAPI. The synthetic fixture requires no PyTorch, BGE or Ollama. Use `python -m pytest -q` for backend tests.

For frontend development, `npm run dev` in `frontend/` runs the Vite development server; follow the proxy configuration in `frontend/vite.config.js` and keep exact allowed origins in `FINSIGHT_CORS_ORIGINS`.

## SEC snapshot and optional models

The existing virtual environment may be reused. Install a compatible CPU PyTorch build and ML dependencies:

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ml.txt
python -m pip check
```

Prepare or copy `data/sec_five_fy22_24` according to [Data pipeline](DATA_PIPELINE.md). The real BGE index needs ML dependencies even when using the rules backend. Models can download on first neural query, so allow time and network access for initialization.

```powershell
python -m finsight validate --snapshot sec_five_fy22_24

$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "rules"
$env:FINSIGHT_RERANKER = "lexical"
$env:FINSIGHT_QUERY_ROUTER = "semantic"
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

An optional Ollama backend uses a local service: install Ollama separately, run `ollama pull qwen2.5:3b`, and set `FINSIGHT_BACKEND=ollama` and `FINSIGHT_OLLAMA_MODEL=qwen2.5:3b`. The Hugging Face backend is an optional experiment; use compatible acceleration/quantization dependencies and suitable hardware. Neither option is necessary for the verified rules release.

## Docker Compose

### Self-contained synthetic demo

```powershell
$env:FINSIGHT_SNAPSHOT = "demo"
$env:FINSIGHT_BACKEND = "rules"
$env:INSTALL_ML = "false"
$env:FINSIGHT_ALLOW_GUEST = "1"
$env:FINSIGHT_ALLOW_REGISTRATION = "0"
$env:FINSIGHT_COOKIE_SECURE = "0"
$env:FINSIGHT_DOCKER_PORT = "8002"
$env:FINSIGHT_CORS_ORIGINS = "http://127.0.0.1:8002"

docker compose -p finsight-demo up -d --build
docker compose -p finsight-demo ps
Invoke-RestMethod http://127.0.0.1:8002/live
Invoke-RestMethod http://127.0.0.1:8002/health
```

The Dockerfile generates a fresh synthetic fixture and measured fixture report. The named data and app-data volumes are distinct. The default report directory is `/app/bundled_reports`. Open http://127.0.0.1:8002 to explore the demo.

### Real SEC data (local)

Use an existing validated snapshot under `data/`. Use the SEC override to bind-mount data read-only and provide a model cache. Build with ML enabled; the image and neural model need more disk and RAM than the synthetic demo.

```powershell
$env:INSTALL_ML = "true"
$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "rules"
$env:FINSIGHT_DOCKER_PORT = "8003"
$env:FINSIGHT_CORS_ORIGINS = "http://127.0.0.1:8003"
$env:FINSIGHT_DOCKER_REPORTS_DIR = "/app/reports"

docker compose -p finsight-sec -f compose.yaml -f compose.sec.yaml up -d --build
docker compose -p finsight-sec -f compose.yaml -f compose.sec.yaml ps
Invoke-RestMethod http://127.0.0.1:8003/health
```

This configuration mounts host `reports/` read-only. Generate SEC evaluation runs there (see [Evaluation](EVALUATION.md)) or copy the archived run directories with their original metrics/config files into host report directories named `archived_five_company_development_final`, `archived_five_company_frozen_initial` and `archived_five_company_challenge_regression_final`. These names are recognized by report discovery. The Docker image does not currently bundle the historical SEC reports or real SEC snapshot. Use separate Compose project names to keep local demo and SEC workspaces separate.

Stop a deployment with the corresponding `docker compose -p <name> ... stop` command. Do not use `down -v` unless you intend to delete named volumes.

## Configuration

Set environment variables or use the ignored `.env` template. Never commit real contact details, credentials, application SQLite files or private trace logs.

| Variable | Purpose |
|---|---|
| `SEC_USER_AGENT` | Real contact identity for SEC ingestion only |
| `FINSIGHT_HOME`, `FINSIGHT_SNAPSHOT` | Dataset parent and active snapshot |
| `FINSIGHT_APP_DB` | Separate writable application database; default `app_data/finsight.sqlite` |
| `FINSIGHT_BACKEND` | `rules` (default), `ollama` or `hf` |
| `FINSIGHT_QUERY_ROUTER` | `semantic` (default) or historical `legacy` |
| `FINSIGHT_RERANKER` | `lexical` (default) or `bge` |
| `FINSIGHT_DEVICE`, `FINSIGHT_TOP_K` | Compute device (CPU default) and retrieval count (4 default) |
| `FINSIGHT_USE_FAISS` | Opt-in exact native index support; not required for NumPy search |
| `FINSIGHT_BGE_REVISION`, `FINSIGHT_RERANK_REVISION`, `FINSIGHT_HF_REVISION` | Optional model revision pins |
| `FINSIGHT_ALLOW_REGISTRATION` | Defaults to enabled locally; disable for a bounded public demo |
| `FINSIGHT_ALLOW_GUEST` | Defaults to disabled; enable explicitly for temporary guest access |
| `FINSIGHT_COOKIE_SECURE` | Use `1` for HTTPS and `0` only for loopback HTTP; unset/blank uses scheme detection |
| `FINSIGHT_CORS_ORIGINS` | Exact allowed browser origins, comma-separated; no wildcard |
| `FINSIGHT_REPORTS_DIR`, `FINSIGHT_EVAL_REPORT` | Optional report directory / explicit metrics-file override |
| `FINSIGHT_TRACE_DIR` | Optional private disk trace path; leave blank to disable |
| `FINSIGHT_DEMO_EMAIL`, `FINSIGHT_DEMO_PASSWORD` | Optional environment-provisioned account; leave blank when unnecessary |

For Compose, use `FINSIGHT_DOCKER_PORT`, `FINSIGHT_DOCKER_REPORTS_DIR` and `FINSIGHT_DOCKER_TRACE_DIR` to configure the host port and in-container paths. See `compose.yaml` for the complete mapping.

## Health and troubleshooting

- `GET /live`: process liveness regardless of dataset availability.
- `GET /health`: metadata, required artifacts, risk rules and runtime dependency readiness; HTTP 503 when incomplete. Engine/model loading is lazy.
- Run `finsight validate` for structural verification; then execute a numeric and a narrative smoke query for the real corpus.
- HTTP 401 before guest/login is normal. For CSRF/origin failures, use the correct same-origin URL and check cookie/CORS configuration.
- HTTP 429 indicates a traffic, guest, password or analysis budget was reached. Respect Retry-After when supplied.
- For missing SEC evaluation results, verify the report directory, run configuration and active dataset. The UI does not silently treat fictional metrics as SEC results.

## Public deployment requirements

A complete deployment needs a running Python backend, not just hosted Vite static files. Do not expose the local Compose loopback service directly to the internet. Use HTTPS, exact allowed origins, secure cookies, disabled open registration, an isolated writable demo database, bounded guest access, disabled disk traces, and provider-level ingress/connection limits. Keep one worker for this design; monitor resource usage and verify behavior from a separate browser session. Public hosting is a separate deployment step and has not been verified by the local smoke tests.

### Guest and HTTP guard limits

Guest sessions expire after two hours without sliding renewal. Each guest has 60 authenticated write/research attempts (excluding logout); reads/exports remain available until expiry. Failed authenticated/CSRF-valid writes may count. At most 20 guest accounts may be issued within overlapping lifetimes, even after logout or restart. Expired guest data is cleaned on application startup or later guest issuance after a one-hour grace period, not immediately.

The API limits request bodies to 64 KiB, request targets to 4 KiB, body reads to 10 seconds, global traffic to 300 API attempts/minute and each peer to 120/minute. Guest entry has four attempts per peer per 15 minutes; password login/registration has 12 per peer and 30 globally per minute. At most 16 API operations and two password operations can be simultaneous. The analysis lock and persistent SQLite guest budgets are distinct. In-memory counters reset on restart and are not distributed. Trust forwarded client headers only from known proxies. Health probes and static assets are outside API rate budgets.

Guest sessions are temporary research workspaces; they are not a privacy or deletion guarantee. Do not enter personal or confidential information.
