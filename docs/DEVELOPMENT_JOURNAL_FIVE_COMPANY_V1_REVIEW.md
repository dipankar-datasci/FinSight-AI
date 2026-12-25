## 2026-12-25 — Five-company benchmark V1: analysis and focused evidence fix

**Measured baseline (user's CPU laptop):** 24/30 strict task success (80%); 23/23 numeric fields correct; all 30 expected statuses correct; all four abstentions empty of claims/numeric rows; 9/14 reference passages retrieved, 7/14 quoted; MRR 0.5909; citation ID validity 100%; median 29.50 ms, p95 49.72 s. Configuration semantic router, Ollama Qwen2.5:3B, lexical reranker, agentic, top-k 4, BGE-small embeddings on five-company snapshot. Reports frozen in `reports/sec_five_benchmark_qwen_v1`.

**Observed problems and root causes:** Two of six flagged answers contained useful alternative filing evidence, one hedging response gave a correct numeric result and useful time horizon but omitted the explicit hedging limitation; Microsoft open-source query returned competition evidence, Meta brand-safety query returned general policy/reputation disclosure and Amazon year comparison paired different topics. Exact-passage scoring is strict; no labels changed. Lexical ranking uses inconsistent punctuation/inflection between query and filings, and the incomplete-sentence filter excluded complete SEC list items. Weak lexical gating and model-first quote caps could admit loosely matched or omit strongly ranked evidence.

**Fix:** Add bounded topic-normalized lexical candidate union/reranking to agentic lexical retrieval, complete bullet extraction, topical gate adjustments, ranking of explicit limitations, and preservation of a highest ranked source candidate alongside model suggestions (for risk comparisons, prefer it when it covers more topic terms). Existing company/year scope, financial SQL/Decimal, exact quote verification, original vectors and benchmark unchanged.

**Verification:** 10 new synthetic offline checks, 8 previous evidence tests, 4 prior filing-context unittest checks passed; compilation ok. Focused lexical-only diagnostic found 14/14 exposed reference anchors within four results; two mixed-case top candidates contain previously omitted anchors when rescoring old retrieved chunks. These are diagnostic observations made after seeing V1, not a blind result or measured hybrid/Ollama evaluation. No full pytest/Ollama run available in authoring environment.

**Remaining limitation:** Lexical relevance is imperfect and not semantic entailment; no guarantee of comprehensive evidence or accurate comparative synthesis. CPU model composition remains slow. Patch is provisional pending local tests and V2 regression. Do not overwrite V1 or tune repeatedly on its exposed labels.

**Next action:** Apply patch after checking source fingerprint. Run full pytest and existing dataset preflight, rerun identical 30 cases in `reports/sec_five_benchmark_qwen_v2`; review differences before deployment. See `docs/FIVE_COMPANY_FAILURE_ANALYSIS_V1.md`.

**Status:** V1 measured, failure review and patch complete; V2 verification pending.
