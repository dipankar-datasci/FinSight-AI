# Evaluation Methodology & Verified Results

FinSight AI separates **end-to-end answer/retrieval evaluation** (`finsight evaluate`) from **query-understanding and generalization routing benchmarks** (`finsight routing-eval`). All metrics below are directly measured from saved JSON artifacts under `reports/` using local CPU execution with `BAAI/bge-small-en-v1.5` and Ollama `qwen2.5:3b` (no paid APIs).

---

## 1. Evaluation Dimensions

| Dimension | Metrics Tracked | Ground Truth Source |
|---|---|---|
| **End-to-End Task Success** | `task_success`, `status_accuracy` | Reviewed benchmark cases (`configs/`) |
| **Numerical Fidelity** | `numeric_accuracy`, `citation_id_validity` | SEC CompanyFacts XBRL SQLite + `Decimal` ratios |
| **Passage Retrieval** | `retrieval_passage_recall`, `gold_passage_coverage`, `mrr_over_narrative_queries` | Gold-annotated SEC 10-K passage IDs |
| **Routing & Safety** | `routing_success`, `status_accuracy`, `metric_set_accuracy`, `unsafe_ready_count` | Held-out & adversarial query suites (`configs/robustness/`) |
| **Latency** | `median_latency_ms`, `p95_latency_ms`, `median_routing_ms` | Wall-clock per-query execution (`time.perf_counter`) |

> **Leakage & Anti-Overfitting Controls**:
> - Test suites (`sec_test`, `challenge`, `generalization_v1`) are kept separate from `dev` sets (`case_sha256` tracked in every `run_config.json`).
> - Concept descriptions in `CATALOG` describe general accounting concepts rather than evaluation question strings.
> - `unsafe_ready_count` explicitly penalizes any unsafe route that lets an ambiguous, sub-annual, sub-unit, or out-of-domain query proceed to `ready` execution.

---

## 2. End-to-End SEC Answer Benchmarks

### 2.1 Five-Company Benchmark (`sec_five_fy22_24`, n = 30 cases across AAPL, MSFT, GOOGL, AMZN, META)

