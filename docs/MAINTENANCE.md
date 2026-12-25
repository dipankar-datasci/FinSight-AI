# Maintaining FinSight AI

Use the [status tracker](../PROJECT_STATUS.md) for current progress,
[changelog](../CHANGELOG.md) for changes, and [experiment log](EXPERIMENT_LOG.md)
for results. Keep each file focused instead of duplicating full CLI output.

## What belongs where

| Location | Keep here |
|---|---|
| README.md | Overview, architecture summary, install/run entry points |
| PROJECT_STATUS.md | Current snapshot/config, milestone checklist, exact next step |
| CHANGELOG.md | Why code/doc changes were made, affected files/tests |
| docs/ARCHITECTURE.md | Stable design, data flow, guards, code map |
| docs/DATASET.md | Snapshot definitions, provenance, artifact schema, verification |
| docs/RUN_GUIDE.md | Repeatable commands; human steps |
| docs/EVALUATION.md | Benchmark methodology, definitions, interpretation |
| docs/EXPERIMENT_LOG.md | Actual run results, IDs, comparable configs, limitations |
| docs/DEPLOYMENT.md | Deployment procedure and verified limitations |
| docs/INTERVIEW.md | Demo plan, truthful explanation and interview questions |
| docs/MAINTENANCE.md | This file: operating conventions and checklists |
| data/<snapshot>/ | Local downloaded/generated data and separate benchmark files |
| reports/<run-id>/ | Local complete run config, metrics, predictions, flagged failures |
| tests/ | Unit/integration/regression tests |
| src/finsight/ | Python source |
| frontend/ | React code, not installed dependencies or built files |

## Before a session

1. Open the project root (must contain `pyproject.toml`).
2. Activate the project's existing Python environment. Read PROJECT_STATUS.
3. Verify the intended snapshot and settings before running expensive inference.
4. Do not repeat completed collection or index steps unless artifacts changed.

```powershell
Get-Location
python --version
python -m finsight --help
ollama --version
ollama list
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
```

In the current local workflow set the model explicitly; environment variables
are per terminal. `FINSIGHT_DEVICE` controls Python embeddings/reranking, not
Ollama's internal inference device. Set `FINSIGHT_RERANKER` only to the selected
tested value for that run. Never accidentally benchmark a different default.

## After a session

- Check terminal output for warnings, missing artifacts, unexpected status,
  fallback and rejected evidence; do not record status from a command alone.
- Save exact outputs in a distinct `reports/<run-id>/`; the evaluator already
  writes a config hash, predictions, metrics, CSV and failure analysis.
- Update PROJECT_STATUS: phase, observed evidence, next command.
- Update CHANGELOG for meaningful changes, with regression tests.
- Update EXPERIMENT_LOG when a benchmark completes; preserve sample size and
  data split. Append, don't silently replace old results.
- Keep the final test fixed while tuning on dev. The smoke set is not holdback.

## When to regenerate artifacts

| Change | Required action |
|---|---|
| Documentation only | No data/index/model changes or reruns |
| Agent or model prompts | Regression tests; new evaluation run |
| Metric alias/routing | Regression tests; no embedding rebuild |
| Parser/chunk text/overlap | Reparse; rebuild vectors/index; validate; verify references |
| Fact mapping or source overrides | Normalize facts; validate source periods; new benchmark config |
| Embedding model/dimension/revision | Rebuild index, validate, new experiment |
| Reranker/model tag/timeout/top-k | New experiment output dir; no document rebuild if chunks unchanged |
| Company or year universe | New snapshot; collect/parse/normalize/index/review, never silently mutate benchmark |
| Evaluation labels | Preserve versioned reviewed files; log reason, do not tune test |

The CLI refuses incompatible evaluation resumes. Avoid deleting raw data or
completed reports just to solve a configuration mismatch. If a run is
interrupted, resume with the same configuration and compatible output folder.

## Verify and troubleshoot

```powershell
python -m pytest -q
python -m finsight validate --snapshot sec_fy22_24
python data/sec_fy22_24/eval/check_eval.py
```

The last check tests reference availability only. Preserve or explain skips.
The original synthetic fixture validation report is historical, not a proof
of the current Windows real-data deployment.

If a problem appears: reproduce on a **development** question; inspect plan,
tools, selected rows/quotes, source provenance and final status; categorize
parsing/data/retrieval/selection/routing/verification; make a narrowly scoped
fix; add regression tests. Avoid adding benchmark-specific answers, forcing
an answer when evidence is insufficient, or replacing the model without
diagnosis. When code changes, rerun affected development experiments using
new directories. Discuss semantic alternatives separately from strict anchor
matching.

## Version control and privacy

The supplied .gitignore excludes .env, data/*, reports/* (with fixture
exceptions), caches, node_modules and frontend build output. That means
the Git-tracked experiment log is essential for compact summaries. Keep
local copies of full config, source checksums, reference pack and measured
logs; do not accidentally commit downloaded filings, database, vectors,
weights, raw prompts or credentials. Review data/model terms before
redistributing source text or derived evaluation records.

After configuring a Git repository and reviewing the patch:

```powershell
git status --short
git diff -- README.md docs
git add README.md PROJECT_STATUS.md CHANGELOG.md docs/
git diff --cached
git commit -m "docs: record FinSight implementation and evaluation progress"
```

If Git has not been initialized, follow DEPLOYMENT.md first; creating a remote,
committing and pushing are user actions. Do not run `git add -f` on secrets or
large generated artifacts. Keep `.env.example` as a shareable placeholder,
never copy an actual identifying SEC contact email into docs.

## Release/demo checklist (complete only when actually tested)

- [ ] All installed code patches present; run current pytest, note skips.
- [ ] Reproducible real snapshot manifest, parser, facts and index validated.
- [ ] Development retrieval comparison and chosen configuration documented.
- [ ] Qwen development evaluation, fallback/repair counts and failure analysis.
- [x] Frozen 54-question test run and measured numeric/text/latency results (reported; see final report).
- [ ] Compare final run hashes and review flagged predictions against sources without test-driven tuning.
- [x] FastAPI health and queries, React charts/citations/trace on real snapshot (observed in reported UI checks; see local test report).
- [ ] Review README claims; mark limitations; record actual Git commit and CI.
- [ ] Optional Docker/cloud deployment verified only if performed; private
      loopback or authenticated access, no publicly exposed Ollama endpoint.
- [ ] Interview demo with cached local assets and measured results; optional
      video or screenshots clearly labeled.

For a public portfolio, use actual measured evidence and a small demo; a local
application is not a production deployment. No mandatory paid service, GPU,
fine-tuning, graph database, vision model or checkpoint.

## Living development journal

After every implementation milestone, failed experiment, fix or deployment attempt, append a dated entry to [DEVELOPMENT_JOURNAL.md](../DEVELOPMENT_JOURNAL.md) with problem, root cause, changed files, commands, observed results, remaining limitation and next action. Update PROJECT_STATUS, CHANGELOG and EXPERIMENT_LOG when applicable. Preserve earlier results.
