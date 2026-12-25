# Chapter 18A — Query robustness before Docker and cloud

## What we are improving

The old exact-metric guard prevents many valid synonyms from reaching SQL. More filings increase coverage but do not improve that guard. Keep the original 9-filing snapshot and evaluation unchanged while addressing query understanding.

| Request | Desired behavior |
|---|---|
| Microsoft's bottom line in FY2023 | net_income |
| Apple's turnover | revenue |
| Net income as a share of revenue | net_margin_pct via Decimal tools |
| Top line and supplier risks | financial facts + document RAG |
| Total profit | ask which type of profit |
| Gross profit, EPS, free cash flow | unsupported structured metric; clarify, don't substitute |
| Current stock price / future prediction | unsupported historical request |
| Tesla revenue in three-company snapshot | missing company; never silently use Apple |
| Why did revenue decline? | filing disclosure retrieval |

```mermaid
flowchart TD
 Q[Question and selected scope] --> V[Validate company and fiscal years]
 V --> C[Clarify / unsupported / missing evidence]
 V --> A[Approved metric phrases and clause splitting]
 A -->|Recognized| P[Validated plan]
 A -->|Unfamiliar numeric clause| L[Typed LLM proposal and exact source span]
 L --> B[BGE metric description similarity]
 B -->|Agreement| P
 B -->|Uncertain| C
 A -->|Narrative| P
 P --> T[Existing SQL / Decimal / RAG tools]
 T --> E[Existing evidence assessment and verification]
 E --> O[Answer, sources and trace]
```

Only agentic mode uses the new router when selected. Legacy remains available (including non-agentic modes). Numeric-only recognized questions avoid LLM planning; narrative composition may still be slow. The neural fallback requires a typed proposed metric, a verbatim financially meaningful phrase, and BGE agreement against the metric catalog. Initial cosine threshold 0.70 and margin 0.04 are **provisional heuristics**, not calibrated probabilities. Rules-only or hash fixtures cannot use neural agreement. Unsupported issuer matching recognizes configured names, common excluded issuers, explicit ticker markers and some possessives, not all natural-language entities. Ambiguous or complex questions may still fail safely. No new model or fine-tuning.

## Step 1: apply patch safely (human action)

Stop backend and frontend servers with Ctrl+C in their own terminals. Use your existing project, not a fresh clone without data.

```powershell
cd D:\FinSight-AI
git status --short --branch
git switch -c improve/query-robustness
```

If there are local edits, review/back up or commit them first. If the branch already exists, switch to it instead of creating another. Extract patch ZIP contents **directly into D:\FinSight-AI**, replacing only included files. Patch excludes .env, data/, reports/ runtime directories, rag/, node_modules/, and .git/. No need to recreate environment or download another model.

```powershell
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
python -m finsight validate --snapshot sec_fy22_24
```

Expected workspace regression 101 passed; optional dependency skips can differ on Windows. The original snapshot should remain 9 documents, 7,090 chunks, 81 facts. Stop on unexpected failure.

## Step 2: paired real-data development routing checks (human action)

