# Source-context handling in document search and evidence relevance

Date: 2026-12-25

## Expanded snapshot smoke test findings

The local five-company snapshot has 15 10-Ks, 11,568 chunks and 135
financial facts (132 direct, three derived). After the financial
normalization fix, the local test suite reported 116 passes and one skip.

Three application smoke-test outputs were supplied:

| Request | Observed response | Latency |
|---|---|---:|
| Amazon FY2024 total liabilities | Answered, USD 338.924B derived, three citations and calculation lineage | 24.40 ms |
| Meta FY2024 regulatory risks in its annual report | Insufficient evidence; seven unique retrieved chunks; no accepted sentence after two retries | 1,070.92 ms |
| Amazon and Meta FY2024 margins and cybersecurity risks | Answered, 10.75% and 42.18%, excerpts for both companies | 64,690.77 ms |

The mixed result returned four source excerpts and seven citations.
All figures/latencies here are user-provided observations; this smoke
test is not the fresh expanded-system benchmark. The planned Amazon
turnover paraphrase output was not included in the supplied log.

## Diagnosed issue

The question "What regulatory risks does Meta disclose in its FY2024
annual report?" produced the topical terms regulatory and annual in
the existing evidence relevance function. Scope metadata, company
names, and generic scaffolding were excluded, but "annual" remained.
The existing multi-term threshold then required both words in a
single source sentence. In the logged mixed query, two Meta source
sentences clearly discuss regulations or regulatory actions without
the word annual; the old relevance heuristic rejected both for this
question.

This is a confirmed relevance-filter defect. The failed standalone
query retrieved different chunk IDs from the mixed query, and the
text of those seven standalone chunks was not supplied. Therefore
we cannot establish that the relevance threshold was the only
cause of the end-to-end failure. The original question must be rerun.

A second issue: document search included the trailing filing wrapper
even though the scope was already enforced by company/year metadata,
adding unnecessary terms to hybrid retrieval.

## Patch

- Introduce a narrow trailing source-reference pattern in evidence.py,
  e.g. "in its FY2024 annual report" or "according to the 2024 Form 10-K".
  Remove that wrapper for topic extraction and document searching.
- Preserve the original question, company/year filters, source citations
  and section restriction. Do not remove a substantive use of the
  term annual, and do not drop arbitrary topic terms.
- Treat regulatory/regulator and regulation as a shared stem.
- Keep the existing per-group evidence matching threshold and exact
  source sentence verification. Reject unrelated passages as before.

The change is a general phrasing/morphology correction, not a specific
company answer or an evaluation-label lookup. It affects shared
document retrieval and evidence selection so the previously recorded
metrics must be treated as historical; run later regressions on the
same frozen snapshot and fresh expanded evaluation separately.

## Testing

Four new CPU-only unit tests and all eight pre-existing evidence
selection tests passed using unittest in the current environment.
The two actual Meta excerpts from the successful mixed smoke test
were independently rechecked: both now pass relevance for the
standalone regulatory question. Python syntax checks passed.
One integration regression checks search focus and scope propagation
through the agent; it requires the local environment's pytest and
LangGraph, unavailable here. The full pytest suite and the original
failing question must be rerun on the laptop (expected 121 passes and
one skip if no tests have changed). Do not claim that the end-to-end
Meta issue is resolved until the live rerun confirms it.

No need to rebuild embeddings, normalize the SQLite database, or
change the number of retrieved chunks at this step.

## Local verification

```powershell
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
$env:FINSIGHT_QUERY_ROUTER="semantic"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight ask --snapshot sec_five_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers META --years 2024 --question "What regulatory risks does Meta disclose in its FY2024 annual report?"
python -m finsight ask --snapshot sec_five_fy22_24 --backend ollama --mode agentic --reranker lexical --tickers AMZN --years 2024 --question "What was Amazon's turnover in FY2024?"
```

Meta: check answered status, regulatory disclosures and correct
company/year citations; confirm the execution trace shows the search
without the trailing filing context. If it remains insufficient, inspect
the retrieved chunks rather than lowering relevance thresholds.
Amazon: check revenue metric mapping and evidence.

## Development journal entry (append, not replace)

### 2026-12-25 — Evidence filtering and filing-reference phrasing

Problem: Expanded smoke test correctly answered Amazon total
liabilities and a mixed Amazon/Meta comparison, but abstained on Meta's
regulatory risk disclosures despite retrieving seven chunks.

Diagnosis: The term relevance filter treated "annual report" as
substantive query content, so it required "annual" alongside
"regulatory" in each selected source sentence. Tests against two
actual Meta excerpts also exposed a regulatory/regulation morphology
mismatch. The initial retrieval content still needs inspection if
the corrected query fails.

Improvement: Strip only trailing filing reference phrases from
document search and topic extraction; align regulatory morphology;
keep validated scope and exact-source checks.

Verification: Four new unit tests and eight existing evidence tests
passed, both actual mixed-query Meta excerpts now match the standalone
question under the new heuristic, and syntax checks passed. Full
local tests and the end-to-end smoke rerun are pending.
