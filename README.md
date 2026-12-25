# FinSight AI
### Agentic RAG-based corporate financial risk & comparative intelligence

FinSight AI is a local-first corporate research platform. It retrieves annual filing evidence, queries standardized XBRL financial facts, calculates ratios with exact decimal arithmetic, and compares disclosed risks across fiscal years. It is designed for a solo placement project, **not** a trading platform or provider of investment recommendations.


<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## Current release candidate — five-company V2 (2026-12-25)

**Current stage:** core implementation and expanded-data development benchmark complete;
five-company local UI acceptance, feature-branch publication/CI, Docker and cloud pending.

- Historical SEC snapshot: `sec_five_fy22_24`, AAPL/MSFT/GOOGL/AMZN/META, FY2022–2024, 15 filings, 11,568 chunks, 135 normalized facts (three reviewed derivations), zero unresolved.
- Agentic RAG: guarded semantic query router, BGE-small-en-v1.5 embeddings, hybrid retrieval, lexical reranker, Qwen2.5:3b via Ollama, safe SQL and exact Decimal calculations.
- Reviewed 30-case **exposed development/regression benchmark**: V1 24/30 (80%) → V2 27/30 (90%) strict task success; numeric 23/23, retrieval reference recall 14/14, answer reference coverage 11/14, citation ID validity 53/53.
- Reported regression suite: 131 passed, 1 skipped. Numeric and mixed workflows performed well on the compact suite; narrative latency and paired-year evidence selection remain limitations.

Read [current evaluation and failure review](docs/FIVE_COMPANY_FINAL_EVALUATION.md),
[release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md), [project status](PROJECT_STATUS.md)
and [living development journal](DEVELOPMENT_JOURNAL.md).

The older three-company benchmark, commands and progress notes retained below are historical;
use the five-company release checklist for the current local demonstration. No live market or investment advice.

## Project status — 2026-12-25

**Resume from [PROJECT_STATUS.md](PROJECT_STATUS.md)** for the current working
snapshot, milestones, known issues and the exact next command. Track code fixes
in [CHANGELOG.md](CHANGELOG.md) and measured runs in
[docs/EXPERIMENT_LOG.md](docs/EXPERIMENT_LOG.md). The
[maintenance guide](docs/MAINTENANCE.md) explains how to keep these files current.

The active real historical snapshot contains fifteen FY2022–2024 SEC reports
across AAPL, MSFT, GOOGL, AMZN and META, 11,568 parsed chunks, 135 normalized
facts and a 384-dimensional BGE embedding index. The earlier three-company,
nine-filing snapshot remains a preserved historical baseline. The local LLM
selected for this implementation is Ollama `qwen2.5:3b`. The reviewed
evaluation set has 101 development, 54 held-back test and 8 exposed smoke cases.
Deterministic development and all four retrieval comparisons have been measured;
lexical is selected for the CPU agentic pilot. The paired 26-case pilot is
complete (rules 17/26, Qwen 18/26 strict successes; both 15/15 numeric fields
and 5/15 answer passage labels). Failure diagnosis is complete; the post-patch rules pilot achieved 24/26 strict
successes, 15/15 numeric fields and 13/15 answer reference labels. Qwen v2 achieved 26/26 strict successes, 15/15 numeric fields and 15/15 answer
reference coverage on the same pilot. Local regression: 66 passed, 1 skipped. The frozen 54-case test yielded 48/54 strict successes for rules (88.89%) and 47/54 for Qwen (87.04%). Both achieved 44/44 numeric fields, 11/15 reference retrieval recall and 7/15 reference passage coverage in answers. These are strict benchmark results, not semantic answer accuracy. Qwen remains the selected demonstration model, not the accuracy winner. See [the final evaluation report](docs/FINAL_EVALUATION_REPORT.md) for limitations and the seven flagged Qwen cases. Real-data React/FastAPI functional testing completed locally: financial queries, calculated margins, narrative RAG, mixed tool calling, multi-year disclosure comparison, guarded unsupported requests and the evaluation dashboard. See [local application test report](docs/LOCAL_APPLICATION_TEST_REPORT.md) for observations and limitations. Initial GitHub publication completed (reported commit 664d08e). Next is query robustness testing before CI, Docker and cloud deployment.

