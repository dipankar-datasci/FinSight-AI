# 2026-12-26 — General router pilot review and task-schema V2

## What we measured

Compared two routing-only runs on the same 16 development cases, five-company FY2022–24 snapshot, BGE index, Ollama Qwen2.5:3b, CPU and lexical reranker. Both runs recorded the same code SHA256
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
