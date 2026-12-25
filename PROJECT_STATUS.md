# FinSight AI — Project status

<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## CURRENT STATUS — five-company V2, 2026-12-25

**Active phase:** pre-deployment release candidate acceptance. The original project was pushed
at reported commit `664d08e`; the improvements are on reported local branch
`improve/query-robustness`. New commit, push and CI have not been confirmed.

| Milestone | Observed state |
|---|---|
| Original SEC pipeline, historical benchmark, local UI | Complete for the 3-company baseline |
| Query robustness | Semantic router implemented; dev routing 30/30 after guarded LLM/BGE candidate improvement; routing-only, not answer accuracy |
| Five-company dataset | 15 filings, 11,568 chunks, 135 facts, 0 unresolved after reviewed Amazon derivation |
| Five-company V1/V2 | 24/30 → 27/30 strict success; status 30/30, numeric 23/23, retrieval 14/14, answer passages 11/14 |
| Local regression | 155 passed, 1 skipped, 8 subtests passed on 2026-12-26; NumPy exact retrieval default on Windows |
| V2 case-level failure review | Complete; three failures retained, risk-delta regression documented |
| Five-company frontend/API smoke | Pending; earlier three-company UI tests were completed |
| New Git commit / remote push / CI | Pending verification |
| Docker / cloud deployment | Pending |

**Local demonstration settings:** `sec_five_fy22_24`; `semantic` router;
`ollama`; `qwen2.5:3b`; CPU embedding/reranking; `lexical`; top-k 4.
Evaluation dashboard: `reports/sec_five_benchmark_qwen_v2/metrics.json`.
Keep `sec_fy22_24` intact as a baseline. Do not rebuild either snapshot or run more tuning on the exposed benchmark.

**Latest portability check:** native FAISS is now opt-in because automatic loading
can crash in some Windows environments. The supported default is exact scoped
NumPy inner-product retrieval. Docker Compose now seeds the fictional `demo`
snapshot into its named volume on first start; Docker build/run is still unverified
in this workspace because Docker was unavailable.

**Next step:** [five-company release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md), starting with local API/UI.
[Final V2 benchmark and limitations](docs/FIVE_COMPANY_FINAL_EVALUATION.md).

### Historical status records (retained below)

The earlier checkpoints below describe the prior stages, not the active release candidate.


**Last updated: 2026-12-25** · Active stage: Chapter 18A — pre-deployment query robustness (initial GitHub publication complete; local upgrade verification pending)

This is the single entry point for resuming the project. It records observed
results on the developer's Windows machine and marks untested steps explicitly.
Read [the experiment log](docs/EXPERIMENT_LOG.md) for measurements and
[the run guide](docs/RUN_GUIDE.md) for installation and commands.

## Goal and scope

A local-first, evidence-grounded corporate financial research application that
combines document retrieval, structured accounting facts, controlled financial
calculations and comparative analysis. It is a solo placement project, not an
investment adviser, live market platform, fine-tuned model, or multi-tenant
production service.

## Current working configuration

| Setting | Value |
|---|---|
| Project root (Windows) | `D:\FinSight-AI` |
| Environment observed | `rag` (PowerShell) |
| Snapshot | `sec_fy22_24` — historical FY2022–2024, not latest filings |
| Companies | AAPL, MSFT, GOOGL |
| Raw documents | 9 original Form 10-K filings |
| Parsed chunks | 7,090 (2,021 narrative, 5,069 table records, reported) |
| Verified fact rows | 81 normalized rows; no unresolved facts in reported validation |
| Chunking | 220 words, 35 words overlap for narrative; table rows separate |
| Embedding | `BAAI/bge-small-en-v1.5` (384 dimensions) |
| Index | Scoped exact inner-product search; FAISS export present; NumPy fallback |
| Generator | Ollama `qwen2.5:3b`, existing instruct model tag, observed short ID `357c53fb659c` |
| Hardware | CPU embedding/reranking selected in the laptop session; Ollama controls its own device |
| Retrieval | Dense + BM25 + RRF; lexical & BGE reranking supported |
| Selected reranker | Lexical; benchmark configuration, top-k 4, agentic mode |
| Evaluation split | 101 dev, 54 held-back test, 8 previously exposed smoke cases |

