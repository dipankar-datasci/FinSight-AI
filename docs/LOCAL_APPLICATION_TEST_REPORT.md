# FinSight AI — Local application smoke tests

**Date:** 2026-12-25  
**Status:** seven planned functional checks completed, with guardrail status and latency limitations. Additional unsupported-topic check completed. Deployment and GitHub upload not yet verified.

## Environment and scope

Windows local development, project root `D:\FinSight-AI`, active Python environment `rag`, 8 GB RAM (reported). Native FastAPI/Uvicorn on loopback port 8000 and Vite/React on localhost port 5173; Ollama `qwen2.5:3b`, historical SEC snapshot `sec_fy22_24`, BGE embeddings, lexical reranker, agentic mode, requested top-k 4. CPU selected for embedding/reranking; Ollama manages its own device. These settings were reported in the startup commands. The Evaluation endpoint used `reports/sec_test_qwen3b_lexical_v2/metrics.json`.

Uvicorn startup and GET /health HTTP 200 were observed. GET / returned 404 before the frontend build, which is consistent with separate development servers. The React dashboard subsequently rendered the real snapshot and successful query responses. These are actual reported local UI screenshots, not independent automated browser tests or a public deployment.

## Test observations

| Check | Expected / observed | Time | Assessment |
|---|---|---:|---|
| Numerical question: Microsoft's net income FY2023 | MSFT only, FY2023, $72.36B rounded, XBRL NetIncomeLoss source, chart | 7.486 s | Functional pass |
| Apple's FY2024 operating margin | 31.51%, two underlying fact citations, correct company/year | 15.216 s | Functional pass |
| Apple's FY2024 disclosed supply chain risks | Two relevant excerpts, two source locators; correct company/year despite broad scope selection | 96.134 s | Functional pass; limited coverage and slow |
| Compare AAPL/MSFT FY2024 operating margins and supply chain risks | 31.51% / 44.64%, three risk excerpts across both companies, seven evidence references, expanded lineage and trace | 49.168 s | Functional pass; not full comparative risk synthesis |
| Alphabet regulatory risk FY2023 vs FY2024 | Two fiscal-year excerpts side-by-side, two source locators, explicit excerpt-only qualification | 87.769 s | Functional pass; not exhaustive change detection |
| Apple's stock price in 2030 | clarification_needed; fiscal-year conflict, no fabricated price and no source | 12 ms | Safe rejection in this example; message could be more precise |
| Evaluation tab | 54 cases, 87.0% task success, 100.0% numeric accuracy, 73.3% recall, 10743.2 median ms; matches configured final Qwen report after rounding | Not measured | Functional pass |
| Additional current stock-price question | clarification_needed; asks for a supported metric, no fabricated price and no source | 10.176 s | Safe rejection in this example; insufficient_evidence would be more informative |

Initial ambiguous "total profit" query also returned clarification_needed instead of an invented value. The user subsequently specified net income.

Screenshots establish displayed values, source metadata, selected excerpts, chart rendering and traces for these examples. They do not establish that every source link opens, independent semantic correctness of all excerpts, or behavior for all possible unsupported questions. Raw screenshot files are not included in this documentation-only archive. No new benchmark cases, training, code changes or test-label changes were made.

## Mixed-query tool trace

The actual UI trace showed the plan corrected by the query-scope guard, with deterministic intent and requested metrics retained. Execute listed `financial_sql`, `decimal_calculator`, and two `document_search` calls. Expanded calculation lineage showed both operating income and revenue in USD for each company, plus formula operating income / revenue × 100.

| Stage | Duration |
|---|---:|
| Validate | 1.39 ms |
| Plan | 15,311.82 ms |
| Execute (including SQL, calculations and retrieval) | 1,017.29 ms |
| Assess | 22.84 ms |
| Compose | 32,640.47 ms |
| Verify | 103.06 ms |
| Finalize | 0.2 ms |
| End-to-end | 49,168 ms |

Planning plus composition consumed approximately 97.5% of this single request's end-to-end time. It identifies LLM-assisted stages as a bottleneck in this run, not a controlled hardware benchmark. See the final evaluation report for benchmark-wide timings. Use the rules backend as a fast deterministic alternative, not as an unlabelled replacement for Qwen.

## Remaining work

- No further benchmark-driven tuning on the exposed 54-case holdback. Post-hoc review of actual predictions and final run configs is still outstanding.
- Improve unsupported-topic feedback, narrative coverage and latency in future versions if desired. Keep current V2 behavior and measured results documented.
- Chapter 18: check Git installation/repository and privacy exclusions, audit staged files, push the intended commit to a user-created GitHub remote. Keep actual .env, raw snapshot, local databases/index, model weights, logs, archives and machine-specific dependencies out of public Git.
- Chapters 19–21: verify local Docker build/run, GitHub Actions and optional cloud deployment. Do not imply a public deployment from localhost success. Retain local screenshots or demo video for interview if appropriate.

Continue with [PROJECT_STATUS.md](../PROJECT_STATUS.md) and [DEPLOYMENT.md](DEPLOYMENT.md).
