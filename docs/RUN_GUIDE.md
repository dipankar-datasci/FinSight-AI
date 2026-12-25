# FinSight AI — A–Z manual run guide

<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## Current run path — five-company V2

For the already prepared snapshot `sec_five_fy22_24`, use the
[five-company release checklist](FIVE_COMPANY_RELEASE_GUIDE.md).
It specifies the current environment, correct V2 report, local five-company UI
checks and Git review. Do not repeat data ingestion, parsing, fact normalization
or indexing. The original three-company setup below is retained for reproducibility.


**Recommended order:** run the synthetic fixture first. Then build a single real filing, then the 3-company snapshot, then the neural models, then evaluation and deployment. Do not start everything at once.

## Resume an existing implementation

If you are already working on the real snapshot, use [PROJECT_STATUS.md](../PROJECT_STATUS.md)
and [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) to identify the next command. Do not
repeat the earlier setup/collection steps. The status tracker takes precedence
over this generic guide when recording current implementation progress. Back up
your existing files before applying a patch.

## Part 1 — install and verify Windows environment

Install Python 3.11/3.12, Git, VS Code, Node.js 22 LTS. Install Ollama from https://ollama.com/download if using a local LLM; Docker is optional. Verify:
```powershell
py -3.11 --version
git --version
node --version
npm --version
```
Use Explorer to extract the ZIP, open the inner FinSight-AI folder in VS Code. In Terminal > New Terminal verify `Get-Location` shows the project root (contains pyproject.toml). Run:
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pip check
python -m finsight --help
```
If PowerShell blocks activation, use Command Prompt and `.venv\Scripts\activate.bat`, or invoke `.venv\Scripts\python.exe` directly instead of changing global security settings. If you use Python 3.12 replace py -3.11 with py -3.12. Keep one environment per project.

## Part 2 — test the pipeline on fictional data

```powershell
python -m finsight demo-init --snapshot demo
python -m finsight validate --snapshot demo
python -m pytest -q
```
Expected structural counts: 9 synthetic filings, 81 selected canonical facts, 126 chunks with current parser. This is a generated fixture, not real company data. Inspect `data/demo/manifest.json`, `chunks.jsonl`, `facts.jsonl` and reports. Use the offline backend:
```powershell
python -m finsight ask --snapshot demo --backend rules --tickers ALP --years 2024 --question "What supply chain risks are disclosed?"
python -m finsight facts --snapshot demo --tickers ALP BRV --years 2023 2024 --metrics revenue revenue_growth_pct operating_margin_pct
python -m finsight ask --snapshot demo --backend rules --tickers ALP BRV --years 2023 2024 --question "Compare revenue growth and operating margin"
python -m finsight ask --snapshot demo --backend rules --tickers ALP --years 2023 2024 --question "How did supply chain risks change?"
python -m finsight ask --snapshot demo --backend rules --tickers ALP --years 2024 --question "Forecast tomorrow's stock price"
```
The last should return unsupported. Make a real API request after starting the server:
```powershell
$env:FINSIGHT_SNAPSHOT="demo"
$env:FINSIGHT_BACKEND="rules"
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs, or use another PowerShell terminal:
```powershell
$body = @{question="Compare revenue and supply chain risks";tickers=@("ALP");fiscal_years=@(2024);mode="agentic"} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/query -ContentType "application/json" -Body $body
```
Stop server with Ctrl+C.

## Part 3 — real SEC data ingestion

**You need the actual network and must comply with SEC access policy.** Set a real identifying contact; do not use example.com or a made-up email. The service does not require a paid LLM API key.
```powershell
Copy-Item .env.example .env
notepad .env
```
Edit SEC_USER_AGENT to your actual project name, name and contact email. The script rate-limits to about 1.5 requests/s and caches each download. The SEC fair-access limit is 10 requests/s; do not run multiple parallel downloaders. If blocked by 403, stop and inspect policy/network; do not bypass restrictions. A timeout can be retried later; existing raw files are reused.

