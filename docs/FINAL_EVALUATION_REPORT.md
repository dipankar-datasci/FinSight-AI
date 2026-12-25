# FinSight AI — Final historical SEC evaluation

<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## Latest evaluation: five-company V2

For the expanded historical dataset and current release candidate, see
[five-company final evaluation and failure review](FIVE_COMPANY_FINAL_EVALUATION.md).
Measured 27/30 strict development/regression successes, 23/23 numeric fields,
14/14 retrieved reference labels and 11/14 answer reference labels.
The following older **three-company** evaluation remains a separate historical record.
Do not treat the two different suites as a direct accuracy comparison.


**Recorded:** 2026-12-25  
**Status:** both fixed 54-case test runs completed; case-level semantic review and final run-config comparison pending. Local UI checks subsequently completed; public deployment not verified.

## Scope and configuration

- Historical SEC EDGAR Form 10-K snapshot `sec_fy22_24`: AAPL, MSFT and GOOGL, FY2022–2024; 9 filings, 7,090 chunks, 81 normalized financial facts.
- Evaluation: 101 development, 54 held-back test, 8 exposed smoke cases; test uses fixed historical corpus, not unseen companies or external FinanceBench.
- V2 evidence-selection patch, LangGraph agentic workflow, BGE-small-en-v1.5 embeddings (384 dimensions), dense/BM25/RRF hybrid retrieval, lexical reranker, top-k 4 per group; CPU embeddings/reranking.
- Selected local generator: Ollama `qwen2.5:3b`; alternative deterministic rules backend. Ollama controls its own inference device. HF 7B configuration is optional and not the active model.
- Local regression: **66 passed, 1 skipped in 10.17 s**. Reason for skip not yet supplied.
- Evidence: developer's reported CLI outputs/metrics and Qwen failure list. Raw final predictions, final run configurations and full model digest have not been reviewed here.

## Held-back results

| Metric | Rules V2 | Qwen V2 |
|---|---:|---:|
| Strict task success (54 cases) | 48/54 (88.89%) | 47/54 (87.04%) |
| Status accuracy | 52/54 (96.30%) | 51/54 (94.44%) |
| Numeric field accuracy | 44/44 (100%) | 44/44 (100%) |
| Reference passage retrieval recall | 11/15 (73.33%) | 11/15 (73.33%) |
| Reference coverage in answer | 7/15 (46.67%) | 7/15 (46.67%) |
| MRR over narrative queries | 0.5397 | 0.5397 |
| Citation ID validity | 100% | 100% |
| Median latency | 10.52 ms | 10.7432 s |
| P95 latency | 633.85 ms | 64.18689 s |

### Task success by family

| Family | Cases | Rules | Qwen |
|---|---:|---:|---:|
| Numeric | 34 | 34/34 | 34/34 |
| Comparison (numeric) | 3 | 3/3 | 3/3 |
| Abstention | 5 | 5/5 | 4/5 |
| Narrative | 6 | 4/6 | 4/6 |
| Mixed | 3 | 1/3 | 1/3 |
| Risk delta | 3 | 1/3 | 1/3 |
| All | 54 | 48/54 | 47/54 |

The 12 document-bearing cases achieved 6/12 strict successes in both runs.
All three mixed questions returned correct numbers but only one matched the reference passage. Two risk-delta cases had partial responses. Both retrieved 11/15 reference labels and covered 7/15 in final claims; the remaining gaps include retrieval and evidence selection. These labels are strict text-anchor matches, not a complete semantic assessment.

### Development pilot versus holdback

| Metric | Rules dev V1 (26) | Qwen dev V1 (26) | Rules dev V2 (26) | Qwen dev V2 (26) |
|---|---:|---:|---:|---:|
| Strict success | 17/26 | 18/26 | 24/26 | 26/26 |
| Correct numeric fields | 15/15 | 15/15 | 15/15 | 15/15 |
| Reference answer coverage | 5/15 | 5/15 | 13/15 | 15/15 |
| Retrieval recall | 15/15 | 14/15 | 15/15 | 15/15 |

