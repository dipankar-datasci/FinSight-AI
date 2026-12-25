# Changelog

<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## 2026-12-26 — Windows portability and local deployment hardening

- Made native FAISS acceleration explicit (`FINSIGHT_USE_FAISS=true`) instead of importing it automatically; scoped NumPy inner-product retrieval remains the exact, portable default.
- Replaced the fixed issuer-name map with aliases derived from each loaded snapshot, so newly ingested supported issuers can be resolved without a code edit.
- Removed the optional native FAISS package from the default ML requirements and documented its opt-in installation path.
- Made Docker Compose first-run usable with an image-seeded fictional fixture and a named data volume; real SEC snapshots remain an explicit bind-mount configuration.
- Tightened CORS origin parsing and documented the environment setting.
- Reconciled active five-company release-candidate documentation with the retained three-company historical baseline.
- Verified the full offline suite in this workspace: 155 passed, 1 skipped, 8 subtests passed. Docker build/run remains unverified because Docker was unavailable.

## 2026-12-25 — five-company V2 evaluation reviewed

- Completed guarded query robustness development and preserved the legacy route.
- Expanded to a separate five-company FY2022–2024 corpus; repaired Amazon table-heading parsing and reviewed liabilities derivation. Preserved original snapshot.
- Added source-reviewed 30-case benchmark and focused retrieval/evidence V2 patch.
- Recorded paired V1/V2 strict success 24/30 → 27/30, retrieval refs 9/14 → 14/14, answer refs 7/14 → 11/14; numeric 23/23 unchanged. Risk-delta regression remains.
- Documented remaining three strict failures, CPU latency, run configuration and non-independent benchmark caveat; added aggregate reproducibility artifacts.
- Reported 131 passed, 1 skipped. Documentation-only release review; five-company UI acceptance, feature-branch publication/CI, Docker and cloud not confirmed.


Changes are listed in application order. Dates describe this project work, not
formal package release dates. No release version is invented. Preserve all
earlier patches before adding subsequent ones.

## 2026-12-25 — Pre-deployment query robustness update

- Initial GitHub publication reported successful at commit 664d08e.
- Added opt-in guarded semantic router, metric catalog and clause focusing; scope and unsupported-request checks. Preserve legacy mode and tool-owned numbers.
- Added routing-only CLI, 18 fixture / 30 dev / 30 challenge cases, router config metadata, API and UI diagnostics. Selected 3B Ollama default; no model upgrade.
- Offline tested; real SEC/BGE/Qwen evaluation pending. Original benchmark directories and metrics unchanged.
- Added living DEVELOPMENT_JOURNAL.md and Chapter 18A guide.

## 2026-12-25 — local full-stack smoke checks completed

- Recorded all seven planned UI checks plus additional current-price query in docs/LOCAL_APPLICATION_TEST_REPORT.md.
- Confirmed displayed financial values, citations, calculation lineage, mixed tool execution, temporal excerpts and final Qwen dashboard metrics.
- Noted non-exhaustive narrative coverage, unsupported-topic status/message limitation and local LLM-assisted latency.
- No code or data changes. Chapter 18 GitHub preparation next; remote, CI, Docker and cloud runs still unverified.

## 2026-12-25 — final evaluation reported; documentation update only

- Local V2 regression: 66 passed, 1 skipped.
- Both frozen 54-case benchmarks completed: rules 48/54, Qwen 47/54 strict successes; both 44/44 numeric fields and 7/15 answer reference labels.
- Recorded outcomes and seven flagged Qwen cases in docs/FINAL_EVALUATION_REPORT.md. Final config/prediction review remains pending.
- Retain existing selected 3B LLM config for local UI; rules remains fast baseline. No code, labels, or retrieval settings changed.
- Next: Chapter 17 real-data API and UI verification. Optional FinanceBench deferred.

## 2026-12-24 — Qwen v2 development complete; final evaluation preflight

- Recorded 26/26 strict development task successes (previous Qwen 18/26),
  15/15 expected numerical fields and 15/15 answer reference labels.
- Selected the existing Qwen2.5-3B agentic configuration for held-back
  evaluation; preflight checks (local pytest and v2 run/answer review) pending.
- Documentation only; no application code, model, index or reference changes.
  Final held-back metrics have not yet been measured.

## 2026-12-24 — Rules v2 development results recorded

- Recorded 24/26 strict successes, up from 17/26, and 13/15 reference passage
  coverage, up from 5/15; expected numerical fields remained 15/15 correct.
- Remaining failures are two mixed cases with numeric/status success but
  missing exact reference anchors. New predictions and local pytest output
  remain to be reviewed, as does Qwen v2.
- Documentation only; application code, index, model and labels unchanged.

## 2026-12-24 — Evidence selection patch prepared

- Reviewed both full pilot prediction sets and matched their recorded hashes
  to the existing application source. Identified cases of wrong-topic evidence,
  a model quote rejection/repair, one timeout and valid alternative excerpts.
- Added CPU-only topic-aware source sentence ranking, compact balanced prompt
  selection, original query preservation and mixed-clause focusing.
- Added 8 passing offline selector tests and 3 integration regressions.
  Full test suite and real-data v2 pilot still require local execution.
- Model, index, SEC documents, fact calculations, gold labels and evaluator
  scoring unchanged. No new claim of improved evaluation scores.

## 2026-12-24 — Paired development pilot recorded

- Recorded rules (17/26) and Qwen2.5-3B (18/26) pilot results, with per-family
  counts, numeric accuracy, retrieval/answer reference coverage and latency.