Start with a one-filing snapshot:
```powershell
python -m finsight ingest --snapshot sec_pilot --tickers AAPL --years 2024
python -m finsight parse --snapshot sec_pilot
python -m finsight normalize-facts --snapshot sec_pilot
python -m finsight build-index --snapshot sec_pilot --embedding hash
python -m finsight validate --snapshot sec_pilot
python -m finsight facts --snapshot sec_pilot --tickers AAPL --years 2024 --metrics revenue operating_income operating_margin_pct
```
Open manifest and source URL. Inspect Item 1A, Item 7, Item 8 and the normalized revenue and operating income. Confirm exact reported period, tag definition, currency and accession. The hash index is intentionally temporary.

Expand after pilot:
```powershell
python -m finsight ingest --snapshot sec_fy22_24 --tickers AAPL MSFT GOOGL --years 2022 2023 2024
python -m finsight parse --snapshot sec_fy22_24
python -m finsight normalize-facts --snapshot sec_fy22_24
python -m finsight build-index --snapshot sec_fy22_24 --embedding hash
python -m finsight validate --snapshot sec_fy22_24
```
Check `parse_report.json` for missing expected sections and `facts_report.json` for missing/ambiguous facts. Do not silently treat missing as zero. If conflicting candidate tags exist, inspect the actual original financial statement and only then create an override file:
```json
{"ACTUAL-ACCESSION": {"revenue":"RevenueFromContractWithCustomerExcludingAssessedTax"}}
```
Then run `python -m finsight normalize-facts --snapshot sec_fy22_24 --overrides path/to/reviewed_overrides.json`. It will not choose a conflicting value within the same approved tag. Record your review and preserve original files.

To extend to five companies, create a new snapshot, not overwrite the original:
```powershell
python -m finsight ingest --snapshot sec_five --tickers AAPL MSFT GOOGL AMZN META --years 2022 2023 2024
```
Repeat parse, normalize, build-index and validate. Real filing markup and tag mappings can differ; review each company and year before use.

## Part 4 — pretrained semantic embeddings + neural reranking

Install PyTorch according to your hardware at https://pytorch.org/get-started/locally/ (CPU is adequate for embedding a small corpus). For GPU use the published command appropriate for your NVIDIA driver/CUDA. Then:
```powershell
python -m pip install -r requirements-ml.txt
python -m finsight build-index --snapshot sec_fy22_24 --embedding bge --device cpu
python -m finsight validate --snapshot sec_fy22_24
```
NumPy exact search is the portable default. Install and enable `faiss-cpu` only after validating its native package on the host: `$env:FINSIGHT_USE_FAISS="true"`. BGE model downloads from Hugging Face on first use; use cached files for offline demo. If GPU available set --device cuda for indexing, and `$env:FINSIGHT_DEVICE="cuda"` for query process. For Ollama using GPU, keep embedding/reranking on CPU if VRAM contention occurs.

## Part 5 — local LLM (selected: Qwen2.5-3B)

Check the installed local Ollama service/model:

```powershell
ollama --version
ollama list
```

**Human action:** only if the selected tag is missing, download it:
```powershell
ollama pull qwen2.5:3b
```

