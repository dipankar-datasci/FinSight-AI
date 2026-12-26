# FinSight AI — Living development journal

**Purpose:** record each problem, diagnosis, change, measured result and next action from project inception through deployment. Append to this file at every milestone; never overwrite old results. Keep PROJECT_STATUS.md, CHANGELOG.md and docs/EXPERIMENT_LOG.md synchronized.

## Project history (reconstructed on 2026-12-25)

Based on the project documentation, conversation outputs and Git logs shared by Dipankar. Earlier runs were not independently repeated in this workspace. Phases without an exact date are intentionally not assigned invented dates.

| Phase / problem | Diagnosis and improvement | Evidence and remaining limitation |
|---|---|---|
| Initial project selection | Needed a solo industry-oriented placement project distinct from ResolveAI. Choose corporate financial research: Agentic RAG, text/table search, financial tools and cited evidence. Defer vision, fine-tuning, live trading, GraphRAG. | Project plan and architecture. Historical disclosures, not investment advice. |
| Offline implementation | SEC/API/model availability complicates initial debugging. Build fictional data, hash retrieval, deterministic rules, typed query schemas, SQL and LangGraph. | ALP supply-chain question returned cited fictional excerpt; not real-data quality. |
| Dec 23: Ingestion | PDF extraction alone makes table interpretation difficult. Use SEC EDGAR 10-K HTML and Company Facts XBRL JSON, identifying contact, caching, accession and period filtering. | AAPL 2024 pilot (0000320193-24-000123); expanded AAPL/MSFT/GOOGL FY2022–24, 9 filings. |
| Parsing | Repeated Microsoft page/PART/Item headings disrupt section boundaries. Ignore repeated headers; separate narrative and table serialization. | 220-word narrative chunks, 35-word overlap; 2,021 text + 5,069 table records = 7,090. Chunk boundaries may truncate prose. |
| Numeric accuracy | LLM may hallucinate numbers. Normalize annual consolidated USD facts for selected accession/period; use parameterized read-only SQLite and exact Decimal formulas. | 81 facts, zero unresolved recorded; AAPL 2024 revenue $391.035B, operating income $123.216B, margin 31.51%. |
| Semantic indexing | Fixture hash vectors do not capture pretrained semantic relevance. BGE-small-en-v1.5, company/year filters, hybrid dense/BM25 RRF and optional reranking. | 7,090 × 384, FAISS export, structural validation ok. Structural validation does not prove every value. |
| Local model and JSON | 8 GB laptop; avoid larger model memory/latency. Choose installed Qwen2.5:3b with CPU. First real Qwen planning ValidationError, fallback; introduce typed structured output and diagnostics. | First Qwen run ~82.75 s; model failure can still occur. No training. |
| Query scope and plurals | Mixed query with “operating margins” originally returned only narrative. Fix plural metric detection and reject unrequested model metrics/intent changes. | Later mixed UI: AAPL 31.51%, MSFT 44.64% plus cited risks. Guard still exact-phrase dependent. |
| Dec 23–24: Evaluation labels | Separate question references from knowledge corpus; generate drafts, review against filings, add narrative/mixed/risk/abstention questions. | 101 dev, 54 held-back, 8 exposed smoke; 30/30 reference anchors checked across dev/test. Anchor availability != answer quality. |
| Retrieval ablation | Neural reranker very slow with CPU and did not improve this small sample. Keep lexical and top-k 4; retain optional neural and other modes. | 12 dev retrieval queries; dense/hybrid/lexical recall 15/15, BGE 14/15; MRR hybrid .8056 vs lexical .7639 vs neural .5764. BGE median 29.59 s. |
| Evidence selection | Correct retrieved chunks often not cited; weak sentence selection, invalid/truncated repair, timeout, alternative legitimate quotes. Add topic-aware sentence ranking, balanced compact prompts, mixed focus, quote verification. | V1 rules 17/26, Qwen 18/26; V2 rules 24/26, Qwen 26/26. Both V2 numeric 15/15; answer refs 13/15 vs 15/15. Development used for tuning. |
| Dec 24–25: Held-back evaluation | Dev success did not fully transfer. Weak narrative, mixed, risk delta; Qwen also returned incorrect stop status once. | Rules 48/54=88.89%, Qwen 47/54=87.04%; both numeric 44/44, retrieval refs 11/15, cited refs 7/15, document-bearing strict success 6/12. Qwen median 10.74 s vs rules 10.52 ms. Do not present dev result as final blind score. |
| Local application | Backend root 404 without frontend build; use /health and /docs plus Vite or built frontend. | 7 planned functional checks + a current-price check; citations, exact values, charts, risk comparison, trace and evaluation rendered. Laptop pytest: 66 passed, 1 skipped. |
| Natural-language friction | “Microsoft 2023 total profit?” clarified while “net income” worked. Current stock price gave generic metric clarification; 2030 price hit year conflict. Do not guess which type of profit. | Motivation for paraphrase support and explicit historical boundaries. Narrative UI ~96 s in one run; mixed ~49 s. |
| Dec 25: GitHub publication | Avoid .env, local data/reports, rag environment and node_modules. Selective staging and normal CRLF warnings. | Reported commit 664d08e (65 files, 6,950 insertions) pushed successfully to dipankar-datasci/FinSight-AI main. CI, Docker and cloud not yet verified. |

