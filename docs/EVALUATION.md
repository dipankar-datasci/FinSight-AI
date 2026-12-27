# Evaluation Methodology & Historical Release Results

FinSight AI separates **end-to-end answer/retrieval evaluation** (`finsight evaluate`), **query routing benchmarks** (`finsight routing-eval`), and **feature/API verification** (`pytest`). All metrics below were measured locally on CPU using `BAAI/bge-small-en-v1.5` and Ollama `qwen2.5:3b` (`lexical` reranker).

## Current scoring contract: strict-v2

New answer evaluations record `scoring_version`, `benchmark_role`, case
count, case hash, snapshot hashes, model settings and code hash in the run
configuration. The five-company v1 cases were repeatedly used for development;
their results must be described as **development regression**, even if every
case passes. Older reports without a scoring version use the historical
contract and should not be compared directly with strict-v2 task success.

A successful strict-v2 case requires the expected status, all labeled numeric
cells (single matching row with correct unit and tolerance), all labeled
grounded passages, no extra or duplicated numeric predictions, no claims
outside labeled issuer/year groups, and verifiable source references for every
answer item. Abstention cases must not return substantive answer content.
Diagnostic non-valued missing rows are allowed on non-answered responses.

Metrics:
- **Expected numeric cell accuracy**: correctly matched gold cells / all gold cells.
- **Numeric precision**: correctly matched gold cells / all predicted valued or successful rows.
- **Numeric scope accuracy**: fraction of cases without extra or duplicate numeric predictions.
- **Citation ID reference validity**: evidence-ID references found in returned citations.
- **Snapshot citation validity**: references matching actual snapshot citation identity,
  text, issuer/year, document and source URL.
- **Answer item grounding**: returned rows/claims with nonempty source references
  that support the issuer/year, metric or ratio input lineage, or exact quote.
- **Gold passage coverage**: labeled passages present in verified output quotes.
- **Retrieval recall and MRR**: labeled passages found in retrieved chunks and
  reciprocal rank of the first such chunk.

Missing evidence references reduce item grounding, even when the ID-validity
denominator is empty. These are automated structural/source checks, not a human
judgment of every answer, relevance of every same-scope quote, or independent
verification of extracted XBRL values. A frozen challenge should be authored
and checked against original filings before its first model run; never tune
on it and keep calling it unseen. `--benchmark-role frozen_challenge` records
the author's declared role, not an independent certification.

The tables below are historical pre-strict-scoring runs retained for
reproducibility; they are not current strict-v2 results.

---

## 1. Phase 5 Release Benchmark Results (`2026-12-26`)

### 1.1 Five-Company End-to-End SEC Benchmark (`sec_five_fy22_24`, n = 30 cases)

| Run | Snapshot / Model | Task Success | Status Acc. | Numeric Acc. | Passage Recall | Gold Coverage | MRR | Citation ID Validity | Median Latency | p95 Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Release (`reports/release_benchmark`)** | `sec_five_fy22_24` / `qwen2.5:3b` / `semantic` | **86.67%** (`26/30`) | **96.67%** (`29/30`) | **95.65%** (`22/23`) | **100.0%** (`14/14`) | **78.57%** (`11/14`) | **0.7727** | **100.0%** | **72.68 ms** | **65.86 s** |
| *Archived v2 (`docs/evaluation_artifacts/five_company/v2`)* | `sec_five_fy22_24` / `qwen2.5:3b` / `semantic` | 90.0% (`27/30`) | 100.0% (`30/30`) | 100.0% (`23/23`) | 100.0% (`14/14`) | 78.57% (`11/14`) | 0.7727 | 100.0% | 32.65 ms | 43.84 s |

#### Breakdown by Query Family (`reports/release_benchmark`)

| Family | n | Task Success | Status Acc. | Numeric Acc. | Passage Recall | MRR | Median Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| `abstention` | 4 | 100.0% | 100.0% | — | — | — | 9.50 ms |
| `comparison` | 3 | 100.0% | 100.0% | 100.0% (`8/8`) | — | — | 31.74 ms |
| `mixed` | 3 | 100.0% | 100.0% | 100.0% (`3/3`) | 100.0% | 0.6111 | 40.85 s |
| `narrative` | 5 | 80.0% | 100.0% | — | 100.0% | 0.8667 | 29.22 s |
| `numeric` | 12 | 91.67% | 91.67% | 91.67% (`11/12`) | — | — | 22.36 ms |
| `risk_delta` | 3 | 33.33% | 100.0% | — | 100.0% | 0.7778 | 65.86 s |

---

### 1.2 Query Routing Regression & Frozen Holdout (`routing-eval`, Ollama `qwen2.5:3b`)

| Suite | Dataset Role | n | Routing Success | Status Acc. | Metric Set Acc. | Unsafe Ready | Median Routing | Artifact |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `generalization_v1.jsonl` | Regression check | 20 | **100.0%** (`20/20`) | **100.0%** | **100.0%** | **0** | **9.15 ms** | `reports/release_router_regression` |
| **`release_holdout.jsonl`** | **Frozen unseen holdout** | 20 | **90.0%** (`18/20`) | **95.0%** | **90.0%** | **0** | **4.38 ms** | `reports/release_router_holdout` |
| `dev.jsonl` | Historical dev suite | 30 | 100.0% (`30/30`) | 100.0% | 100.0% | 0 | 7.25 ms | `reports/route_dev_unified_qwen` |
| `challenge.jsonl` | Historical challenge suite | 30 | 93.33% (`28/30`) | 93.33% | 93.33% | 0 | 8.33 ms | `reports/route_challenge_unified_qwen` |

> **Holdout Hygiene**: `configs/robustness/release_holdout.jsonl` was authored once and frozen before testing; zero router edits were made after viewing its `90.0%` (`0` unsafe ready) score.

---

### 1.3 Automated Test Suite (`pytest`)

- **Total Executed**: `146` tests (`145 passed, 1 skipped` optional GPU/model test).
- Covers core retrieval/XBRL/router invariants plus F1–F4 product tests:
  - `tests/test_filing_scope.py` (strict `doc_id` filtering, cross-company/year rejection, `revenue_growth_pct` single-filing guard, duplicate manifest `409`, `extra="forbid"` `422`)
  - `tests/test_app_store.py` (separate SQLite DB isolation, watchlist persistence across restarts, snapshot compatibility flagging)
  - `tests/test_memos.py` (memo CRUD, server provenance check rejecting fake/cross-scope `request_id`, notes update, Markdown export)
  - `tests/test_screening.py` (exact boundary `1.0` pass vs `0.99` flagged, missing prior year, invalid threshold `400`, no qualitative false `pass`, memo attachment)
  - `tests/test_api_and_generalization.py` (`/analytics`, `/evaluations`, `/evidence/{id}`, generalization guards)

---

## 2. Release Benchmark Failure Analysis (`reports/release_benchmark/failure_analysis.md`)

1. **`five-v1-08` (1 of 12 `numeric`)**: `"How much cash did Amazon generate through its day-to-day operating activities in FY2022?"` fell back safely to `clarification_needed` rather than guessing an unverified metric (`0` unsafe numeric errors).
2. **`five-v1-17` (1 of 5 `narrative`)**: Retrieval achieved `100%` passage recall across all 5 narrative cases, while 1 strict gold-passage selection missed exact alignment.
3. **`five-v1-24`, `five-v1-26` (2 of 3 `risk_delta`)**: Both retrieved the target filing sections (`100%` passage recall) and matched 1 of 2 gold passages; 1 call timed out at the `120s` Ollama CPU read limit and degraded cleanly via deterministic fallback quotes without crashing.