Use the existing downloaded tag if available. Do not download 7B or benchmark
multiple LLMs just to continue this project. Set the selected model in each
PowerShell terminal for reproducibility; optional HF/Colab default remains 7B.

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL --years 2024 --question "What supply chain risks are disclosed?"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL MSFT --years 2023 2024 --question "Compare revenue growth and operating margin"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL MSFT --years 2024 --question "Compare Apple and Microsoft's operating margins and supply chain risks."
```

These are previously exercised functional examples, not held-back tests. The
local model is used for typed planning and exact quote selection. The schema,
query-scope guard and alias matching protect the route and metric list.
Numerical values are calculated by the financial tools. Inspect
`model_proposal`, warnings and verify/repair traces; JSON validity is not
semantic accuracy. Evidence selection can still abstain or select a poor
excerpt. Lexical reranking is a fast current baseline; compare the learned
BGE reranker before choosing. Python device setting is separate from
Ollama's own GPU/CPU allocation.

## Part 6 — optional Google Colab

Use notebooks/FinSight_Colab.ipynb. The user must upload the repository ZIP, or after pushing to GitHub clone it. Install compatible dependencies, choose a GPU runtime if available, and transfer your prepared SEC snapshot (data/ sec folder including raw, facts and manifest) via Drive. In Colab:
```python
# from project root, after !nvidia-smi
!pip install -r requirements-colab.txt
!python -m finsight build-index --snapshot sec_fy22_24 --embedding bge --device cpu
!python -m finsight ask --snapshot sec_fy22_24 --backend hf --reranker bge --tickers AAPL --years 2024 --question "What supply chain risks are disclosed?"
```
HF defaults to Qwen2.5-7B-Instruct and 4-bit GPU quantization; the fallback is Qwen2.5-1.5B-Instruct. Do not use Colab as a long-running server. Save snapshots and eval outputs between sessions; model generation is slower than deterministic fixture mode. Free GPU availability and hardware type are not guaranteed.

## Part 7 — retrieval and Agentic RAG evaluation

Model selection is intentionally out of scope: use Qwen2.5-3B. The objective is
to compare retrieval configurations, validate financial/evidence behavior and
evaluate the end-to-end architecture. Follow [evaluation methodology](EVALUATION.md)
and [measured results](EXPERIMENT_LOG.md). Do not count previously tested
examples as held-back results or tune the final test set.

### 7.1 Optional software fixture

```powershell
python -m finsight make-eval --snapshot demo --out data/demo/eval
python -m finsight evaluate --snapshot demo --cases data/demo/eval/test.jsonl --out reports/demo_test --backend rules
```

Use existing fixture cases if already generated. These are fictional software
tests, not a real RAG benchmark.

### 7.2 Real data and reviewed evaluation pack

```powershell
python -m finsight make-eval --snapshot sec_fy22_24 --out data/sec_fy22_24/eval_drafts
```

Already completed in the active project: 81 dev and 42 test numeric drafts.
Do not rerun into an existing folder. The source-verified evaluation pack
contains 101 dev, 54 test, 8 smoke cases and audit CSVs. **Human action:**
extract the evaluation pack into the snapshot folder, preserving drafts;
check original filing links/audit values if needed. Do not ingest gold
references into the RAG index.

```powershell
python data/sec_fy22_24/eval/check_eval.py
```

The reported check found all 30 gold passage labels, with no issues.
This is availability verification, not top-k retrieval or generation accuracy.

### 7.3 Deterministic baseline (completed)

```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev.jsonl --out reports/sec_dev_rules_agentic_lexical --backend rules --reranker lexical --modes agentic
```

### 7.4 Retrieval ablation (lexical experiment completed)

Use the same 12 document-bearing dev cases for each retrieval mode:

```powershell
python -c "import json; from pathlib import Path; p=Path('data/sec_fy22_24/eval/dev.jsonl'); rows=[l for l in p.read_text(encoding='utf-8').splitlines() if json.loads(l)['gold_passages']]; (p.parent/'dev_retrieval.jsonl').write_text('\n'.join(rows)+'\n',encoding='utf-8'); print('Retrieval cases:',len(rows))"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_retrieval.jsonl --out reports/sec_dev_retrieval_lexical --backend rules --reranker lexical --modes dense hybrid reranked
```

### 7.5 BGE neural reranker (completed)

The neural BGE reranker completed on the same 12 cases and 15 passage labels:
recall 93.33% (14/15), MRR 0.5764, answer passage coverage 33.33% (5/15),
task success 33.33% (4/12), status accuracy 75%, citation ID validity 100%,
median latency 29,585.15 ms and p95 83,507.41 ms. Numeric accuracy is 0%
(0/3) in the retrieval-only mode; this does not test the agentic financial tools.
Plain hybrid had the best MRR (0.8056). Lexical reranking retained 15/15
recall, MRR 0.7639 and median 82.03 ms, versus neural BGE's 14/15 and 29.59 s.
Select lexical for the existing agentic mode on CPU; keep plain hybrid as an
ablation reference and BGE reranking optional. This is a small development
comparison, not evidence that lexical is universally superior.

### 7.6 Qwen end-to-end development pilot (completed)

The pilot contains 26 reviewed development cases: all 20 non-numeric cases
(6 narrative, 3 mixed, 3 comparison, 3 risk delta, 5 abstention) and six
numeric cases, one per company/year in FY2022–2023, across different metrics.
It is a targeted functional pilot, not a statistically representative
estimate of full-dev accuracy. The original 101 dev, 54 held-back test and
8 exposed smoke cases remain unchanged. Never index the evaluation answers.
Run the rules comparator first and the selected Qwen backend second, with
the same cases and retrieval settings. This compares system configurations,
not multiple learned LLMs.

**Human action:** extract the update ZIP into the existing project root and
verify that `data/sec_fy22_24/eval/dev_qwen_pilot.jsonl` is present.
Keep Ollama running and execute each command sequentially:

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_rules_lexical_pilot --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_qwen3b_lexical_pilot --backend ollama --reranker lexical --modes agentic
```

