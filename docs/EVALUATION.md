# Evaluation and benchmarking

## Tracks

A. Synthetic fixture tests. Generate dev 44/test 30 automatically; these use fictional inputs. They validate arithmetic, scope, citations, routing, comparison, retries and refusal. Scores do not demonstrate real financial research capability.

B. Real SEC product test. The make-eval command writes draft numeric candidates from normalized facts by splitting latest reporting year into test and earlier years into dev. These draft answers depend on the same source database and are NOT independent gold unless cross-checked against original statements. All start as reviewed:false. The active reviewed SEC pack contains 101 dev, 54 held-back test and 8 smoke/exposed cases, with source ledgers and local reference-check script. It combines numeric candidates with manual narrative, risk delta, mixed, company comparison and abstention cases. The original 60/100 suggestion is superseded by these actual counts. See [the experiment log](EXPERIMENT_LOG.md) and [current status](../PROJECT_STATUS.md).

C. FinanceBench public sample: separate corpus of exact PDF documents; document-scoped page retrieval, no product DB or numerical tool assumptions. Gold pages are zero-indexed as documented by the official dataset. No answers are inserted into the index.

## Manual product-case format

Each line in a JSONL file is one object. Example below is synthetic:
```json
{"case_id":"manual_example_001","family":"mixed","question":"Compare revenue and supply chain risks for ALP FY2024.","tickers":["ALP"],"fiscal_years":[2024],"expected_status":"answered","gold_numeric":[{"ticker":"ALP","fiscal_year":2024,"metric":"revenue","value":"120000000","unit":"USD","tolerance":"0"}],"gold_passages":[{"ticker":"ALP","fiscal_year":2024,"contains":"Our supply chain depends on specialized suppliers."}],"reviewed":true}
```
For real cases replace every value and passage with independently verified source evidence. Use the exact short source sentence or meaningful continuous substring (normalized whitespace). Add multiple labels for multi-year comparisons. Expected statuses: answered, partial, insufficient_evidence, clarification_needed, unsupported. Case IDs unique. Keep question families disjoint where possible and avoid paraphrase leakage. The exact-match substring rubric is intentionally strict; report where correct alternate excerpts are missed, and do not tune the sealed test.

## Metrics

- Task success: expected status, all required numeric fields within fixed tolerance/unit/scope, all required passage excerpts and valid citation references.
- Numeric accuracy: matching structured fields / expected numeric fields.
- Passage coverage: reference passage substrings present in emitted source excerpts.
- Retrieval passage recall: gold passage labels contained in any retrieved chunk across the request.
- MRR over narrative cases: reciprocal rank of first gold matching chunk, where ordering is retrieval order across groups.
- Citation ID validity: references resolving to response evidence. This is not semantic citation correctness.
- Median and p95 latency; counts, status accuracy and breakdowns by family.

Manual human review of correctness, qualitative faithfulness and citation support is required for a credible research result. The automated rubric measures only exact reference coverage and structural validity. Inspect per-case predictions and add human review columns to your own comparison report; don't advertise perfect hallucination prevention.

## Experiments

1. dense — dense/hashed vectors + extractive evidence only.
2. hybrid — dense + BM25 + RRF, same corpus and scoped top-k.
3. reranked — fusion + reranker.
4. agentic — hybrid + rerank + route/tool selection + bounded correction + structured financial tools.

Only the full agentic mode produces verified structured numeric rows. The retrieval-only baselines intentionally do not have the financial tools. Their numeric field score is zero by definition; compare retrieval recall and passage coverage on narrative cases, and describe full-system task success as adding structured capability rather than a pure retrieval improvement.

Use pretrained BGE embeddings for real semantic retrieval, with lexical reranking as a deterministic baseline and BGE cross-encoder as a learned reranker. Selected LLM: Qwen2.5-3B via Ollama. Comparative model screening is out of scope. Use the 12 document-bearing dev cases for retrieval ablation under rules backend and one selected model for end-to-end agentic evaluation. Freeze before held-back evaluation. Reranking may not improve every query; report measured differences and sample size. For the actual command sequence, use [RUN_GUIDE.md](RUN_GUIDE.md) Part 7.

Known rubric caveats: extra unrequested numeric rows and semantic alternatives are not fully scored; citation ID validity does not measure entailment. The aggregate is skewed by the number of numeric tasks. Risk-delta coverage is excerpt matching across groups, not a quantitative measure of change in actual risk. Record qualitative review and denominators separately; MRR is first reference match in concatenated group order. Do not silently redefine scores after observing test results.

The runner records snapshot, case/index/facts/code hashes, backend, mode, timing, model settings and predictions. It resumes compatible runs and refuses mismatched configs. Use unique output directories for model/backend changes. Store model revision or Ollama digest separately from `ollama list`; pin optional FINSIGHT_HF_REVISION / FINSIGHT_BGE_REVISION / FINSIGHT_RERANK_REVISION where possible. Record machine, device and dependency versions.

## FinanceBench (retrieval-only track)

Install optional PDF parser:
```powershell
python -m pip install -r requirements-benchmark.txt
git clone https://github.com/patronus-ai/financebench.git external/financebench
```
Read the repository instructions and terms. Ensure the actual source PDFs are present under external/financebench/pdfs (matching doc_name.pdf; download only as permitted). Pin and record repository commit. If some exact files are not available do not substitute unrelated filings.

```powershell
python -m finsight financebench-prepare --source external/financebench --out data/financebench --embedding bge --device cpu
python -m finsight financebench-eval --data data/financebench --out reports/financebench --reranker bge --modes dense hybrid reranked --k 5
```
The script reports total and covered cases (all annotated page locations available as text); it evaluates retrieval scoped to the question's original doc_name without leaking gold evidence doc IDs. Metrics are page hit/recall/MRR on covered cases, based on top-k chunks collapsed to distinct pages. All cases remain in coverage/predictions, including missing documents. This is not a complete answer-accuracy evaluation of the 150-question sample; manual/reference evaluation of generated answers would be a separate extension.

FinanceBench reference: Islam et al., "FinanceBench: A New Benchmark for Financial Question Answering", https://arxiv.org/abs/2311.11944.

## Completed frozen test

See [FINAL_EVALUATION_REPORT.md](FINAL_EVALUATION_REPORT.md) for the 54-case rules/Qwen results, strict reference scoring limitations and next post-hoc review. Both runs are complete; do not tune on this now-exposed test. FinanceBench is optional and deferred.

## Query routing regression (Chapter 18A)

See [QUERY_ROBUSTNESS.md](QUERY_ROBUSTNESS.md) for the separate routing-eval command. It measures status, intent, requested metric set and scope; not answer quality or source coverage. Author-created fixture/dev/challenge are not blinded labels. Preserve V2 results; current real neural/answer benchmark pending.
