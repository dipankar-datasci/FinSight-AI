# Evaluation methodology and results

FinSight separates answer/retrieval evaluation (`finsight evaluate`), routing-only evaluation (`finsight routing-eval`) and software/API regression tests (`pytest` and Node's test runner). The scores measure finite labeled datasets, not the accuracy of every possible financial question.

## Latest strict-v2 SEC results

All three runs used the same historical five-company snapshot (`sec_five_fy22_24`), rules backend, semantic router, BGE-small-en-v1.5 embedding and lexical reranking, agentic mode, CPU and top-k 4. The recorded model settings include optional model names; this does not imply the rules runs used generative Qwen inference.

| Metric | Development (30 cases) | Initial challenge (30 cases) | Challenge after fixes (30 cases) |
|---|---:|---:|---:|
| Task success | 30/30 (100%) | 24/30 (80%) | 29/30 (96.67%) |
| Status accuracy | 100% | 86.67% | 100% |
| Expected numeric cell accuracy | 23/23 (100%) | 23/25 (92%) | 25/25 (100%) |
| Numeric precision | 100% | 100% | 100% |
| Numeric scope accuracy | 100% | 100% | 100% |
| Expected passage coverage | 14/14 (100%) | 7/12 (58.33%) | 10/12 (83.33%) |
| Retrieval passage recall | 14/14 (100%) | 10/12 (83.33%) | 12/12 (100%) |
| Narrative MRR | 0.7727 | 0.8000 | 1.0000 |
| Citation ID and source validity | 100% | 100% | 100% |
| Answer-item grounding | 45/45 (100%) | 39/39 (100%) | 45/45 (100%) |
| Unexpected/duplicate numeric rows or outside-scope claims | 0 | 0 | 0 |
| Median latency | 76.27 ms | 13.55 ms | 13.15 ms |
| P95 latency | 6,323.75 ms | 730.69 ms | 687.27 ms |

Source: archived metrics and configuration files generated on December 27, 2026. Latencies are local benchmark measurements, not public-service response-time guarantees; different run ordering and CPU/model warm-up affect them.

| Run | Labels | Metrics | Configuration | Flagged cases |
|---|---|---|---|---|
| Development final | [Cases](evaluation_artifacts/five_company/five_company_benchmark_v1.jsonl) | [Metrics](evaluation_artifacts/five_company/development_final/metrics.json) | [Config](evaluation_artifacts/five_company/development_final/run_config.json) | [Failures](evaluation_artifacts/five_company/development_final/failure_analysis.md) |
| Initial frozen challenge | [Cases](evaluation_artifacts/five_company/five_company_frozen_challenge_v1.jsonl) | [Metrics](evaluation_artifacts/five_company/frozen_initial/metrics.json) | [Config](evaluation_artifacts/five_company/frozen_initial/run_config.json) | [Failures](evaluation_artifacts/five_company/frozen_initial/failure_analysis.md) |
| Challenge regression | Same frozen cases | [Metrics](evaluation_artifacts/five_company/challenge_regression_final/metrics.json) | [Config](evaluation_artifacts/five_company/challenge_regression_final/run_config.json) | [Failures](evaluation_artifacts/five_company/challenge_regression_final/failure_analysis.md) |

## Benchmark construction and freeze policy

The development cases were repeatedly used to improve the system. The frozen challenge was authored and labeled ahead of its first model run from a source packet collected from original SEC CompanyFacts observations and filing excerpts. The [source-review record](evaluation_artifacts/five_company/five_company_frozen_challenge_v1_sources.json) documents reference inputs, formulas, expected text and the original case hash. This was **AI-assisted review, not independent human or external audit**.

The 30 challenge cases contain 12 numeric, four comparison, five narrative, three mixed, two risk-delta and four abstention tasks. The initial result is preserved. Later changes fixed general routing and evidence-selection defects identified during diagnosis; the improved result on the same cases must be labeled a development regression, not unseen testing.

After inspecting the first challenge, the benchmark was not altered to remove failures. One remaining regression failure (`five-frozen-v1-25`) returns an answered status and two grounded claims, but neither exact expected passage. This is a real metric failure, not evidence that the entire answer was independently judged incorrect. Exact-passage coverage can penalize alternative supporting excerpts.

## Scoring contract (strict-v2)

A successful task requires the expected status, every labeled numeric cell (unique matching row, correct unit, within tolerance), all labeled grounded passages, no extra/duplicate valued numeric rows, no out-of-scope claims and supported source references for every answer item. Abstention cases must not return substantive answers. Non-valued diagnostic rows can be allowed on non-answered responses.

- **Expected numeric accuracy:** correctly matched gold cells / all gold cells.
- **Numeric precision:** matched gold cells / predicted valued or successful rows.
- **Numeric scope accuracy:** cases without extra/duplicate numeric predictions / cases.
- **Expected passage coverage:** gold passages present in verified output quotes.
- **Retrieval recall:** gold passages present in retrieved chunks.
- **MRR:** mean reciprocal rank of the first matching retrieved chunk for labeled narrative queries.
- **Citation ID validity:** evidence references resolve to returned citation IDs.
- **Citation source validity:** references match snapshot identities, text, issuer/year, document and source URL.
- **Item grounding:** answer rows or claims supported by nonempty evidence with matching fact/ratio lineage or verified excerpt scope.

A missing citation cannot be concealed by an empty ID-validity denominator: item grounding checks missing references separately. These automated checks are not a certification of extraction correctness, relevance of every quote, or financial interpretation.

## Re-run locally

Requires the validated SEC snapshot and optional ML dependencies. Use new output directories rather than overwriting the archived reports.

```powershell
$env:FINSIGHT_QUERY_ROUTER = "semantic"
$env:FINSIGHT_DEVICE = "cpu"
$env:FINSIGHT_TOP_K = "4"

python -m finsight evaluate --snapshot sec_five_fy22_24 --cases docs/evaluation_artifacts/five_company/five_company_benchmark_v1.jsonl --out reports/reproduce_development --backend rules --reranker lexical --modes agentic --benchmark-role development

python -m finsight evaluate --snapshot sec_five_fy22_24 --cases docs/evaluation_artifacts/five_company/five_company_frozen_challenge_v1.jsonl --out reports/reproduce_challenge_regression --backend rules --reranker lexical --modes agentic --benchmark-role development
```

The evaluator writes metrics, predictions, failure analysis and a run configuration containing case/snapshot/code fingerprints. Historical reports reflect the code at measurement time. A rerun of already-viewed questions is a regression even if performed from a fresh clone.

The benchmark case files retain their exact recorded bytes via `.gitattributes` (development: CRLF, challenge: LF). The challenge source record and both challenge run configs share the same case SHA-256. Older development reports may have an LF hash from the same logical questions. Do not reformat labels or update archived hashes to conceal a mismatch. A rebuilt snapshot may have different artifact hashes; report that difference.

## Earlier experiments and checks

[Archived v1](evaluation_artifacts/five_company/v1/metrics.json) and [v2](evaluation_artifacts/five_company/v2/metrics.json) used Ollama and older scoring. Their 80% and 90% task-success results are historical and not directly comparable to strict-v2. Earlier routing-only case sets are retained in `configs/robustness/`; routing success is not end-to-end answer accuracy.

The tracked [synthetic fixture metrics](../reports/fixture_metrics.json) are from an earlier software fixture run, not the real SEC benchmark. Docker builds generate a fresh synthetic report.

Before documentation cleanup, local verification recorded 381 Python tests passed (one optional test skipped), 13 frontend tests passed, successful production UI build, and local Docker smoke tests in both demo and SEC modes. Those are test results from the author's environment, not claims that GitHub Actions or public hosting have already been verified.
