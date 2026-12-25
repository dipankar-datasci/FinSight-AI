# Five-company evaluation V1 — failure analysis and focused evidence patch

Date: 2026-12-25. Status: V1 completed; V2 patch locally checked, actual CPU Ollama regression not yet run.

## Frozen V1

Snapshot `sec_five_fy22_24`: 15 filings, 11,568 BGE vectors of dimension 384, 135 selected facts, zero unresolved. Model Ollama `qwen2.5:3b`, semantic router, agentic, lexical reranker, CPU/top-k=4. The supplied run reports have 30 unique predictions. Preserve `reports/sec_five_benchmark_qwen_v1` unchanged. Case SHA-256 `d27e3c674722a2ca173c734aef2c66505d181b3786da3108ab2df8b541727b6b`. Code SHA-256 `447a026a7514b7391f7d212f61a5e572562edaa91c35ba20d3e5783b0631b747` matches the source reviewed for this patch.

| Metric | V1 |
|---|---:|
| Strict task success | 24/30 = 80% |
| Status accuracy | 30/30 = 100% |
| Numeric accuracy | 23/23 = 100% |
| Reference retrieval recall | 9/14 = 64.29% |
| Gold passage coverage | 7/14 = 50% |
| MRR | 0.5909 |
| Citation ID validity | 100% (structural) |
| Median latency | 29.50 ms |
| P95 latency | 49,715.65 ms |

All four abstentions have no claims or numeric rows in the supplied responses (not just correct status labels).

## Manual review of six flagged cases

The automatic metric requires specific reference substrings. A miss need not mean a false claim. We retain the strict metric and do not edit the benchmark labels or V1 scores.

| Case | Actual finding |
|---|---|
| five-v1-13 Apple warranty/product defects | Relevant alternative Apple filing evidence on liability claims, recalls, replacement/modification and significant warranty expense. The reference chunk was absent, but the answer substantively addresses one aspect of the question. |
| five-v1-14 Microsoft cybersecurity/open-source software | Genuine relevance failure. The answer describes competitors and open-source projects, not vulnerabilities/cybersecurity. The reference chunk was not retrieved; broad retry searched the business section, and weak two-term gating accepted competition. |
| five-v1-17 Meta mobile OS reliance | Relevant alternative Meta filing evidence links dependence on systems outside its control to user growth, engagement, monetization and financial results. Exact anchor was absent; this is not a substantively wrong answer. |
| five-v1-21 Apple current assets/hedging | Correct numerical answer and relevant hedging method/time horizon, but incomplete limitation discussion. The top retrieved chunk contains the explicit ineffectiveness warning; it was not selected. Do not call the numeric answer wrong. |
| five-v1-23 Meta revenue/brand safety | Correct revenue; returned general reputation/policy enforcement evidence instead of advertiser reduction in spending over brand-safety concerns. Reference chunk retrieved first, but the important semicolon-terminated bullet was not a complete-sentence candidate. |
| five-v1-24 Amazon inventory/demand | Genuine comparison-quality problem: 2022 generic inventory factors, 2024 accounts payable, not comparable disclosure excerpts about third-party inventory forecasting. Both expected chunks absent. |

No claim of a revised accuracy score is made from this manual review; two alternatives are good, one is incomplete, three are weak/off-topic. Full semantic correctness would require a separate rubric and review of all cases.

## General fixes

- `retrieval.py`: agentic + lexical uses the original dense and sparse candidates plus a scoped topic-normalized BM25 candidate list. The bounded union (up to 60 candidates) uses 0.8 normalized focused score + 0.2 normalized reciprocal-rank fusion. Topic terms use the existing lightweight morphology, remove scope scaffolding, standardize separated/hyphenated words and apply a small adjacent-term bonus. This is still lexical, not a cross encoder. Dense vectors, ordinary dense/sparse/hybrid/reranked baseline behavior and neural reranker are preserved.
- `evidence.py`: accept exact bounded bullet items (including semicolon endings), reject unsupported ragged edges, normalize common cyber compounds and require relevant cyber/security wording for explicitly cyber-focused queries, modestly increase topical coverage requirement for longer questions, prioritize explicit constraints when asked about limitations. Lexical heuristics are not entailment and may reject some paraphrases.
- `agent.py`: for ordinary document/mixed queries reserve one strongly ranked exact source candidate per company-year before placing model suggestions; for year comparisons retain model choice unless a stronger candidate covers more query topic terms. All existing quote-verification, grouping, caps, scope, numeric lineage, and retry safeguards remain.
- `tests/test_focused_evidence.py`: ten synthetic tests cover list boundaries, topic normalization, topic gate, scope, limitations, evidence reservation and a stubbed dense candidate union. No benchmark case IDs, reference passages or numeric labels are used by runtime code. No new package/model is needed.

The approach/weights were chosen after inspecting exposed failures and are provisional; the original 30 questions are now a regression suite, not an independent blind test. Retain the pre-patch score and call every V2 repeat a regression result.

## Offline verification

22 focused unittest checks passed: 10 new, 8 existing evidence-selection tests, 4 existing filing-context tests; Python compilation passed. A CPU-only lexical diagnostic over the existing exact scoped text corpus (not the BGE/RRF combined result) located all 14 exposed anchors at lexical ranks 1–3. On the original retrieved chunks for the two mixed failures, the patched ranker placed the requested reference as its first candidate. This indicates the proposed mechanisms are functioning; **not** a measured new end-to-end task-success or retrieval recall. Full pytest, BGE and Ollama aren't available in the authoring environment. Run the full local suite and actual regression before accepting the patch. Some full-suite fixtures may expose additional false-negative relevance behavior.

## Local verification and regression

Copy only patch files after verifying current project code matches the V1 run. Resolve any newer local edits manually rather than overwrite. Source fingerprint on laptop:
```powershell
python -c "from pathlib import Path; import hashlib; print(hashlib.sha256(b''.join(p.read_bytes() for p in sorted(Path('src/finsight').glob('*.py')))).hexdigest())"
```
Expected before: `447a026a7514b7391f7d212f61a5e572562edaa91c35ba20d3e5783b0631b747`. After exactly these three replacements: `227ffcdf391e72f6c3459173a4ed2ef335628e8b0fcb8cf514bb25b7b271ec92`.

```powershell
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
python data/sec_five_fy22_24/eval/check_five_company_eval.py
```

If these pass, freeze the same benchmark, snapshot and runtime configuration. Do not normalize facts, parse, rebuild index or download a new model.

```powershell
$env:FINSIGHT_QUERY_ROUTER="semantic"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight evaluate --snapshot sec_five_fy22_24 --cases data/sec_five_fy22_24/eval/five_company_benchmark_v1.jsonl --out reports/sec_five_benchmark_qwen_v2 --backend ollama --reranker lexical --modes agentic
```

Compare V1/V2 on the identical 30 cases and fixed index. Record task success, numeric/status accuracy, reference recall, evidence coverage, median/p95, all failures. Only accept the patch if no material regression in structured accuracy/boundaries and improved or at least clearly useful evidence. Manual inspection of remaining failures and honest limitations precede deployment; do not keep optimizing the exposed benchmark indefinitely or change exact-label thresholds to claim a better score. If the relevance mechanism needs further tuning, create a distinct development set and reserve new questions for evaluation.
