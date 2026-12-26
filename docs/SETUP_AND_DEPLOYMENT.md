# Setup, Local Execution & Deployment Guide

This guide covers cloning the repository, configuring CPU/GPU environments, running the full-stack application locally on Windows or Linux, and deploying with Docker.

---

## 1. Prerequisites

- **Python**: 3.12+
- **Node.js**: 20+ (only required when rebuilding `frontend/dist`)
- **Ollama** *(recommended for local LLM narrative & paraphrase disambiguation)*: install from https://ollama.com and pull `qwen2.5:3b`:
  ```bash
  ollama pull qwen2.5:3b
  ```
- **Hardware**: Tested on an Intel Core i3-10110U laptop with 8 GB RAM (CPU-only execution).

---

## 2. Local Installation (Windows PowerShell)

```powershell
git clone <your-repo-url> FinSight-AI
cd FinSight-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Core API, LangGraph, FastAPI, Pydantic, pytest
pip install -r requirements.txt -r requirements-dev.txt

# Optional ML stack (BAAI/bge-small-en-v1.5 embeddings & optional cross-encoder)
pip install -r requirements-ml.txt

# Copy environment template
Copy-Item .env.example .env
```

### Environment Variables (`.env`)

| Variable | Default | Description |
|---|---|---|
| `SEC_USER_AGENT` | *(empty)* | Required only when ingesting fresh filings from SEC EDGAR (`Name email@domain.com`) |
| `FINSIGHT_HOME` | `data` | Root directory containing snapshot folders |
| `FINSIGHT_SNAPSHOT` | `demo` | Active snapshot (`demo`, `sec_fy22_24`, or `sec_five_fy22_24`) |
| `FINSIGHT_BACKEND` | `rules` | Inference backend (`rules`, `ollama`, or `hf`) |
| `FINSIGHT_OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama server URL |
| `FINSIGHT_OLLAMA_MODEL` | `qwen2.5:3b` | Ollama model tag (`qwen2.5:3b` fits 8 GB RAM cleanly) |
| `FINSIGHT_QUERY_ROUTER` | `semantic` | Default Unified Hybrid Router (`legacy` reproduces baseline routing) |
| `FINSIGHT_RERANKER` | `lexical` | Reranker mode (`lexical` fast CPU default, or `bge`) |
| `FINSIGHT_DEVICE` | `cpu` | PyTorch device (`cpu` or `cuda`) |
| `FINSIGHT_TOP_K` | `4` | Retrieved evidence chunks per query |
| `FINSIGHT_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend dev origins |

---

## 3. Running Locally (CPU Mode)

### Option A: Quick Synthetic Demo (No Ollama or SEC Download Required)
```powershell
python -m finsight demo-init --snapshot demo
python -m finsight validate --snapshot demo
uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

### Option B: Real SEC 5-Company Snapshot with Local Ollama
```powershell
$env:FINSIGHT_SNAPSHOT = "sec_five_fy22_24"
$env:FINSIGHT_BACKEND = "ollama"
$env:FINSIGHT_OLLAMA_MODEL = "qwen2.5:3b"
$env:FINSIGHT_QUERY_ROUTER = "semantic"
uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` to access the compiled React UI served directly by FastAPI.

### Frontend Development Mode (Hot Reload)
```powershell
cd frontend
npm install
npm run dev     # Starts Vite on http://127.0.0.1:5173 (proxies /api and /health to :8000)
npm run build   # Builds production bundle into frontend/dist/
```

---

## 4. Building a Fresh SEC Snapshot (Optional)

> **Note**: Pre-built snapshots (`sec_fy22_24`, `sec_five_fy22_24`) already include `vectors.npy` and `facts.sqlite`. Only run ingestion if creating a custom universe.

```powershell
$env:SEC_USER_AGENT = "FinSightResearch your.email@example.com"
python -m finsight ingest --snapshot sec_custom --tickers AAPL MSFT --years 2022 2023 2024
python -m finsight parse --snapshot sec_custom
python -m finsight normalize-facts --snapshot sec_custom --balance-sheet-reviews configs/reviewed_balance_sheets.json
python -m finsight build-index --snapshot sec_custom --embedding bge --device cpu
python -m finsight validate --snapshot sec_custom
```

---

## 5. Docker & Docker Compose Deployment

FinSight includes a multi-stage `Dockerfile` (builds `frontend/dist` with Node 22 and packages Python 3.12 Slim) and `compose.yaml`:

```powershell
# Lightweight rules/demo container
docker compose up --build

# With local Ollama on host machine + mounted SEC snapshot
$env:FINSIGHT_BACKEND = "ollama"
$env:FINSIGHT_QUERY_ROUTER = "semantic"
docker compose up --build
```

> **Deployment Readiness vs Verified Cloud Deployment**: The container build, health check (`GET /health`), and Compose configuration are structured for local/containerized deployment; FinSight is **not** hosted on a public cloud URL by default so it incurs zero recurring hosting or LLM API costs.

---

## 6. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Ollama `404 Client Error` on `/api/chat` | `FINSIGHT_OLLAMA_MODEL` points to an unpulled tag (e.g. `qwen2.5:7b`) | Run `ollama list`, pull `qwen2.5:3b`, and set `FINSIGHT_OLLAMA_MODEL=qwen2.5:3b` in `.env` |
| `HTTP 429` from `/api/v1/query` | Single-flight lock active while previous CPU inference finishes | Wait for active query to complete (protects 8 GB hosts from OOM) |
| `503 Snapshot ... missing` | `FINSIGHT_SNAPSHOT` points to an uninitialized directory | Run `python -m finsight demo-init --snapshot demo` or point `FINSIGHT_SNAPSHOT` to `sec_five_fy22_24` |
| `bge` load slow on startup | First query loads `BAAI/bge-small-en-v1.5` weights onto CPU (~1–2s) | Warm up once via `/api/v1/query` or use `embedding="hash"` in unit tests |