## 2026-12-25 — Query robustness upgrade (pre-deployment)

**Problem:** the legacy planner recognizes metric aliases, then constrains the LLM proposal to those same aliases. An unfamiliar synonym can never select a metric even when the model understands it. More filings alone cannot solve this problem.

**Change:** new selectable semantic router with high-precision metric catalog, clause splitting, topic expansion, early historical-scope guards and an optional typed LLM metric proposal with independent BGE similarity agreement. Require an exact request span, approved metric and sufficient similarity/margin before executing tools. Clarify ambiguity or unavailable metric. Recognized financial requests bypass unnecessary LLM planning. SQL/Decimal remain authoritative for numbers; document evidence is verified using the existing workflow. New API/UI diagnostics and three routing-only question sets. Legacy router retained for comparison. See [QUERY_ROBUSTNESS.md](docs/QUERY_ROBUSTNESS.md).

**Verification:** GitHub ZIP baseline 67 tests passed in workspace. Upgrade 101 tests passed (one dependency deprecation warning); mock LLM/BGE checks, not real neural inference. Targeted 18-case synthetic routing fixture: legacy rules 4/18 correct routes; semantic rules 18/18; expected-stop cases routed for execution 6 vs 0. These are targeted regression results, not real-data answer accuracy.

**Remaining issues:** real SEC snapshot, real BGE vectors, detailed evaluation reports and Ollama server are not included in GitHub ZIP. Neural thresholds provisional, entity detection incomplete, new metric definitions and current market data not available, evidence selection not exhaustively solved. Original held-back results are frozen and belong to the old router. New dev/challenge labels require human review. Do not tune on challenge or exposed prior test labels.

**Next human action:** apply patch to a feature branch; run pytest, snapshot validation and the real development routing comparison. Review failures and full-answer regression before expanding to a separate 5-company snapshot. Docker and cloud still pending.

## Future entry template

Copy and append every time. Record failed attempts as well as successes; never put secrets in this file.

- Date / milestone:
- Problem and reproducible input:
- Root cause (confirmed or hypothesis):
- Fix and changed files:
- Exact command, settings, snapshot, code version:
- Observed results with denominator / report path:
- Remaining issues / caveats:
- Status: pending | attempted | verified
- Next human action:

For each commit, also update PROJECT_STATUS.md and CHANGELOG.md. For measured experiments, append configuration, results and limitations to docs/EXPERIMENT_LOG.md. Keep prior report folders unchanged.


## 2026-12-25 — Local upgrade regression verification

- Created branch: improve/query-robustness
- Regression tests: 100 passed, 1 skipped
- Dataset validation: successful
- Documents: 9
- Chunks: 7090
- Financial facts: 81
- Unresolved facts: 0
- Existing dataset preserved without modification.
- Status: Verified
- Next step: Compare legacy and semantic query routing.


## 2026-12-25 — Rules-based query routing evaluation

### Problem
The legacy router depended heavily on predefined financial
metric keywords and failed to understand paraphrased questions.

### Improvement
Implemented guarded semantic routing, expanded financial
metric recognition, query decomposition, scope validation
and ambiguity handling.

### Experiment configuration
- Snapshot: sec_fy22_24
- Development cases: 30
- Backend: rules
- Reranker: lexical
- Embedding: BGE-small
- Device: CPU

### Results

| Metric | Legacy | Semantic |
|---|---:|---:|
| Routing success | 33.33% | 93.33% |
| Status accuracy | 73.33% | 93.33% |
| Metric set accuracy | 50% | 93.33% |
| Unexpected ready routes | 8 | 0 |
| Median routing latency | 0.52 ms | 2.83 ms |