The V2 patch improved performance on the development pilot. This pilot informed tuning and its 100% Qwen result is not an independent success claim. Holdback has a different family mix and is more heavily numeric, so aggregate dev/test scores are not directly comparable.

## Qwen flagged test cases

| Case | Observed failure | Review question |
|---|---|---|
| test-manual-aapl24-comp | answered, 0/1 passages | Was correct alternative evidence used? |
| test-manual-googl24-comp | answered, 0/1 passages | Was correct alternative evidence used? |
| test-manual-aapl24-mixed | answered, numeric 1/1, passage 0/1 | Did the text answer complete the requested narrative? |
| test-manual-googl24-mixed | answered, numeric 1/1, passage 0/1 | Did the text answer complete the requested narrative? |
| test-manual-msft-comp-delta | partial vs answered, 0/2 passages | Were comparable disclosures retrieved for both years? |
| test-manual-googl-innovation-delta | partial vs answered, 0/2 passages | Were comparable disclosures retrieved for both years? |
| test-manual-out-of-domain | clarification_needed vs insufficient_evidence | Were scope and unsupported-query routing appropriate? |

The last case is an observed status mismatch; it does not alone show hallucination. The other six are strict benchmark failures, not yet individually diagnosed. Review original filing and actual predictions before judging semantic accuracy. Do not alter test labels, tune prompts or retrieval against these results, or claim a new independent test score from the same questions. If improving the system in a later version, use development data and a new untouched test set.

## Decision

Retain the current 3B configuration for the local LLM-assisted demonstration; offer rules as the fast deterministic backend. The test does **not** establish that Qwen improves accuracy: rules scored one extra strict success and was substantially faster in this run. No larger model, training, index rebuild or new evaluation-driven patch is needed for the next local application verification. This is a portfolio prototype, not production-ready financial advice.

The test has 37/54 purely numeric/comparison cases; overall task success should not be presented as semantic RAG accuracy. Numerical results are computed by tools, not memorized or freely generated by the LLM. Citation validity checks existence of IDs, not relevance or entailment. Latency is the measured single-run local timing; not a controlled hardware benchmark. Exact text references and status checks do not establish comprehensive answer quality.

## Reproducibility

Preserve both directories on the local machine:

- `reports/sec_test_rules_lexical_v2/`
- `reports/sec_test_qwen3b_lexical_v2/`

Each contains or should contain `metrics.json`, `failure_analysis.md`, `predictions.jsonl`, `run_config.json`. Do not overwrite. Compare actual final code, case, manifest, facts and index hashes, settings and model identity across runs. The previously reported V2 development config used code SHA-256 `b95bfbed9ef379e6fdb982948f8d8d2cd880387afcc4a6620bf9f958ff184f51`; this is a verified reported development value, not an independently confirmed final test hash.

Commands run from project root, active rag environment:

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_rules_lexical_v2 --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_qwen3b_lexical_v2 --backend ollama --reranker lexical --modes agentic
```

These are archival commands, not a request to rerun. To share review artifacts, manually run:

```powershell
Compress-Archive -Path reports/sec_test_rules_lexical_v2,reports/sec_test_qwen3b_lexical_v2 -DestinationPath final_test_review.zip -Force
```

## Next checkpoint

Chapter 15 benchmark execution complete. Review flagged predictions post hoc; optional Chapter 16 FinanceBench is deferred. Chapter 17 local UI functional checks completed (see [local application report](LOCAL_APPLICATION_TEST_REPORT.md)). Next: Chapter 18 GitHub repository preparation, then Docker, CI and optional deployment verification. Follow [RUN_GUIDE.md](RUN_GUIDE.md) Part 8 and [PROJECT_STATUS.md](../PROJECT_STATUS.md).

## Later upgrade notice (2026-12-25)

All metrics in this report predate the optional semantic router and remain frozen legacy results. New routing-only fixture checks are separate. No new real-data accuracy claim until benchmarked. See [QUERY_ROBUSTNESS.md](QUERY_ROBUSTNESS.md).