Observed results: rules 17/26, Qwen 18/26 strict successes. Both returned
15/15 numeric fields and 5/15 reference labels in answer claims. See
[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) for the full comparison.

### 7.6A Development failure analysis (completed)

Both prediction files reviewed. See [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) for the case-level findings.

### 7.6B Evidence-selection patch — rules pilot completed

The v2 rules pilot achieved 24/26 strict successes, 15/15 numeric fields,
13/15 answer reference labels and 15/15 retrieval recall. See the experiment
log for historical results and limitations.

### 7.6C Post-patch Qwen evaluation (completed)

Qwen v2 passed all 26 development cases, all 15 reference labels and 15 expected numeric fields. See [the experiment log](EXPERIMENT_LOG.md). Do not treat 26/26 development strict success as overall accuracy.

### 7.7 Final held-back evaluation (completed)

**Archived procedure.** Both fixed 54-case runs completed; 66 passed, 1 skipped in local pytest. See [final report](FINAL_EVALUATION_REPORT.md). Preserve reports and do not tune against the exposed test set. Proceed to Part 8.

1. Keep the tested V2 application, snapshot `sec_fy22_24`, Qwen2.5-3B
   via Ollama (`qwen2.5:3b`), BGE-small-en-v1.5, hybrid retrieval,
   lexical reranking, top-k 4 and agentic mode. CPU embeds/reranks;
   Ollama chooses inference device. No new model, code patch or data rebuild.
2. If the full post-patch suite has not already passed, run
   `python -m pytest -q`. If it reports a failure, stop and share the output.
3. Check the existing v2 run config, model identity (`ollama list`) and
   representative development predictions, especially mixed questions. Confirm
   the actual model/settings match the selected configuration, and answers
   are grounded/relevant rather than merely matching reference words.
   Keep the existing v2 run configs/predictions for reproducibility.
4. Check that the held-back file exists and has 54 nonblank records;
   do not read answer labels or tune against it.

```powershell
Get-Content reports/sec_dev_qwen3b_lexical_pilot_v2/run_config.json
ollama list
(Get-Content data/sec_fy22_24/eval/test.jsonl | Where-Object { $_.Trim() }).Count
```

