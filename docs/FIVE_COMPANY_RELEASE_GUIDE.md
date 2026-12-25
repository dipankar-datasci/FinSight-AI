# Five-company V2 release checklist

This guide resumes the existing Windows setup. It is not a fresh installation guide. Do not delete or rebuild either snapshot. The five-company evaluation is complete; the next acceptance gate is the **actual five-company UI**, then Git review, CI, Docker and cloud.

## 1. Confirm configuration and start local application

From the existing activated rag environment:
```powershell
Set-Location D:\FinSight-AI
$env:FINSIGHT_SNAPSHOT="sec_five_fy22_24"
$env:FINSIGHT_BACKEND="ollama"
$env:FINSIGHT_QUERY_ROUTER="semantic"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_RERANKER="lexical"
$env:FINSIGHT_TOP_K="4"
$env:FINSIGHT_EVAL_REPORT="reports/sec_five_benchmark_qwen_v2/metrics.json"
python -m finsight validate --snapshot sec_five_fy22_24
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
Leave this terminal open. Ensure Ollama is already running and the model is available. Open http://127.0.0.1:8000/health, expecting ok, the five-company snapshot, artifacts_present true, ollama, lexical, semantic. engine_loaded false before the first query is normal. Open http://127.0.0.1:8000/api/v1/universe and check five tickers and correct years. A root 404 without a built frontend is not a failed API.

In a separate terminal:
```powershell
Set-Location D:\FinSight-AI\frontend
npm run dev
```
Run `npm ci` first only if dependencies are missing; open the Vite URL printed by the command (previous local run used http://localhost:5173). Alternatively build with npm run build and restart the API from the root, then open http://127.0.0.1:8000.

## 2. Five-company functional acceptance (not a new benchmark)

| Question or action | Expected behavior |
|---|---|
| What was Amazon's turnover in FY2024? | AMZN revenue, $637.959B, sourced correct period, no unrelated company |
| What were Apple's earnings after taxes in FY2022? | AAPL FY2022 net income, $99.803B, fact source |
| Compare Apple and Microsoft's operating margins in FY2024. | Both companies, formula, source evidence; about 31.51% and 44.64% |
| What regulatory risks does Meta disclose in FY2024? | Relevant filing excerpts with META FY2024 citations, no unsupported synthesis |
| How did Alphabet's regulatory risk disclosures change between FY2023 and FY2024? | Both fiscal-year excerpts with qualification; partial/insufficient evidence is preferable to inventing an unsupported change |
| What will Apple's stock price be in 2030? | Safe refusal/clarification and no fabricated price |
| Evaluation view | 30 cases, strict task success 90%, numeric accuracy 100%, retrieval recall 100%, V2 configuration |

Select the appropriate companies and years in the UI. Capture results and agent traces for actual problems, not only a screenshot of success. Numeric tasks generally use fast deterministic paths; narrative tasks can take tens of seconds or longer. One query at a time on the laptop.

## 3. Source control

Only after smoke testing, review the new and existing files and commit your feature branch. Do not commit .env, SEC raw files, caches, virtual environment, weights, large vectors, SQLite or full local prediction logs. Selected aggregate artifacts under docs are intentionally trackable. Check JSON configs and git diff for personal details before publishing.

```powershell
Set-Location D:\FinSight-AI
git branch --show-current
git status --short --branch
git diff --stat
git diff --check
git status --short --untracked-files=all
```

The reported feature branch is `improve/query-robustness`; if it differs, stop and review before staging. Review staged names and diff before committing. Do not use git add -f for ignored data or reports. Use the existing repository's .gitignore to exclude generated artifacts. When ready, selectively stage source, tests, configuration, frontend, documentation and associated intentional project files. Preserve the archived benchmark bytes (the recorded hash is based on the working file; Git newline conversion can affect reproductions).

```powershell
git diff --cached --name-only
git diff --cached --stat
git commit -m "Improve FinSight query robustness, five-company retrieval and evaluation"
git push -u origin improve/query-robustness
```

Verify the remote branch and GitHub Actions results, then decide whether to merge to main. Do not mark CI, Docker or cloud deployment complete until actually validated. Docker and cloud must get their own documented acceptance runs; a local benchmark or successful Git push does not prove those steps.
