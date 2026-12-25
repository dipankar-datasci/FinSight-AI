# FinSight AI — Project status

**Last updated: 2026-12-25** · Active stage: Chapter 18 — GitHub repository preparation (Chapter 17 local full-stack checks complete; Chapter 15 post-hoc case review pending; Chapter 16 optional/deferred)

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

**Configuration warning:** code defaults and `.env.example` still name 7B as
the generic fallback. Set `FINSIGHT_OLLAMA_MODEL=qwen2.5:3b` explicitly in
every new terminal/session until you intentionally change the default configuration.
Do not confuse the optional HF/Colab 7B path with the selected local model.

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
| GitHub upload, CI, Docker/deployment | Pending | Verify locally and record actual commits/runs/deployment |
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

**Chapter 18: prepare GitHub repository.** No code, index or data rebuild
required for this documentation milestone. Keep the local runtime snapshot and
detailed evaluation reports on the laptop; do not publish credentials or large
generated artifacts.

From a new PowerShell terminal:

```powershell
cd D:\FinSight-AI
git --version
git status --short --branch
git remote -v
```

If Git reports that the folder is not a repository, this is normal before
initialization. Do not initialize over an existing Git repository or overwrite
an existing remote. Review remotes privately (redact secrets in any output
shared). Follow [DEPLOYMENT.md](docs/DEPLOYMENT.md#github-workflow) for the new
or existing repository path and safe staging checklist. Human actions:
inspect .gitignore and tracked files, create remote if necessary, authenticate,
commit and push. Record the actual commit hash and CI result after verification.

To relaunch the tested local UI, follow [RUN_GUIDE.md](docs/RUN_GUIDE.md) Part 8.
Keep both evaluation folders unchanged; post-hoc review remains pending.
GitHub, Docker, CI and cloud deployment have not yet been verified.

## Updating this tracker

After a completed command, record date, exact command, report directory,
configuration, observed outcome and remaining issue. Move status only when
output is verified. Add any code fix to [CHANGELOG.md](CHANGELOG.md). Keep
[maintenance instructions](docs/MAINTENANCE.md) as the stable operating procedure.
