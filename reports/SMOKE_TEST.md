# Validation report — 22 December 2026

## Tested in the authoring environment

- Python 3.12; FastAPI, LangGraph, Pydantic, NumPy and BeautifulSoup installed.
- Actual LangGraph StateGraph executed using deterministic fixture backend.
- 31/31 pytest tests passed (one third-party pytest deprecation warning). Tests include fixture generation, HTML parser, normalization, conflicting facts, read-only SQL, calculator, scoped retrieval, bounded agent routing/retry, mock invalid LLM quote repair, mocked SEC ingestion, API and synthetic FinanceBench page retrieval.
- Structural fixture validation: nine fictional filings, 126 chunks, 81 canonical facts, zero unresolved fixture facts.
- npm install completed; React/Vite production build passed.
- Headless Chromium browser smoke: homepage loaded; live POST to FastAPI using a mixed question; financial table, cited source text and evidence drawer rendered, no JavaScript errors.
- No model weights or third-party datasets bundled.

## Actual measured fixture run

| Mode | Cases | Task success | Numeric fields | Exact reference passage coverage | Median latency (ms) |
|---|---:|---:|---:|---:|---:|
| dense | 30 | 26.7% | 0.0% | 100.0% | 3.94 |
| hybrid | 30 | 26.7% | 0.0% | 100.0% | 3.73 |
| reranked | 30 | 26.7% | 0.0% | 100.0% | 4.47 |
| agentic | 30 | 100.0% | 100.0% | 100.0% | 3.31 |

The above numbers describe **30 synthetic software-test cases**, feature-hashed vectors, lexical reranking and deterministic routing/extraction. They are not pretrained-model or real financial benchmark results. Numeric score for retrieval-only baselines is zero because they intentionally do not produce structured numeric tool outputs. The fixture is easy by design and does not establish model quality. Raw measured aggregate and config are in fixture_metrics.json and fixture_run_config.json.

## Not verified in this environment

- Live SEC downloads and correctness of real filing section extraction and XBRL mapping. Actual SEC acquisition requires your legitimate identifying contact information and permitted network. Mocked ingestion was tested, not a live fetch.
- Neural BGE embedding/reranking and real Qwen inference on your target Windows or Colab hardware; code/adapters are included, but model weights and GPU runtime were not available here.
- Real FinanceBench sample PDF corpus and independent reviewed SEC product dataset. The synthetic PDF benchmark integration test passed; real corpus and reviewed answers must be supplied.
- Docker build/run, cloud deployment and actual GitHub Actions execution. Dockerfile, Compose and workflow are included; Docker CLI was unavailable.
- Native Windows run (authoring/test environment is Linux). The commands are designed for PowerShell; test locally.

## Tested package versions

Python 3.12; numpy 2.3.5, beautifulsoup4 4.15.0, requests 2.34.2, pydantic 2.13.4, langgraph 1.3.5, fastapi 0.141.1, uvicorn 0.52.1, python-dotenv 1.2.2, pytest 9.2.0, httpx 0.28.1, Node 24, Vite 7.3.8. The dependency ranges allow compatible versions; requirements-tested.txt captures top-level observed Python dependencies for troubleshooting.

