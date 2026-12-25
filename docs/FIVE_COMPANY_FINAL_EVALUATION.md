# FinSight AI — five-company V2 evaluation and failure review

**Recorded:** 2026-12-25 (local development, IST).  
**Decision:** retain the V2 pipeline as the local release candidate. Stop tuning on this benchmark. Complete five-company application smoke tests, source-control review and CI before Docker/cloud work.

## 1. Scope and configuration

| Item | Value |
|---|---|
| Snapshot | `sec_five_fy22_24` |
| Companies | Apple (AAPL), Microsoft (MSFT), Alphabet (GOOGL), Amazon (AMZN), Meta (META) |
| Fiscal years | FY2022–FY2024, historical annual reports |
| Corpus | 15 SEC Form 10-K filings, 11,568 chunks (3,675 text, 7,893 table) |
| Financial facts | 135 normalized facts (132 direct, 3 reviewed Amazon liabilities derivations), zero unresolved after reviewed repair |
| Embedding | BAAI/bge-small-en-v1.5, 384 dimensions, FAISS export |
| Generator | Ollama qwen2.5:3b; no fine-tuning |
| Retrieval configuration | semantic query router, agentic mode, lexical reranking, top-k 4 per group |
| Environment | Windows, Python 3.12.7, LangGraph 1.3.5, CPU embedding/reranking, 8 GB RAM laptop |

The older three-company snapshot `sec_fy22_24` remains intact and is the reproducible historical baseline. No rebuild, larger model, new companies or new fiscal years are required for this milestone.

V2 adds focused topic-aware sparse retrieval to the candidate union, topic-sensitive reciprocal-rank fusion and relevance filtering; it also improves evidence extraction/selection. The structured SQL and Decimal calculation path remains independent of model-generated amounts. The local regression suite was reported as 131 passed, 1 skipped (8.82 s) with the legacy environment setting. The skip reason was not supplied. The semantic/Ollama path is separately exercised by the benchmark.

## 2. Benchmark protocol

The same compact, reviewed 30-case benchmark was used for both versions: 12 numeric, 3 comparison, 3 mixed, 5 narrative, 3 risk-delta and 4 abstention. It contains 23 numeric fields and 14 reference passage labels. The source-anchor check confirmed 30 cases, 23 numeric fields and 14/14 passage anchors; that preflight is not retrieval or answer evaluation.

Task success is the evaluator's strict conjunction of expected status, all labeled numerical fields and all reference passage requirements and valid citation IDs. Gold passage coverage counts chosen/cited reference matches; retrieval recall counts reference matches in retrieved chunks, including candidates not selected in the final answer. Citation ID validity checks whether referenced IDs are valid, not whether the answer covers every pertinent risk or the citation is semantically sufficient. MRR measures reciprocal rank of retrieved reference passages over document-bearing queries.

The case definitions and source were reviewed against the supplied original filing material before evaluation. However, V1 failures informed V2 development. This is an **exposed development/regression comparison**, not a sealed independent test or a measured population-wide accuracy estimate. Never combine scores from the original 54-case suite and these 30 cases as if they were independent or identical benchmarks.

## 3. Measured outcome

| Metric | V1 | V2 | Interpretation |
|---|---:|---:|---|
| Strict task success | 24/30 (80%) | 27/30 (90%) | +10 percentage points, net +3 cases |
| Status accuracy | 30/30 | 30/30 | unchanged |
| Numeric field accuracy | 23/23 (100%) | 23/23 (100%) | unchanged |
| Retrieval reference recall | 9/14 (64.29%) | 14/14 (100%) | five additional reference labels retrieved |
| Reference passage coverage in answers | 7/14 (50%) | 11/14 (78.57%) | four additional labels selected |
| MRR | 0.5909 | 0.7727 | higher on this suite |
| Citation ID validity | 53/53 (100%) | 53/53 (100%) | not a semantic-correctness claim |
| Median latency | 29.50 ms | 32.65 ms | dominated by inexpensive structured/safe requests |
| P95 latency | 49,715.65 ms | 43,839.52 ms | observed tail reduction in one run |

| Family | V1 success | V2 success |
|---|---:|---:|
| Numeric | 12/12 | 12/12 |
| Comparison | 3/3 | 3/3 |
| Mixed | 1/3 | 3/3 |
| Narrative | 2/5 | 4/5 |
| Risk delta | 2/3 | 1/3 |
| Abstention | 4/4 | 4/4 |