## Query robustness upgrade (Chapter 18A)

See [query robustness guide](docs/QUERY_ROBUSTNESS.md) for upgrade, routing comparisons, actual Qwen/BGE checks, full-answer regression and optional five-company expansion. The selectable semantic router improves query understanding with guarded metric mapping, clause splitting and scope checks. Legacy remains available. Historical scores above are unchanged; the upgrade has passed offline tests, not yet real-data evaluation.

Read and maintain the [development journal](DEVELOPMENT_JOURNAL.md) for the complete chronological implementation history, problems, improvements, evidence and next actions.

## Start here

Read **[docs/RUN_GUIDE.md](docs/RUN_GUIDE.md)** for every Windows/PowerShell command, real SEC data setup, Colab, evaluation and deployment. The ZIP contains source code, configuration, tests, an offline fixture generator, React dashboard, Docker and CI. It intentionally does not bundle GPU model weights, downloaded SEC reports or FinanceBench PDFs. Those are collected or downloaded by you.

### Quick start — fully offline after installing open-source dependencies

From the extracted `FinSight-AI` folder in Windows PowerShell (Python 3.11 or 3.12; Node.js 22 LTS):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m finsight demo-init --snapshot demo
python -m pytest -q
python -m finsight ask --snapshot demo --backend rules --tickers ALP --years 2024 --question "Compare revenue and supply chain risks"
```

The demo deliberately uses **fictional companies and data**, feature-hashed lexical vectors and a deterministic routing/excerpt-selection backend. It tests the same project plumbing without downloading a language model. Do not confuse this with the pretrained semantic RAG mode.

Build and serve the dashboard:

```powershell
cd frontend
npm ci
npm run build
cd ..
$env:FINSIGHT_SNAPSHOT="demo"
$env:FINSIGHT_BACKEND="rules"
python -m uvicorn finsight.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Use **http://127.0.0.1:8000/docs** for interactive API documentation.

## Real-data implementation

1. Set a real SEC User-Agent contact in `.env` (copy `.env.example`).
2. Use the SEC data ingestion, HTML parser and XBRL normalization commands in the run guide.
3. Manually verify snapshot financial mappings and parsed risk sections; inspect reports.
4. Install the ML dependencies and build a BGE embedding index.
5. Run the selected Qwen2.5-3B locally using Ollama (set the tag explicitly); the optional HF/Colab backend is a separate configuration.
6. Use the measured lexical reranker selection in the LangGraph development pilot; keep BGE neural reranking optional.
7. Build independently reviewed evaluation cases and report measured results.

### Core architecture

```mermaid
flowchart LR
  SEC[SEC annual filing HTML] --> Parse[Sections and table rows]
  Parse --> Idx[BGE vectors + BM25]
  Facts[SEC Company Facts JSON] --> Norm[Period and accession validation]
  Norm --> DB[Read-only SQLite]
  Q[User question + scope] --> P[LangGraph planning]
  P --> R[Hybrid / RRF / rerank]
  P --> SQL[Validated query plan + SQL]
  Idx --> R
  DB --> SQL
  SQL --> Calc[Decimal calculators]
  R --> Verify[Evidence checks and bounded retries]
  Calc --> Verify
  Verify --> UI[FastAPI + React research dashboard]
```

### Features and design decisions

| Layer | Implementation |
|---|---|
| Ingestion | SEC submissions + official annual filing and Company Facts URLs, rate limiting, caching, manifest and checksums |
| Document retrieval | Heading-aware 220-word/35-word-overlap narrative chunks and table row serialization; BGE-small dense embeddings, BM25, RRF, lexical or BGE cross-encoder reranking |
| Financial analysis | Canonical fact allowlist, source period and accession validation, read-only parameterized SQL, Decimal ratios |
| Agentic RAG | Actual LangGraph graph, schema-constrained planning, query-scope guard, controlled tools, scoped retries, quote verification and partial/unsupported responses |
| Grounding | Immutable source identifiers and exact extractive citations; charts use calculator/fact results only |
| Model | Rule backend for offline demonstration; Ollama and Transformers HF for actual language-model-assisted planning and evidence selection |
| UI/API | React/Vite, FastAPI, source drawer, comparison charts, calculation lineage, traces, optional evaluation view |
| Evaluation | Synthetic case suite, source-reviewed real-data benchmark, separate optional FinanceBench page retrieval |
| Deployment | Local Docker Compose with an auto-initialized fictional fixture, CPU CI, optional cloud guidance |