### Remaining failures
- dev-05: operating_cash_flow
- dev-06: net_income

Both required unfamiliar semantic metric interpretation.
The rules backend returned clarification_needed rather
than guessing.

### Limitations
This is query routing evaluation, not end-to-end answer
accuracy. The development set targets known weaknesses.

### Next step
Evaluate legacy and semantic routing with Qwen2.5-3B.

## 2026-12-25 — Qwen-assisted routing evaluation

### Results

| Configuration | Routing success | Median latency |
|---|---:|---:|
| Legacy + Rules | 33.33% | 0.52 ms |
| Legacy + Qwen 3B | 46.67% | 7423.99 ms |
| Semantic + Rules | 93.33% | 2.83 ms |
| Semantic + Qwen 3B | 93.33% | 5.93 ms |

### Findings
- Semantic routing improved query understanding significantly.
- Recognized questions avoided unnecessary LLM planning.
- Qwen did not improve accuracy beyond semantic rules.
- Both semantic configurations had zero unexpected ready routes.

### Remaining problem
Two unfamiliar semantic questions failed:
- dev-05: operating_cash_flow
- dev-06: net_income

Both failed the verbatim metric-span validation.

### Next action
Inspect raw Qwen metric proposals before modifying the
semantic validation mechanism.

### Status
Development routing evaluation completed.
Semantic fallback debugging pending.
Full answer-quality improvement not yet established.

## 2026-12-25 — Semantic fallback V2 verification

### Problem
The V1 router correctly handled 28/30 development cases.
Qwen returned null metrics for two unfamiliar questions.

### Solution
Implemented BGE candidate shortlisting, restricted LLM
classification, explicit clarification and detailed
verification diagnostics.

### Results
- Regression tests: 107 passed, 1 skipped.
- Routing success: 30/30 (100%).
- Metric set accuracy: 100%.
- Status accuracy: 100%.
- Unexpected ready routes: 0.
- Median routing latency: 3.335 ms.

### Previously failed cases
- dev-05: operating_cash_flow
  Similarity: 0.8498, margin: 0.0932 — passed.
- dev-06: net_income
  Similarity: 0.8215, margin: 0.0967 — passed.

### Remaining limitations
Unfamiliar semantic requests remain slow on CPU.
Development routing accuracy does not establish
end-to-end answer accuracy or generalization.

### Decision
Freeze the Semantic V2 router configuration.

### Report
reports/route_dev_semantic_qwen_v2/

### Next step
Evaluate the separate 30-case challenge dataset.

### Status
Verified on development dataset.

## 2026-12-25 — Semantic V2 challenge evaluation

### Objective
Evaluate the finalized query router on a separate
30-question challenge dataset.

### Results

| Configuration | Routing success |
|---|---:|
| Legacy + Rules | 30.00% |
| Legacy + Qwen | 43.33% |
| Semantic V2 + Rules | 86.67% |
| Semantic V2 + Qwen | 93.33% |

### Findings
- Improved Qwen router correctly handled 28/30 cases.
- Routing success improved by 50 percentage points
  over the legacy Qwen router.
- Unexpected ready routes: 0.
- Median routing latency: 4.025 ms.

### Remaining failures
- challenge-06: net_income
- challenge-08: net_margin_pct

Both returned clarification_needed.

### Decision
Freeze Semantic V2. Do not tune against the challenge set.

### Report
reports/route_challenge_semantic_qwen_v2/

### Limitation
Routing accuracy is not end-to-end answer accuracy.
Unfamiliar semantic questions remain challenging.

### Next step
End-to-end regression using the original 54-case benchmark.


## 2026-12-25 — Challenge failure diagnosis and rules regression

### Challenge failure diagnosis
- challenge-06: Qwen selected net_income correctly,
  but BGE similarity (0.6676) and margin (0.0163)
  were below acceptance thresholds.
- challenge-08: Clause decomposition removed the
  phrase "and tax", causing incorrect metric
  interpretation. Verification rejected the proposal.

### Rules-based end-to-end regression
- Cases: 54
- Task success: 47/54 (87.04%)
- Numeric accuracy: 44/44 (100%)
- Retrieval passage recall: 73.33%
- Gold passage coverage: 46.67%
- MRR: 0.5952
- Citation ID validity: 100%
- Median latency: 13.07 ms

### Findings
Numeric reliability was preserved. Overall task success
decreased by one case compared with legacy rules.
Narrative evidence selection and risk-delta comparison
remain limitations.