V2 document-bearing success is 8/11 versus V1 5/11. All four abstention responses contain no claims and no financial table rows. V2 risk-delta strict success regressed even though recall improved. The median narrative latency was 23.56 s, mixed 32.40 s, risk delta 43.84 s. Risk-delta P95 reached 101.63 s on three cases; such small-family percentiles are unstable. Overall median is not representative of LLM answer time.

## 4. Paired case review

The supplied V1 and V2 prediction files each contain 30 unique cases with exactly matching case definitions. Summing the stored scoring fields reproduces the headline denominators. Four cases changed from fail to pass (five-v1-13, -14, -21, -23); five-v1-26 changed from pass to fail. The other 23 successes remained successes and two failures remained failures.

| V2 failure | Reference retrieval | Answer coverage | Reviewed finding |
|---|---|---|---|
| five-v1-17 — Meta FY2022 dependence on mobile operating systems | 1/1 | 0/1 | The labeled passage `ad70e3590e1a7cdfbd41ec74` is ranked third. The answer instead cites `413609d844822cc79363b038`, which supports the dependence risk and consequences for growth, engagement, monetization and results. A relevant alternative, but it misses the strict labeled passage. |
| five-v1-24 — Amazon FY2022 vs FY2024 third-party inventory and demand forecasting | 2/2 | 1/2 | Both anchors are retrieved (`5fd62ded808dd60f2ab72c90`, `f556ec34b75fd98f07a45739`). The FY2022 selected excerpt `b039163f223288e4bffe2ce2` covers broader inventory risk; FY2024 is specific. The year pair does not fully answer the same narrow subtopic. |
| five-v1-26 — Microsoft FY2022 vs FY2024 state-sponsored cybersecurity threats | 2/2 | 1/2 | Both labeled anchors are retrieved (`d094ecafe3b2fbeef110bd0b`, `188a87e5afc778842e3b0782`). The FY2022 answer selects generic security controls and regulation (`5587ce7f57d0e9d3dcd7a65f`); FY2024 is specific. This is a real strict evidence-selection regression relative to V1. |

For both risk-delta examples the comparison is explicitly qualified as comparison of retrieved wording, not a finding that actual risk increased or that a topic was absent from the entire earlier filing. Valid alternative evidence in the Meta case should be captured in future rubric design, not retroactively turn a failure into a pass. Retain the measured **27/30** score.

## 5. Reproducibility and limitations

Compact, unchanged metrics, run configs, failure lists and CSV summaries are provided in [evaluation_artifacts/five_company](evaluation_artifacts/five_company/). The byte-identical benchmark definition is included there for archival reproducibility; runtime evaluation continues using the original locally reviewed case file under the snapshot. Raw SEC inputs, vectors, SQLite database, detailed prediction logs and source-review audit are retained locally, not shipped with this documentation patch.

The two run configs match in all fields except code hash and creation timestamp. The actual bundled case-file bytes match both recorded case hashes.

| Hash (SHA-256) | Value |
|---|---|
| Benchmark cases | `d27e3c674722a2ca173c734aef2c66505d181b3786da3108ab2df8b541727b6b` |
| Index | `40df1bf96af597a8f8ef45758197be25a25652d6588680b61f825ab1c556a55a` |
| Manifest | `014e9f53916b380fa6be1313681db30bf6e8ea585386a7241ec02f8ec8467a77` |
| Facts | `4a683e6d7e016b01d2da89f93193f657f774a065fc3ec7531a249272fc9ce212` |
| V1 code | `447a026a7514b7391f7d212f61a5e572562edaa91c35ba20d3e5783b0631b747` |
| V2 code | `227ffcdf391e72f6c3459173a4ed2ef335628e8b0fcb8cf514bb25b7b271ec92` |

V1/V2 are one run each; no repeated sampling, seed controls, immutable Ollama model digest or immutable embedding revision was recorded. The report shows an observed paired improvement, not causal proof for each V2 component. Known limitations: fixed coverage of five large US companies and three years, limited metric catalog, extractive narrative and incomplete same-topic matching across years, slow local narrative generation, no external benchmark, no validated live-market forecasting or advice, no production concurrency/security/deployment claim. Do not claim universal 100% accuracy merely because 23 numeric fields passed.

## 6. Decision and recommended maintenance

Freeze the evaluated V2 configuration. Keep the V1/V2 reports, facts and index. Use the release guide for local UI acceptance, commit and CI. If future research extends narrative coverage, build a new held-back suite with multiple acceptable gold passages and paired-year facet requirements before another tuning cycle. No additional model upgrade or data expansion is needed for the current portfolio release.