**Configuration:** selected Ollama tag qwen2.5:3b (now also the Ollama fallback default). Set FINSIGHT_OLLAMA_MODEL explicitly for reproducibility. Optional HF/Colab 7B is separate. Legacy router remains the runtime default unless configured; choose semantic explicitly for upgrade testing. Historical scores below are legacy-router results.

Snapshot structural validation reported `status: ok`. Index fingerprints reported:

- chunks SHA-256: `2d6d8ea73b6533917c0b9d7a56668632227fc9274e89a261480f6b682289d5ef`
- vectors SHA-256: `838dc1c443cb2fba7ccc7c166e80bd5076f9ca1f8385cd92eee85d8dfaaff345`

These identify the observed local build; confirm current hashes before comparing new runs.

## Implementation and verification tracker

| Phase | Status | Evidence / next checkpoint |
|---|---|---|
| Environment and synthetic demo | Complete | Demo CLI returned a cited synthetic excerpt |
| Real SEC data ingestion | Complete | 9 filings, source/accession/checksums in manifest |
| HTML parsing and chunking | Complete for snapshot | Microsoft repeated-header fix; 7,090 chunks |
| XBRL normalization and SQLite | Complete for snapshot | 81 selected, 0 unresolved; source facts cross-checked |
| BGE embeddings and index | Complete | 7,090 × 384, FAISS export |
| Structured output schema | Implemented, exercised | Typed Ollama plans/quotes; validation diagnostics |
| Query-scope guard and plural fix | Implemented, exercised | Mixed multi-company query retained requested metric |
| Financial tools | Tested on examples + rules dev | Exact Decimal results; 90/90 expected numeric fields in rules dev |
| Multi-company comparison | Tested | AAPL/MSFT FY2024 margin 31.51% / 44.64% |
| Multi-year risk comparison | Partial | Rules answered Alphabet example; Ollama returned no supported excerpts |
| Evidence verification and repair | Exercised | Invalid excerpt rejected, deterministic repair verified |
| Evaluation set preparation | Complete | 123 numeric labels cross-checked; 40 added cases, 30/30 text references present locally |
| Deterministic development baseline | Complete | 92/101 strict task successes; 5/15 answer passage labels |
| Dense/hybrid/lexical retrieval ablation | Complete | 12 dev queries, all 15 reference labels retrieved |
| BGE neural retrieval ablation | Complete | 14/15 recall; MRR 0.5764; median 29.59 s; lexical selected |
| Post-plural full test suite | Superseded | Final V2 regression below |
| Qwen end-to-end development pilot | Complete | Rules 17/26, Qwen 18/26 strict success |
| Development failure analysis | Complete | All 52 predictions and both run configs reviewed; real evidence selection issues plus valid alternative excerpts |
| Evidence-selection patch | Applied; rules v2 measured | 24/26 strict success, 13/15 passage coverage, 15/15 numeric accuracy |
| Full post-patch local test suite | Complete (reported) | 66 passed, 1 skipped in 10.17 s; skip reason not reviewed |
| Qwen post-patch development pilot | Complete | 26/26 strict success, 15/15 numeric fields, 15/15 answer reference labels |
| Held-back 54-case evaluation | Both runs complete | Rules 48/54, Qwen 47/54; both 44/44 numeric fields; final config/prediction review pending |
| Real-data FastAPI and React UI | Functional checks complete (reported) | 7 planned checks plus current-price check; source-link opening and full semantic review not independently confirmed |
| Initial GitHub upload | Complete (reported) | main commit 664d08e pushed successfully |
| Query robustness upgrade | Implemented in patch, real-data testing pending | 101 offline tests; targeted fixture 4/18 → 18/18 routes; actual Qwen+BGE pending |
| GitHub CI, Docker/cloud | Pending | Verify Actions, then Docker/cloud after upgrade evaluation |
| Public FinanceBench track | Optional, not run | Keep separate if attempted |

## Observed development findings (not final held-back results)

- Rules agentic development: 91.09% task success (92/101), 100% numeric accuracy
  (90/90 expected fields), 100% reference retrieval recall (15/15), 33.33% answer
  passage coverage (5/15). Nine strict failures; one is a valid alternate excerpt.