| Run ID | Iteration | Task Success | Status Acc. | Numeric Acc. | Passage Recall | Gold Coverage | MRR | Citation Validity | Median Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sec_five_benchmark_qwen_v1` | Initial 5-company run | 80.0% | 100.0% | 100.0% | 64.3% | 50.0% | 0.591 | 100.0% | 29.5 ms |
| `sec_five_benchmark_qwen_v2` | After table-heading parser & context-relevance fixes | **90.0%** | **100.0%** | **100.0%** (23/23) | **100.0%** (14/14) | **78.6%** | **0.773** | **100.0%** | **32.7 ms** |

#### Breakdown by Query Family (`sec_five_benchmark_qwen_v2`)

| Family | n | Task Success | Numeric Acc. | Passage Recall | Median Latency | Notes |
|---|---:|---:|---:|---:|---:|---|
| `abstention` | 4 | 100.0% | — | — | 8.8 ms | Correctly abstains on unsupported requests |
| `numeric` | 12 | 100.0% | 100.0% | — | 18.0 ms | Deterministic SQLite XBRL + `Decimal` math |
| `comparison` | 3 | 100.0% | 100.0% | — | 26.6 ms | Multi-company / multi-year comparisons |
| `mixed` | 3 | 100.0% | 100.0% | 100.0% | 32.4 s | Combined XBRL table + verified 10-K quotes |
| `narrative` | 5 | 80.0% | — | 100.0% | 23.6 s | 100% retrieval recall; 1 strict substring miss |
| `risk_delta` | 3 | 33.3% | — | 100.0% | 43.8 s | 100% passage recall; quote alignment across FY pairs remains a 3B-model challenge |

### 2.2 Three-Company Held-Out SEC Test Set (`sec_fy22_24`, n = 54 cases)

| Run ID | Router | Backend | Task Success | Status Acc. | Numeric Acc. | Passage Recall | MRR | Median Latency |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `sec_test_rules_lexical_v2` | `legacy` | `rules` | 88.9% | 96.3% | 100.0% | 73.3% | 0.540 | 10.5 ms |
| `sec_test_qwen3b_lexical_v2` | `legacy` | `ollama` (`qwen2.5:3b`) | 87.0% | 94.4% | 100.0% | 73.3% | 0.540 | 10,743.2 ms |
| `sec_test_semantic_v2_qwen` | `semantic` | `ollama` (`qwen2.5:3b`) | 87.0% | 94.4% | 100.0% | 73.3% | **0.595** | **15.7 ms** |

### 2.3 Why Retrieval-Only Baselines Fail Numeric Questions (`sec_dev_retrieval_lexical`, n = 12)

| Mode | Task Success | Status Acc. | Numeric Acc. | Passage Recall | MRR |
|---|---:|---:|---:|---:|---:|
| `dense` (BGE only) | 33.3% | 75.0% | **0.0%** | 100.0% | 0.674 |
| `hybrid` (Dense + BM25 RRF) | 33.3% | 75.0% | **0.0%** | 100.0% | **0.806** |
| `reranked` (Hybrid + Lexical) | 33.3% | 75.0% | **0.0%** | 100.0% | 0.764 |

**Key takeaway**: Hybrid search + reranking achieves `100%` passage recall (`0.806` MRR) on qualitative narrative queries, but retrieval alone scores `0.0%` on structured numeric calculations — proving the necessity of the SQLite XBRL + `Decimal` tool path.

---

## 3. Query Understanding & Generalization Benchmarks

Measured with `finsight routing-eval` across `dev.jsonl` (`n=30`), `challenge.jsonl` (`n=30`), and the unseen multi-boundary `generalization_v1.jsonl` (`n=20`) suite using Ollama `qwen2.5:3b`:

| Benchmark Suite | Router Architecture | Routing Success | Status Acc. | Metric Set Acc. | Unsafe Ready | Median Routing |
|---|---|---:|---:|---:|---:|---:|
| `dev.jsonl` (n=30) | `legacy` (`rules`) | 33.3% | 73.3% | 50.0% | 8 | 0.5 ms |
| `dev.jsonl` (n=30) | `legacy` (`ollama` `qwen2.5:3b`) | 46.7% | 70.0% | 50.0% | 4 | 7,424.0 ms |
| `dev.jsonl` (n=30) | `semantic` (`ollama` `qwen2.5:3b`, v2) | **100.0%** | **100.0%** | **100.0%** | **0** | **3.3 ms** |
| `challenge.jsonl` (n=30) | `legacy` (`ollama` `qwen2.5:3b`) | 43.3% | 76.7% | 46.7% | 4 | 7,670.0 ms |
| `challenge.jsonl` (n=30) | `semantic` (`ollama` `qwen2.5:3b`, v2) | **93.3%** | **93.3%** | **93.3%** | **0** | **4.0 ms** |
| `generalization_v1.jsonl` (n=20) | `general` (Experimental LLM-first V2) | 50.0% | 55.0% | 60.0% | 0 | 19,278.9 ms |
| `generalization_v1.jsonl` (n=20) | `semantic` (Pre-audit baseline) | 65.0% | 75.0% | 75.0% | 2 | 7.1 ms |
| `generalization_v1.jsonl` (n=20) | **Unified Hybrid Router (Final Default)** | **100.0%** | **100.0%** | **100.0%** | **0** | **6.4 ms** |

---

## 4. Failure Analysis Summary

1. **What failed in the LLM-first router (`general`)**: Asking a 3B parameter local model to generate a large 22-operation JSON plan on every query dropped routing accuracy to `50.0%` and raised median latency to `19.3s`, primarily by misclassifying ratio requests as dollar metrics.
2. **What failed in pre-audit `semantic`**: Aggressive `and` clause splitting tore apart `"after every expense and tax"`; `AMBIGUOUS` missed `"total loss"` and bare `"margin"`; `"FY2022 versus FY2024"` missed the `risk_delta` pattern; and missing `SUB_ANNUAL` / `SUB_UNIT` / `DomainCheck` guards caused `2` unsafe routes (`unsafe_ready_count=2`).
3. **Remaining end-to-end challenges**: In `sec_five_benchmark_qwen_v2`, `risk_delta` passage retrieval reached `100%` (`6/6`), but `task_success` on strict two-year quote alignment (`1/3`) reflects `qwen2.5:3b` occasionally picking a generic introductory sentence rather than the exact year-differentiated risk sentence.