If model/settings differ unexpectedly, the count is not 54, there is a test
failure, or a major grounding concern appears, pause before the holdback.
Otherwise run both fixed configurations sequentially in fresh output folders.
The evaluator records input, snapshot, facts, index and code hashes in
run_config.json. Preserve the model ID/digest and actual config, and do not
change tuning choices between runs.

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_rules_lexical_v2 --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_qwen3b_lexical_v2 --backend ollama --reranker lexical --modes agentic
```

The rules run is the fast final comparison baseline; Qwen v2 is the chosen
application. These are the same 54 held-back questions, not new data or a new
model selection exercise. No test-driven tuning or relabeling is permitted.
If interrupted, resume only with identical settings and compatible output
directory. Report both complete metrics and failure reports; preserve
predictions.jsonl and run_config.json for qualified case-level analysis.


## Part 8 — run frontend

Real-data application smoke checks completed on Windows (see [local application test report](LOCAL_APPLICATION_TEST_REPORT.md)). The following commands reproduce startup; no rerun needed just for documentation. Source-link opening and full semantic evaluation remain separate checks.

Development (two separate VS Code terminals):
```powershell
# Terminal 1, repository root, venv active
$env:FINSIGHT_SNAPSHOT="sec_fy22_24"
$env:FINSIGHT_BACKEND="ollama"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_RERANKER="lexical"
$env:FINSIGHT_TOP_K="4"
$env:FINSIGHT_EVAL_REPORT="reports/sec_test_qwen3b_lexical_v2/metrics.json"
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
```powershell
# Terminal 2, repository root
Invoke-RestMethod http://127.0.0.1:8000/health
node --version
npm --version
cd frontend
npm ci
npm run dev
```
Health must show status ok, snapshot sec_fy22_24 and artifacts_present true. engine_loaded may be false until the first request. If Node/npm is absent, install the Node version specified in the README before continuing. Keep Terminal 1 running.

Open http://127.0.0.1:5173. Vite proxies /api and /health to FastAPI. Select companies and fiscal years. Ask a question. Citation numbers open exact evidence. Expand calculation lineage and trace. Select Evaluation to see the configured measured report.

Production local build (one terminal):
```powershell
cd frontend
npm ci
npm run build
cd ..
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000. Static files are served if frontend/dist exists before API start.

## Part 9 — Docker, CI and GitHub

Next phase: GitHub repository preparation and safe publication. See [DEPLOYMENT.md](DEPLOYMENT.md). For Docker, use a CPU fixture deployment first, then enable neural dependencies and an independently running local Ollama server. On GitHub push source, tested configuration and small measured summaries; never commit .env, raw SEC files, model weights or large artifacts.

## Troubleshooting

| Error | What to check |
|---|---|
| No snapshot / Setup required | Root and dataset folder; run demo-init or ingest + parse + normalize + index |
| No module finsight | Active venv and pip install -r requirements.txt |
| SEC 403 or 429 | Correct identifying User-Agent, fair access, stop and wait; do not evade blocks |
| No body chunks | Inspect actual selected HTML and section headings; fix parser before claiming coverage |
| Missing fact / ambiguous | Inspect facts_report.json and source accession/units; use reviewed tag override only where semantically correct |
| Index mismatch | Rebuild index after changing chunks; use same model revision |
| Missing sentence_transformers | Install requirements-ml or use hash fixture only |
| Ollama connection refused | Start local Ollama, verify model via ollama list; correct URL |
| HF OOM | Reduce model/context; CPU index/reranker; use 1.5B; restart runtime after memory fragmentation |
| Invalid JSON from model | Inspect trace fallback, use stronger feasible model; numerical tools still deterministic |
| Port 8000 / 5173 busy | Stop previous server or configure both backend and Vite proxy ports together |
| Frontend not found | Build frontend with npm ci + npm run build before using FastAPI static path |
| Eval config changed | Create fresh run folder; resume only same configuration and source hashes |

**When you complete each phase**, commit relevant code, inspect artifacts and write a short note on what you verified. Do not skip the source validation stage.

## Chapter 18A: upgrade before deployment

Follow [QUERY_ROBUSTNESS.md](QUERY_ROBUSTNESS.md) and record each command/result in [DEVELOPMENT_JOURNAL.md](../DEVELOPMENT_JOURNAL.md). Initial GitHub push is complete; real upgrade evaluation, CI, Docker and cloud are pending.