- Development retrieval comparison: hybrid achieved MRR 0.8056; dense 0.6736;
  hybrid + lexical reranker 0.7639. All retrieved 15/15 reference labels. Lexical
  reranking did not improve MRR over hybrid on this small sample.
- BGE neural reranking: 93.33% recall (14/15), MRR 0.5764, 33.33% answer coverage,
  median 29.59 s. Lexical selected for CPU agentic pilot; plain hybrid had best MRR.
- Paired 26-case pilot: Qwen 69.23% strict success vs rules 65.38%; both
  15/15 numeric fields and 5/15 answer passage coverage. Qwen answered all
  five abstention tasks correctly; document-bearing success counts unchanged.
  Qwen recall 14/15, rules 15/15. Diagnose eight Qwen strict failures before
  final freeze.
- Case-level review confirmed suboptimal evidence selection, truncated repair,
  a Qwen composition timeout, and one Qwen reference retrieval miss. A
  topic-aware full-chunk sentence selection patch improved the rules pilot to
  24/26 strict successes and 13/15 answer passage coverage. Two strict mixed failures remained under rules V2; Qwen V2 passed 26/26,
  including 3/3 mixed. Qwen median latency observed at 18.80 s, vs 33.56 s V1.
  The dev pilot was used during tuning; semantic review of v2 predictions remains pending. Final local pytest and both test runs subsequently completed.
- Fixing routing/formatting does not guarantee semantic answer completeness.
  Evidence selection, chunk-boundary truncation and irrelevant out-of-domain
  answers remain issues. Citation ID validity is structural only.

See the [experiment log](docs/EXPERIMENT_LOG.md) for numbers, denominators,
report paths and limitations. Never present the fixture or rules baseline as
Qwen's final benchmark.

## Held-back outcomes (2026-12-25)

- Rules strict success 48/54 (88.89%), Qwen 47/54 (87.04%); status 52/54 versus 51/54.
- Both numeric fields 44/44, reference retrieval 11/15, answer coverage 7/15, MRR 0.5397 and citation ID validity 100%.
- Both document-bearing task success 6/12; weak mixed and risk-delta coverage. Qwen has one additional abstention status mismatch.
- Median latency rules 10.52 ms; Qwen 10.74 s. P95 rules 633.85 ms; Qwen 64.19 s.
- Retain Qwen for LLM-assisted demonstration; rules is the faster, slightly higher-scoring test baseline. No test-driven tuning.
- Actual final case-level semantic analysis and matching run-config hashes remain to be reviewed. See [final report](docs/FINAL_EVALUATION_REPORT.md) for counts, flagged cases and limitations.

## Local application results (2026-12-25)

All seven planned smoke checks and one additional unsupported-topic query were
completed on Windows. MSFT FY2023 net income $72.36B, AAPL FY2024 operating
margin 31.51%, mixed AAPL/MSFT margins 31.51%/44.64% and risk excerpts, Alphabet
FY2023/FY2024 side-by-side disclosures, safe rejection of unsupported prices and
real evaluation report rendering were observed. The mixed trace confirms SQL,
decimal calculator and two document searches, with model planning corrected by
the scope guard. See [local application test report](docs/LOCAL_APPLICATION_TEST_REPORT.md)
for timing, caveats, and all observations. Not a production deployment.

## Resume here — next human action

Initial GitHub publication succeeded: dipankar-datasci/FinSight-AI, commit 664d08e on main. The downloaded GitHub ZIP is the authoritative pre-upgrade source. The new patch has not been pushed or executed on Dipankar's real SEC snapshot.

**Chapter 18A:** [Follow the query robustness guide](docs/QUERY_ROBUSTNESS.md). Apply the patch on a feature branch in the existing Windows project. Preserve data, private environment, report folders and legacy results. Run tests and paired routing dev comparisons; review actual failures and run end-to-end regression. Only then expand to five companies in a new snapshot. CI, Docker and cloud remain pending.

See [DEVELOPMENT_JOURNAL.md](DEVELOPMENT_JOURNAL.md) for the chronological problem/fix record. Append an entry after each future milestone.

## Updating this tracker

After a completed command, record date, exact command, report directory,
configuration, observed outcome and remaining issue. Move status only when
output is verified. Add any code fix to [CHANGELOG.md](CHANGELOG.md). Keep
[maintenance instructions](docs/MAINTENANCE.md) as the stable operating procedure.