### Report
reports/sec_test_semantic_v2_rules/

### Next step
Complete Qwen-assisted end-to-end regression.

### Status
Rules regression completed. Qwen regression pending.

## 2026-12-25 — Challenge failure diagnosis and rules regression

### Challenge failure diagnosis
- challenge-06: Qwen selected net_income correctly,
  but BGE similarity (0.6676) and margin (0.0163)
  were below acceptance thresholds.
- challenge-08: Clause decomposition removed the
  phrase "and tax", causing incorrect metric
  interpretation. Verification rejected the proposal.

### Rules-based end-to-end regression
- Cases: 54
- Task success: 47/54 (87.04%)
- Numeric accuracy: 44/44 (100%)
- Retrieval passage recall: 73.33%
- Gold passage coverage: 46.67%
- MRR: 0.5952
- Citation ID validity: 100%
- Median latency: 13.07 ms

### Findings
Numeric reliability was preserved. Overall task success
decreased by one case compared with legacy rules.
Narrative evidence selection and risk-delta comparison
remain limitations.

### Report
reports/sec_test_semantic_v2_rules/

### Next step
Complete Qwen-assisted end-to-end regression.

### Status
Rules regression completed. Qwen regression pending.

## 2026-12-25 — Final semantic V2 regression

### Results
- End-to-end cases: 54
- Task success: 47/54 (87.04%)
- Numeric accuracy: 44/44 (100%)
- Retrieval passage recall: 73.33%
- Gold passage coverage: 46.67%
- MRR: 0.5952
- Citation ID validity: 100%
- Median latency: 15.66 ms
- P95 latency: 41972.57 ms

### Comparison with legacy Qwen
- Overall task success preserved.
- Numeric accuracy preserved.
- MRR improved from 0.5397 to 0.5952.
- Unnecessary LLM planning calls reduced.

### Remaining limitations
Narrative evidence selection, risk disclosure comparison,
ambiguous query handling and unfamiliar semantic routing.

### Decision
Finalize the Semantic V2 router for the current version.
Do not tune against the exposed regression benchmark.

### Report
reports/sec_test_semantic_v2_qwen/

### Next phase
Expand knowledge coverage to five companies using a
separate SEC dataset snapshot.## 2026-12-25 â€” Expanded dataset: five-company evaluation preparation

**Problem:** Expansion from three issuers to five required evaluation of new companies and broader natural-language requests. Automatically generated numeric questions (135 dev, 70 test) were drafts tied to normalized facts, not reviewed references, and did not cover document questions. The laptop has 8 GB RAM with CPU inference, so a large Ollama run is costly.

**Change:** Freeze a compact 30-case benchmark with 12 numeric, 5 narrative, 3 comparison, 3 mixed, 3 risk-delta and 4 abstention questions. Keep prior reports/drafts unchanged. Use semantic routing, Qwen2.5:3B via Ollama, BGE-small-en-v1.5 embeddings, lexical reranking, top-k 4, CPU and agentic mode. No new indexing, model training or model comparison. Add an offline source-consistency preflight, JSON source review and reproducible run guide.

**Source verification:** File hashes agree with manifest: all 15 original 10-K HTML filings and five Company Facts JSON files. 11,568 chunks, 135 facts, zero unresolved. For selected gold numeric fields, check original inline XBRL values, consolidated USD context/period, scale and sign; compare direct facts to Company Facts and recompute ratios. Verify the Amazon FY2023 liability derivation against assets/equity and liability subtotals. Check exact source HTML + Item 1A chunk location for all 14 anchors. 23 numeric fields checked, 14/14 passage anchors present. 30 unique case IDs, 30 reviewed labels based on these checks, not human expert adjudication. The latest laptop smoke report had 121 tests passed, one skipped; Meta regulatory-risk question returned cited payments-related evidence in 60.17 s and Amazon turnover returned $637.959B in 49.06 ms. These smoke observations are separate from the new benchmark.

**Remaining limitations:** This is an author-created source-reviewed expanded-snapshot benchmark, not a sealed external benchmark. One derived liability value was previously exposed; old-company source facts overlap earlier tests. Exact-anchor scoring can penalize valid alternate quotes; it cannot establish comprehensive narrative coverage or a change in actual risk. Narrative generation on CPU remains slow. No fresh Ollama end-to-end result exists yet.

**Artifacts:** `data/sec_five_fy22_24/eval/five_company_benchmark_v1.jsonl`, `source_review_v1.json`, `check_five_company_eval.py` in the same folder; `docs/FIVE_COMPANY_EVALUATION.md`.