The model selects extractive quotes rather than writing uncontrolled financial prose. This deliberately trades fluent synthesis for auditable evidence. An exact excerpt can still be irrelevant, incomplete or misleading in isolation; semantic support requires human assessment. Risk comparison describes retrieved wording, not true risk severity. The SQL path is **constrained Text-to-SQL**, not arbitrary model-authored SQL. No vision, VLM, fine-tuning, multi-agent supervisor or graph database is needed.

## Repository guide

```
FinSight-AI/
  src/finsight/       Core Python package, CLI, ingestion, facts, retrieval, agent, evaluation, API
  frontend/          React dashboard and lockfile
  configs/           Initial company/year universe
  data/              Generated locally (snapshot artifacts, not committed)
  tests/             Offline unit and end-to-end integration tests
  notebooks/         Google Colab notebook
  docs/              Run guide, architecture, data, evaluation, experiment log, maintenance, deployment, interview
  reports/           Historical smoke report and local measured run outputs
  PROJECT_STATUS.md  Live progress and resume instructions
  CHANGELOG.md       Record of changes and regression fixes
  Dockerfile         Multi-stage frontend/backend image
  compose.yaml       Local deployment
  .github/workflows/ci.yml
```

## Evaluation (do not misrepresent fixture results)

```powershell
python -m finsight make-eval --snapshot demo --out data/demo/eval
python -m finsight evaluate --snapshot demo --cases data/demo/eval/test.jsonl --out reports/demo_run --backend rules --modes dense hybrid reranked agentic
```

Generated fixture cases demonstrate correctness of the software path, not real financial research capability. Real SEC drafts must be reviewed against original filings; they do not constitute independent ground truth until you review them. See [EVALUATION.md](docs/EVALUATION.md) for evaluation fairness, metrics, limitations, and FinanceBench setup.

## Deployment

The full app runs on your own machine; optional Docker packaging is in [DEPLOYMENT.md](docs/DEPLOYMENT.md). Free Colab compute is not guaranteed and is not a permanent hosting service. Paid APIs or cloud GPU services are not required for local operation.

## Documentation

- [Current project status](PROJECT_STATUS.md)
- [Changelog](CHANGELOG.md)
- [Experiment log and measured results](docs/EXPERIMENT_LOG.md)
- [Maintenance guide](docs/MAINTENANCE.md)
- [A–Z run instructions](docs/RUN_GUIDE.md)
- [Architecture and working principles](docs/ARCHITECTURE.md)
- [Dataset card and verification workflow](docs/DATASET.md)
- [Evaluation and benchmark methodology](docs/EVALUATION.md)
- [Docker and deployment](docs/DEPLOYMENT.md)
- [Interview preparation](docs/INTERVIEW.md)
- [Validation report and known limitations](reports/SMOKE_TEST.md)

## References and attribution

- SEC EDGAR data and APIs: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- SEC fair access: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- FinanceBench: https://github.com/patronus-ai/financebench
- LangGraph: https://docs.langchain.com/oss/python/langgraph/use-graph-api
- Selected Qwen2.5-3B-Instruct family: https://huggingface.co/Qwen/Qwen2.5-3B-Instruct (local Ollama tag qwen2.5:3b); optional HF code default is 7B.
- BGE embeddings: https://huggingface.co/BAAI/bge-small-en-v1.5
- BGE reranker: https://huggingface.co/BAAI/bge-reranker-base
- Colab usage limits: https://research.google.com/colaboratory/faq.html
- Ollama: https://docs.ollama.com/
- Architecture inspiration: https://github.com/phanminhtai23/finsight-multi-agent (independent implementation; no imported source).

Check data, package and model licences before redistributing third-party material. Do not commit credentials or large data/model files. Never claim that copied or generated code was independently authored by you; study, run and modify this implementation and cite assistance as required by your institution.