Review labels in configs/robustness/dev.jsonl before running. There are 30 development cases and a separate 30-case author-visible challenge (including unfamiliar semantic candidates). Routing-only tests compare status, intent, exact metric set, company and years; no SQL, retrieval, or answer generation. Some expected-stop cases explicitly accept alternative stop statuses. These labels are not an independent full-answer benchmark.

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight routing-eval --snapshot sec_fy22_24 --router legacy --backend rules --reranker lexical --cases configs/robustness/dev.jsonl --out reports/route_dev_legacy_rules
python -m finsight routing-eval --snapshot sec_fy22_24 --router semantic --backend rules --reranker lexical --cases configs/robustness/dev.jsonl --out reports/route_dev_semantic_rules
Get-Content reports/route_dev_legacy_rules/metrics.json
Get-Content reports/route_dev_semantic_rules/metrics.json
Get-Content reports/route_dev_semantic_rules/failure_analysis.md
```

Use fresh report names on every repeat. Review predictions.jsonl alongside failures. Then compare actual model-assisted routing:

```powershell
ollama list
python -m finsight routing-eval --snapshot sec_fy22_24 --router legacy --backend ollama --reranker lexical --cases configs/robustness/dev.jsonl --out reports/route_dev_legacy_qwen
python -m finsight routing-eval --snapshot sec_fy22_24 --router semantic --backend ollama --reranker lexical --cases configs/robustness/dev.jsonl --out reports/route_dev_semantic_qwen
Get-Content reports/route_dev_semantic_qwen/metrics.json
Get-Content reports/route_dev_semantic_qwen/failure_analysis.md
```

Legacy planning may take time. Look for llm_bge_agreement in traces to verify the neural route was exercised; semantic rules tests only deterministic phrase coverage. unsafe_ready_count means a case expected to stop instead went to a plan, not that a harmful action or hallucination occurred. Acceptance target: improved routing and zero unexpected ready routes on boundary/clarification cases, without regressing supported financial fields. Targets are not measured real-data results. Share development metrics and failures before tuning.

## Step 3: end-to-end checks (human action)

```powershell
$env:FINSIGHT_QUERY_ROUTER="semantic"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers MSFT --years 2023 --question "What was Microsoft's bottom line in FY2023?"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL MSFT --years 2024 --question "Compare Apple and Microsoft's operating profit as a share of revenue and supplier risks."
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL --years 2024 --question "What is Apple's current stock price?"
python -m finsight ask --snapshot sec_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AAPL --years 2024 --question "What was Apple's total profit?"
```

Inspect 72.36B Microsoft net income, both margin values and relevant risk excerpts, then unsupported and clarification statuses. These are regression targets, not new observed real-data results. Review actual citations.

After dev tuning and freeze, run the same routing-eval commands with challenge.jsonl and fresh route_challenge_ output directories. This is author-visible regression, not a blinded test. For an independent evaluation, ask someone else to write unseen labeled cases after freeze.

Rerun the original dev full-answer benchmark separately:
```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev.jsonl --out reports/sec_dev_semantic_rules --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev.jsonl --out reports/sec_dev_semantic_qwen --backend ollama --reranker lexical --modes agentic
```

The old 54-case holdback is now exposed; rerunning it is regression, not a newly independent score. Prepare fresh independently reviewed end-to-end cases for a new final score. Preserve old reports. Router recorded in run_config.json; old reports shown as legacy. Do not use routing-only metrics.json for FINSIGHT_EVAL_REPORT.

## Step 4: expand dataset only after Step 3 acceptance

Recommend 5 comparable companies (Apple, Microsoft, Alphabet, Amazon, Meta), still FY2022–24: 15 filings rather than 9. Practical coverage milestone for 8 GB RAM. Keep original snapshot immutable. Adding every company/year now would make debugging harder, and does not fix unsupported metrics. Optionally add later years as another separately validated snapshot.

After review of query robustness, verify existing SEC_USER_AGENT in .env privately, then:

```powershell
python -m finsight ingest --snapshot sec_five_fy22_24 --tickers AAPL MSFT GOOGL AMZN META --years 2022 2023 2024
python -m finsight parse --snapshot sec_five_fy22_24
python -m finsight normalize-facts --snapshot sec_five_fy22_24
python -m finsight build-index --snapshot sec_five_fy22_24 --embedding bge --device cpu
python -m finsight validate --snapshot sec_five_fy22_24
```

Expect 15 original filings if all ingestions succeed; check manifest, unresolved facts, actual chunks, index size/time. Do not assume every fact is available. Manually inspect new-company fiscal periods, risk sections and sampled XBRL values. Respect SEC access rules, stop if denied. Add independent evaluation questions for Amazon/Meta without indexing answers. Change API snapshot after validation only. This expansion has not been run.

## Step 5: application / Git / Docker

Restart backend with FINSIGHT_QUERY_ROUTER=semantic and validated snapshot, then start frontend as before (npm run dev or npm run build). Verify router labels and metric mappings in trace. Evaluation tab should identify the historical run separately. Record actual results in DEVELOPMENT_JOURNAL.md, PROJECT_STATUS.md, CHANGELOG.md and EXPERIMENT_LOG.md. Review git diff/staging, commit/push branch, check CI and merge after testing. Then Docker/cloud. Free hosting capacity and actual local/remote Ollama behavior need verification; no free always-on LLM promise.

## Offline patch verification

| Targeted synthetic routing regression | Legacy rules | Semantic rules |
|---|---:|---:|
| Correct routes (18) | 4/18 (22.22%) | 18/18 (100%) |
| Exact metric set | 6/18 | 18/18 |
| Expected-stop but ready | 6 | 0 |
| Median route time (fixture) | 0.12 ms | 1.09 ms |

101 automated tests passed in authoring workspace; model/embedding agreement tests mocked. No actual SEC or neural inference benchmark run. The fixture favors known robustness issues, not a representative real query distribution. Reproduce on fictional data:

```powershell
python -m finsight demo-init --snapshot routing_fixture --home data
python -m finsight routing-eval --snapshot routing_fixture --backend rules --router legacy --cases configs/robustness/fixture.jsonl --out reports/fixture_route_legacy
python -m finsight routing-eval --snapshot routing_fixture --backend rules --router semantic --cases configs/robustness/fixture.jsonl --out reports/fixture_route_semantic
```

Revert behavior with FINSIGHT_QUERY_ROUTER=legacy and restart backend; no data rebuild. Keep old v2 evaluation intact. Update the living journal as results arrive.