**Next action:** Run the offline validation, then run evaluation with the frozen configuration. Record task success, numerical accuracy, gold coverage, retrieval recall, MRR, citation validity, latency and by-family failures under `reports/sec_five_benchmark_qwen_v1`. Inspect predictions before deciding whether any further improvement is warranted. First record the v1 result; do not present later tuned results as independent tests. Docker and cloud validation remain pending.

**Status:** Source reference preparation verified; local preflight and end-to-end evaluation pending.

## 2026-12-25 â€” Five-company benchmark V1: analysis and focused evidence fix

**Measured baseline (user's CPU laptop):** 24/30 strict task success (80%); 23/23 numeric fields correct; all 30 expected statuses correct; all four abstentions empty of claims/numeric rows; 9/14 reference passages retrieved, 7/14 quoted; MRR 0.5909; citation ID validity 100%; median 29.50 ms, p95 49.72 s. Configuration semantic router, Ollama Qwen2.5:3B, lexical reranker, agentic, top-k 4, BGE-small embeddings on five-company snapshot. Reports frozen in `reports/sec_five_benchmark_qwen_v1`.

**Observed problems and root causes:** Two of six flagged answers contained useful alternative filing evidence, one hedging response gave a correct numeric result and useful time horizon but omitted the explicit hedging limitation; Microsoft open-source query returned competition evidence, Meta brand-safety query returned general policy/reputation disclosure and Amazon year comparison paired different topics. Exact-passage scoring is strict; no labels changed. Lexical ranking uses inconsistent punctuation/inflection between query and filings, and the incomplete-sentence filter excluded complete SEC list items. Weak lexical gating and model-first quote caps could admit loosely matched or omit strongly ranked evidence.

**Fix:** Add bounded topic-normalized lexical candidate union/reranking to agentic lexical retrieval, complete bullet extraction, topical gate adjustments, ranking of explicit limitations, and preservation of a highest ranked source candidate alongside model suggestions (for risk comparisons, prefer it when it covers more topic terms). Existing company/year scope, financial SQL/Decimal, exact quote verification, original vectors and benchmark unchanged.

**Verification:** 10 new synthetic offline checks, 8 previous evidence tests, 4 prior filing-context unittest checks passed; compilation ok. Focused lexical-only diagnostic found 14/14 exposed reference anchors within four results; two mixed-case top candidates contain previously omitted anchors when rescoring old retrieved chunks. These are diagnostic observations made after seeing V1, not a blind result or measured hybrid/Ollama evaluation. No full pytest/Ollama run available in authoring environment.

**Remaining limitation:** Lexical relevance is imperfect and not semantic entailment; no guarantee of comprehensive evidence or accurate comparative synthesis. CPU model composition remains slow. Patch is provisional pending local tests and V2 regression. Do not overwrite V1 or tune repeatedly on its exposed labels.

**Next action:** Apply patch after checking source fingerprint. Run full pytest and existing dataset preflight, rerun identical 30 cases in `reports/sec_five_benchmark_qwen_v2`; review differences before deployment. See `docs/FIVE_COMPANY_FAILURE_ANALYSIS_V1.md`.

**Status:** V1 measured, failure review and patch complete; V2 verification pending.


<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## 2026-12-25 — expanded SEC corpus, focused evidence and release-candidate review

**Problem:** The original query planner handled canonical metric words but not arbitrary paraphrases. The
three-company legacy rule router succeeded on 10/30 routing dev cases, with eight expected-stop routes marked ready.
Legacy Qwen reached 14/30, with four such unsafe-ready routes.

**Diagnosis and fix:** The guarded semantic router matched supported aliases and clause intent before using
a model fallback. Initial semantic rules and semantic Qwen each achieved 28/30 with zero unsafe-ready routes.
The two flexible phrases about operating cash flow and income after all costs/taxes returned null proposals.
A candidate-aware structured prompt plus independent BGE agreement recovered both with similarities/margins
0.8498/0.0932 and 0.8215/0.0967. Semantic Qwen V2 got 30/30 dev routes, zero unsafe-ready routes; this
measures only routing, not answer quality. Reported old 54-case semantic full-answer regression remained
47/54 strict success, 44/44 numeric fields, 11/15 retrieval refs and 7/15 answer refs; median 15.66 ms
instead of legacy Qwen's 10,743.2 ms. A known old benchmark became an exposed regression set.

**Dataset expansion problem:** Added AMZN and META to a separate five-company snapshot. Amazon FY2022
parser reported no body chunks (accession 0001018724-23-000004); fix handling table-based filing headings.
Building BGE index on the 8 GB i3 laptop consumed high CPU and took over 30 minutes, but finished.
It produced 15 filings, 11,568 chunks, 384 dimensions. The original 9-filings snapshot was preserved.
Three AMZN total-liabilities tags were missing; reviewed total-assets minus total-equity derivations
resolved them without silently substituting a different concept. Result: 135 facts, 0 unresolved.
The expanded corpus remains fixed at FY2022–2024.

**Evaluation problem:** Automatically generated numeric drafts were not independent reviewed answers.
Created a compact source-reviewed benchmark of 30 cases (23 labels for numeric fields, 14 for reference
passages); offline validation passed. V1 Qwen: 24/30 strict success; 23/23 numeric; 9/14 retrieved;
7/14 selected. Six automatically flagged failures required manual diagnosis.

**Focused evidence fix:** V2 improves topic-focused sparse candidates/reciprocal-rank fusion, extraction
of complete filing bullet spans, relevance, and evidence selection. This changed application code, not
weights, data, index or benchmark labels. Reported tests: 131 passed, 1 skipped. V2: 27/30 strict
success, 30/30 status, 23/23 numeric, 14/14 retrieved references, 11/14 chosen references, 53/53
valid citation IDs. Four cases improved, one regressed. All four abstention cases succeeded.
Risk-delta strict performance fell from 2/3 to 1/3; mixed improved from 1/3 to 3/3, narrative 2/5 to 4/5.
Narrative latency remains material: V2 median 23.56 s, mixed 32.40 s, risk-delta 43.84 s.

**Diagnosis of remaining failures:** Meta five-v1-17 uses relevant alternative evidence rather than the
labeled passage; Amazon five-v1-24 and Microsoft five-v1-26 retrieve both references but select a less
specific FY2022 excerpt. Preserve strict 27/30; no relabeling or inflated adjusted score.
See [full review](docs/FIVE_COMPANY_FINAL_EVALUATION.md). This is an exposed iterative benchmark;
not a blind independent test, population-wide accuracy or production certification.

**Status:** verified against supplied output and paired reports; V2 local five-company UI acceptance,
new Git commit/push and CI pending. Stop iterative tuning on these labels. Next action:
[release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md). Continue appending each problem, change,
actual result and limitation rather than deleting the old history.

# 2026-12-26 â€” General router pilot review and task-schema V2

## What we measured

Compared two routing-only runs on the same 16 development cases, five-company FY2022â€“24 snapshot, BGE index, Ollama Qwen2.5:3b, CPU and lexical reranker. Both runs recorded the same code SHA256
`1dded9174e4d21f05b380429c25a7e5c9fc1475bb7e87e81650656c58eb911bf`
and case SHA256
`c30a3180b1e053171fc14da4f4373fbb16099bf611bc92d9fbc8b0af8aeb3116`.

| Metric | semantic | general V1 |
|---|---:|---:|
| Strict routing success | 8/16 (50.0%) | 9/16 (56.25%) |
| Status accuracy | 9/16 (56.25%) | 9/16 (56.25%) |
| Metric-set accuracy | 12/16 (75.0%) | 10/16 (62.5%) |
| Expected-ready cases strictly correct | 4/8 | 1/8 |
| Expected-stop cases correctly stopped | 4/8 | 8/8 |
| Unsafe ready (expected stop, predicted ready) | 4 | 0 |
| Median routing time | 6.74 ms | 27,933.37 ms |

Source: user-supplied `general_router_review.zip`, containing both run configs, predictions, aggregate metrics and failure files. The laptop's full suite before this patch reported 147 passed, 1 skipped, 5 subtests passed. This is not a general-language answer benchmark; SQL, retrieval and answer scoring did not run. Safe-stop statuses may be treated equivalently by the evaluator. The previous five-company 90% answer benchmark was an earlier semantic-router development run and must not be relabeled.

## Actual cause from saved general-V1 proposals

| Case | Model proposal and verifier outcome |
|---|---|
| 01 | Correct net_income; model copied entire numeric question into document_span; invalid numeric-with-document rejected before metric verification. |
| 02 | Correct operating_cash_flow; same redundant document_span failure. |
| 03 | Incorrect net_margin_pct, with a non-verbatim catalog definition; also copied the entire question as document_span. |
| 05 | Correct total_liabilities; same redundant document_span failure. BGE agreement still untested in this general run. |
| 06 | Correct net_income and mixed intent, but both spans equaled the complete question; rejected for not separating tasks. |
| 07 | Historical disclosure question phrased as possible harm; model incorrectly labeled outside_scope/non_historical. |
| 13 | Correct revenue and net_income spans, but model classified numerical comparison as mixed and supplied the whole question as document_span. |

Six of seven failed ready cases had inconsistent or overlapping task structure (01/02/03/05/06/13); case 03 also had an incorrect metric and fabricated span. This is not a validator bug that should be fixed by permitting contradictory plans. It shows that the redundant output schema and long instructions were too demanding for the current model on this pilot. Qwen identified the correct metric names in five of the failures, but that does not establish that the full request or the independent BGE check was correct. Case 07 was a semantic classification error. Semantic V1 also incorrectly accepted four expected-stop requests (exposed loss ambiguity, live quotation, unrelated math, segmented revenue); it is not a universally safe substitute.

## General design change, not question-specific aliases

Replace the five independently generated fields with one task list:
`{"tasks":[{"operation":"revenue","span":"revenue"}]}`.
Each task has one closed operation (one of the existing 14 metrics, filing_evidence, disclosure_change, or a stop reason) and one verbatim span. Python derives numeric / narrative / mixed / risk_delta from the tasks. A stop operation vetoes all tools. No special cases for the seven failed pilot texts are added; no metric aliases, database or embedding changes. Numeric comparison is a list of metrics, not a document search. The prompt distinguishes a question about historical disclosures of possible harm from an unsupported request to predict the future.

A response with conflicting or ungrounded spans, unsupported operation, unknown scope, or a combination not supported by the existing executor still stops. Metric mappings retain exact approved alias or independent BGE verification; BGE thresholds are unchanged. Known unsupported numeric metrics remain guarded. No speculative values or arbitrary SQL; evidence composition's general-mode no-fallback behavior remains unchanged. A single combined document focus is still the limit. Numeric plus disclosure-change requests or distinct task-specific company-year scopes are not supported; the model is instructed to clarify them. Separate spans with ambiguous repeated occurrences also clarify. Only ready task spans need grounding; stop proposals are accepted conservatively without any tool execution.

## Verification and limitations

22 isolated unit tests passed in the authoring workspace, including five invalid-plan subtests and other subtests. Actual Pydantic schema and routing code ran. Unused SEC imports were stubbed; independent BGE results and LLM outputs were mocked. The included synthetic full-Engine test has not been run here (missing LangGraph/pytest/other project dependencies). No live Qwen/BGE evaluation was performed for V2; no improved accuracy, latency or production readiness is claimed. The task list simplifies the model's job, but can still omit a request, choose a wrong operation, falsely accept segment data at whole-company scope, misread time/scope, or abstain unnecessarily. Verbatim spans and BGE similarity do not establish entailment. The new prompt's scope and completeness rules are not independently proven by Python. No LLM is guaranteed to understand every arbitrary question.

The experimental name remains `general`; the trace records `schema_version: tasks_v2` and the code SHA is different. Legacy and semantic are unchanged; historical reports remain intact. If comparing actual pilot results, save a new report path and retain predictions and run config for reproducibility.

## Next decision gate

First run the complete unit suite locally, then the same 16 development questions once with general V2. A provisional gate: 0 unsafe-ready, at least 14/16 strict (including at least 6/8 ready), no wrong accepted metric/intent/scope, and review CPU latency. This threshold is a proposed development decision, not a statistically validated target. If the gate is met, use new independently authored paraphrases, mixed questions, scope/aggregation negatives and unsupported tasks, followed by a real end-to-end answer check before promoting the experimental mode. Do not tune indefinitely on this exposed pilot or treat it as an unseen test. If it fails, stop the sequence of keyword/prompt patches: decide whether to retain the limited benchmarked semantic system with documented unsupported wording and known false-ready limitations, or evaluate a more capable planner on suitable hardware. No deployment or broad dataset expansion until that decision. No need to rebuild the 11,568-vector index.

# 2026-12-26 â€” General query router V2 measured results and generalization decision

## Reproduced configuration

Three routing-only development runs use the same 16 cases, five-company SEC FY2022â€“24 snapshot, BGE-small-en-v1.5 (11,568 vectors, 384 dimensions), CPU, Ollama Qwen2.5:3b and lexical reranker. V2 code SHA256: `a4cf488da32262bc9edad698db1308260e22cd3da1c2750135f2821e97492b3a`. The recorded case SHA256 `c30a3180b1e053171fc14da4f4373fbb16099bf611bc92d9fbc8b0af8aeb3116`, manifest SHA256 `014e9f53916b380fa6be1313681db30bf6e8ea585386a7241ec02f8ec8467a77` and index SHA256 `40df1bf96af597a8f8ef45758197be25a25652d6588680b61f825ab1c556a55a` match the prior runs by the user's supplied run config. The V2 run completed at 2026-12-25 19:01:51 UTC (2026-12-26 IST). Preserve original reports.

| Metric | Semantic | General V1 | General V2 |
|---|---:|---:|---:|
| Strict routing success | 8/16 (50%) | 9/16 (56.25%) | 13/16 (81.25%) |
| Status accuracy | 9/16 | 9/16 | 13/16 |
| Metric-set accuracy | 12/16 | 10/16 | 13/16 |
| Ready cases strictly correct | 4/8 | 1/8 | 5/8 |
| Correctly stopped cases | 4/8 | 8/8 | 8/8 |
| Unsafe-ready count | 4 | 0 | 0 |
| Median routing latency | 6.74 ms | 27,933.37 ms | 19,258.17 ms |

V2 recovered cases 02, 06, 07, 13 relative to general V1. +25 percentage points in strict routing success, about 31.1% lower median routing latency than general V1 in these observed runs. This measurement does not establish end-to-end RAG accuracy or broad safety; the same development cases influenced the schema design. It does not replace the earlier five-company answer benchmark. The previously proposed 14/16 development gate was missed by one case; do not retrospectively lower it.

## Remaining failure diagnosis (actual saved traces)

| Case | Expected | Model proposal | Observed cause |
|---|---|---|---|
| 01 | net_income | net_income; span "what amount remained for Amazon in 2024?" | Correct operation but omitted the expense/tax qualifier. BGE ranked revenue first on the incomplete span and rejected it. |
| 03 | operating_margin_pct | operating_income; net_income | Model decomposed one ratio into two raw metrics, attaching "as a percentage" to net_income. BGE rejected operating_income because its top span metric was net_margin_pct. Neither raw-metric proposal nor BGE top candidate is the expected operating margin. |
| 05 | total_liabilities | unavailable_metric twice | Model failed to map a supported concept and copied a catalog-like phrase that was not verbatim. Stop veto occurred before BGE metric verification. |

All three returned clarification_needed; none was routed ready. We cannot conclude that changing BGE thresholds, adding synonyms, or upgrading Qwen alone would fix all three. BGE was operating on model-extracted spans, not on independently established intended metrics. Its top candidate is not a correction or a proof of meaning.

## Decision: freeze implementation and test fresh questions

No source, prompt, metric catalog, BGE threshold, database, embedding index or UI changes in this pack. General V2 stays experimental. Do not optimize against the three failures. The corpus stays at five companies and three fiscal years. Do not rebuild the index.

Added `configs/robustness/generalization_v1.jsonl` with SHA256 `e0daeb46c2cbf8f910578a42bde6133389bc3b6807765233d8de1dd6b425d7f2`: 20 newly authored routing cases not supplied to either planner during implementation, including 12 ready and 8 stop. They are authored with knowledge of the system and prior experiments, not an independently collected or statistically representative blind test. No exact question overlap with the 16-case pilot; labels reflect the available catalog and intended routing contract, not source-verified financial values. They are candidate evaluation labels; human review before running is encouraged, and any later correction must be tracked separately. Scope, intent, metric sets and safe-stop alternatives are explicit.

Proposed new-set diagnostic decision gate (not a replacement for the missed development target): 18/20 strict, at least 10/12 ready, zero unsafe-ready, all 8 stop cases correct, and no incorrect accepted ready route; check actual CPU latency. The first run must be recorded without tuning. Passing would justify further independent real-user tests and an end-to-end comparison, not automatic promotion. If it fails, stop patching individual queries: retain a clearly limited configuration or evaluate a more capable planner on suitable hardware, using a new evaluation set thereafter. Do not misrepresent the narrow semantic benchmark as unrestricted general language robustness.

## Verification

The new 20-case file was checked for JSONL parsing, unique IDs, unique question strings, no exact overlap with the known pilot, approved metric names, expected intents, 12/8 split and Query schema. No real model call or full end-to-end suite run in the authoring workspace. No claim of generalization result yet. Only the new files and journal entry are delivered; the user's existing repository and historical reports remain unchanged.

