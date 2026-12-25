# Local deployment and optional cloud

## Verification status

Real-data local React/FastAPI smoke checks have been reported complete (see [LOCAL_APPLICATION_TEST_REPORT.md](LOCAL_APPLICATION_TEST_REPORT.md)). Initial GitHub upload is reported complete (664d08e on main); GitHub Actions and Docker/cloud deployment remain unverified; these deployment instructions describe planned procedures. See [PROJECT_STATUS.md](../PROJECT_STATUS.md).
Use the selected local model and actual evaluated reranker rather than generic
defaults. No public real-data deployment has been verified.

## Docker (CPU fixture)

Install Docker Desktop on Windows, ensure it is running. From project root:
```powershell
docker compose build
docker compose up -d
docker compose ps
docker compose logs finsight
```
Open http://127.0.0.1:8000; the same container serves frontend and API. The image contains a fictional offline `demo` snapshot, and Compose's initially empty `finsight_data` named volume is populated from it automatically. No private env file is baked into the image. Stop with `docker compose down`; use `docker compose down -v` only when you intentionally want to discard the local named volume.

To run a prepared real SEC snapshot, change the data-volume line in `compose.yaml` from `finsight_data:/app/data` to `./data:/app/data`. That bind mount replaces the bundled fixture, so ensure the selected `FINSIGHT_SNAPSHOT` already exists under `data/` before starting the container.

## Real semantic index + host LLM

Prepare the SEC snapshot and BGE index locally first. Container defaults to minimal dependencies. To load a BGE index and reranker in the CPU container, set:
```powershell
$env:INSTALL_ML="true"
$env:FINSIGHT_SNAPSHOT="sec_fy22_24"
$env:FINSIGHT_BACKEND="ollama"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_RERANKER="lexical" # Selected local benchmark configuration
$env:FINSIGHT_QUERY_ROUTER="semantic" # Only after real-data upgrade acceptance
docker compose build
docker compose up -d
```
This downloads CPU Torch and model libraries; first model load may download weights into the container cache. Ensure host Ollama is running, model downloaded, and accessible from Docker Desktop at host.docker.internal. Configure FINSIGHT_DOCKER_OLLAMA_URL as needed; do not expose the unauthenticated inference endpoint publicly. If host networking/firewall prevents reachability, use native local setup rather than weakening security. Only loopback port 8000 exposed by Compose. Container starts even if data absent; /health reports setup_required. No cloud credentials required.

Docker CLI was not available in the authoring environment, so container builds have not been executed here; run the commands and check results on your machine before claiming Docker deployment.

## GitHub workflow

Human actions: start from the current local project root, check repository
status, inspect files and create/authenticate the intended remote. Do not
publish raw benchmark predictions, contact details or API keys.

### Preflight

```powershell
cd D:\FinSight-AI
git --version
git status --short --branch
git remote -v
```

If Git is missing, install Git for Windows and restart the terminal. If this
folder is not a repository, initialize it with `git init -b main` and create
an empty GitHub repository (do not initialize it with another README/license).
If it is already a repository, inspect the branch, tracked files and configured
remote instead; do not blindly reinitialize, rename branches or replace
origin. Review remote URLs privately; never post credentials embedded in URLs.

### Audit before staging

```powershell
Get-Content .gitignore
git status --short --untracked-files=all
git ls-files
git check-ignore -v -- .env data/sec_fy22_24/manifest.json reports/sec_test_qwen3b_lexical_v2/metrics.json frontend/node_modules/ frontend/dist/
```

Keep .env and all actual secret files, raw SEC artifacts and eval records,
SQLite/index/vectors, models, logs, venvs, node_modules, dist, patch ZIPs and
local backups outside Git. The existing ignore file covers standard generated
locations, not arbitrary backups or all possible credential filenames. Add
specific exclusions for any extra local paths before staging. Git ignores do
not automatically remove previously tracked files: check tracked paths and
history, and resolve any accidental secret exposure before publication.
Keep .env.example with placeholders, never real identifying contact details.
Store compact audited measured summaries in docs; actual generated reports
remain local unless explicitly reviewed for publication. Never force-add ignored
data or secrets.

### New empty repository (only after audit)

Stage intended source/configuration/documentation paths explicitly (check
each exists in your project; omit any absent paths):

```powershell
git add -- .gitignore .dockerignore .env.example .github README.md PROJECT_STATUS.md CHANGELOG.md LICENSE Dockerfile compose.yaml pyproject.toml requirements*.txt configs docs frontend/src frontend/index.html frontend/package.json frontend/package-lock.json frontend/vite.config.js src tests notebooks data/.gitkeep reports/.gitkeep reports/SMOKE_TEST.md
git status --short
git diff --cached --stat
git diff --cached
```

Inspect staged content; remove anything unintended from the index before commit.
Do not share full diffs containing secrets. For a pre-existing repository, stage
intended modifications selectively and follow its current branch/remote strategy.
Then, for a new repository on main:

```powershell
git commit -m "Implement FinSight AI financial research platform"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

Replace placeholders with your actual remote; authenticate through the Git
credential flow when prompted. Never paste tokens into chat or commit files
containing them. For an existing remote, inspect history before first push and
do not force push. Record commit with `git log -1 --oneline` and confirm GitHub
shows the expected source files. The supplied Actions workflow runs Python
fixture tests/validation, React build and Docker build. Check and record the
actual Actions result; it has not yet been run on the user's remote.

## Optional EC2/ECR

Only after the local demo works. An EC2 instance with Docker can run the container, but model memory and inference speed may be problematic on small free-tier machines. AWS billing/eligibility and network/storage fees change. Do not assume public hosting or GPU is free. Configure budgets, restrictive firewall, authentication, HTTPS and no public model endpoint; avoid secrets in images/commits. If deploying purely a CPU fixture, label it as such. For actual use locally, a tested local GPU demo and short recorded walkthrough are enough.

Do not use Colab as persistent backend hosting.

Run [Chapter 18A](QUERY_ROBUSTNESS.md) before deployment. Keep validated settings and record Docker/cloud results in [DEVELOPMENT_JOURNAL.md](../DEVELOPMENT_JOURNAL.md).