- Added a case-level diagnostic checkpoint before final evaluation.
- No source code, evaluation labels, model or index changed. Actual
  predictions still need review; the final holdback remains untouched.

## 2026-12-24 — Retrieval ablation complete and Qwen pilot prepared

- Recorded observed BGE neural reranking results and selected lexical for
  the existing CPU agentic workflow; plain hybrid had the highest MRR.
- Added a 26-case reviewed development subset and paired evaluation commands.
- Updated project status, experiment log, run guide and interview notes.
- No application source, original evaluation split, model or index changed.
  Qwen pilot, final held-back evaluation and real-data deployment remain pending.

## 2026-12-23 — Documentation and evaluation tracking

- Updated README, run guide, architecture, dataset and evaluation documentation
  to match the selected 3B local model and real data/evaluation progress.
- Added project status, experiment log and maintenance guide.
- Recorded the observed development baseline and retrieval ablation; neural
  reranking comparison, Qwen evaluation and deployment remain pending.
- This documentation update changes **no** source code, snapshot, model or index.

## 2026-12-23 — Reviewed evaluation pack

Artifact: `FinSight_Verified_Evaluation_Pack.zip` (extract into
`data/sec_fy22_24/` to create `eval/`, preserve `eval_drafts/`).

- Draft generator produced 81 dev + 42 test numeric cases.
- Compared all 81 underlying facts against consolidated statements from nine
  original SEC filings; independently recalculated the derived ratios. 123/123
  draft labels matched. Review ledgers record filings, statement rows and
  values; source review is not a statutory financial audit.
- Added 40 source-reviewed/manual cases across narrative, mixed, comparisons,
  risk delta and expected refusal/clarification; moved eight exposed FY2024
  numeric cases into a separate smoke file.
- Final frozen candidate counts: 101 dev, 54 test, 8 smoke.
- Local `check_eval.py` returned ok, all 30 reference passage labels present,
  no duplicate case IDs, duplicate question/scope pairs or unreviewed labels.
- Source-anchor availability is not proof of retrieval or answer quality.

## 2026-12-23 — Plural metric recognition regression

Artifact: `FinSight_Metric_Plural_Fix.zip`.

- Symptom: “operating margins and supply chain risks” was classified narrative,
  with no requested financial rows, because alias match required singular
  “operating margin”.
- Changes: `src/finsight/agent.py` plural metric head matching with word
  boundaries and longest-alias precedence; `tests/test_metric_plurals.py`.
- No data or index rebuild. Isolated recognition/routing cases passed; full
  current suite not independently executed in authoring environment.
- User reran AAPL/MSFT FY2024 mixed comparison: intent mixed, operating_margin_pct
  only, two correct calculations and cited source excerpts. Model proposed
  numeric; guard corrected to mixed. Full post-plural pytest still needs local run.

## 2026-12-23 — Query-scope guard

Artifact: `FinSight_Query_Scope_Guard_Fix.zip`.

- Symptom: schema-valid Ollama output added revenue growth and net margin to a
  qualitative supply-chain query.
- Changes: `agent.py`, `models.py`, `tests/test_plan_scope_guard.py`.
  Planner schema bounds allowed metric list, including an empty list, to
  recognized request metrics; deterministic guard retains recognized intent and
  metrics, logs model proposal/correction and asks for clarification for
  unrecognized numeric requests.
- This is deliberately conservative hybrid routing, not unrestricted LLM SQL.
  Recognized alias coverage is a known limitation.
- Local user tests: 42 passed, 1 skipped before plural fix. Actual narrative
  query answered; mixed single-company query corrected to include both routes.
- No index rebuild.

## 2026-12-23 — Ollama structured output

Artifact: `FinSight_Ollama_Structured_Output_Fix.zip`.

- Symptom: model plan failed Pydantic validation; deterministic fallback was
  used (live Qwen run logged ValidationError).
- Changes: actual JSON Schema for Ollama Plan and QuoteSelection, required
  top-level fields, bounded generation, diagnostic validation field/type
  details; application-side validation retained.
- JSON validity alone does not guarantee correct routing, motivating the
  scope-guard patch. No data rebuild.

## 2026-12-23 — Microsoft repeated page-header parsing

Artifact: `FinSight_Parser_Fix.zip`.

- Symptom: repeated page labels in Microsoft original filings caused
  sections to be cut off, leaving very few chunks.
- Changes: `parse.py` detects exact repeated page-number / PART / short Item
  header group, does not promote it to a new section boundary, preserves
  locators; added regression tests and parse warnings for missing Item 8 tables.
- Reparse and rebuild the BGE index after a parser change. User's corrected
  snapshot reached 7,090 chunks, 81 canonical facts, zero unresolved facts;
  FAISS export and structural validation succeeded.

## 2026-12-22 — Initial implementation package

Artifact: `FinSight_AI_Final.zip`.

- Python CLI, SEC collection/HTML parsing/XBRL facts, scoped retrieval,
  LangGraph planning/verification, FastAPI and React dashboard, tests, guides,
  Docker and CI configuration, optional benchmark code.
- Original authoring validation: 31 fixture-oriented tests passed, synthetic
  dashboard/HTTP smoke. Those results are in `reports/SMOKE_TEST.md`, not real
  SEC or current Qwen benchmark results.
- Live data, target hardware, public deployment and actual CI were explicitly
  unverified then. See current tracker rather than assuming they are complete.
