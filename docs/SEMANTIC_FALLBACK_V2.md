# Chapter 18A — Semantic fallback V2: diagnose and reduce model abstention

## What happened (reported laptop runs, 2026-12-25)

The existing upgrade was applied on branch `improve/query-robustness`.
Local regression: 100 passed and 1 skipped. SEC snapshot
`sec_fy22_24` remained structurally valid: 9 filings, 7,090 chunks,
81 facts, 0 unresolved.

Four paired routing-only development runs on the same 30 author-created
questions, BGE-small, lexical reranker, CPU, Qwen2.5-3B for Ollama:

| Configuration | Correct routes | Status accuracy | Metric set accuracy | Unexpected ready routes | Median routing ms | Report folder |
|---|---:|---:|---:|---:|---:|---|
| Legacy / rules | 10/30 | 73.33% | 50% | 8 | 0.52 | reports/route_dev_legacy_rules |
| Legacy / Ollama | 14/30 | 70% | 50% | 4 | 7423.985 | reports/route_dev_legacy_qwen |
| Semantic V1 / rules | 28/30 | 93.33% | 93.33% | 0 | 2.83 | reports/route_dev_semantic_rules |
| Semantic V1 / Ollama | 28/30 | 93.33% | 93.33% | 0 | 5.93 | reports/route_dev_semantic_qwen |

These are measured **routing** outcomes, not financial answer correctness.
The two neural fallback cases failed; one took 20.40 seconds and one 12.70
seconds. The low median reflects mostly deterministic paths, not uniformly
fast inference.

## Confirmed failure point

- dev-05: "How much cash did normal business activities bring in?" expected
  operating_cash_flow.
- dev-06: "What amount remained once all costs including taxes were paid?"
  expected net_income.

The diagnostic rerun of the original structured Qwen prompt returned JSON
with metric null and the complete normalized clause as span for both.
The span was valid. The model abstained. V1's combined null/invalid-span
message obscured this distinction, and BGE validation did not run.
The precise reason why the model chose null is not proven (the wide
candidate set, prompt and nullable schema are plausible contributors).

## V2 change

1. Known aliases, boundaries, ambiguity checks and existing plan/tool
   safeguards remain unchanged.
2. For unfamiliar numeric clauses only, rank all approved metric descriptions
   using existing BGE cosine similarity, then shortlist the top four concepts.
3. Give Qwen those four definitions and an explicit string option "clarify",
   instead of a nullable metric and all 14 choices. Tell the model to use
   financial meaning, rather than exact metric names. The Ollama JSON schema
   restricts choices to the shortlist plus clarify. Python validates again.
4. For a non-clarify proposal, require the exact normalized clause substring
   and agreement with the strongest metric across the **whole** catalog on
   that span. Keep cosine >= 0.70 and top-two margin >= 0.04; no automatic
   top-1 route if Qwen abstains, or if verification fails.
5. Record semantic_attempts in the planner trace: shortlist similarities,
   proposal metric/span, acceptance/clarification, and rejection reason.
   If verification accepts, record the matched metric and similarity/margin.

No model downloads, no training, no new corpus, no changes to any eval labels
or old report directories. Shortlist ranking is an additional embedding query
and a heuristic; it may exclude the correct concept or give low scores.
Critically, BGE and Qwen do not guarantee correctness.

Files changed: src/finsight/query_understanding.py, src/finsight/models.py,
src/finsight/agent.py, tests/test_semantic_router.py.

## Offline verification

Authoring workspace: **108 passed**, one pytest dependency deprecation warning.
Seven additional tests compared with 101 in V1; these cover mock agreement,
explicit clarify, old null rejection, shortlist restriction, similarity floor,
decision trace and Ollama schema. BGE and Ollama are mocked in the neural tests.
Real local Qwen/BGE V2 routing is not yet measured. Do not claim a V2 score
until running it on the laptop.

## Human action: apply and test the patch

Stop any running API/frontend processes. Extract the contents of
FinSight_Semantic_Fallback_V2.zip into the existing D:\FinSight-AI
folder on the improve/query-robustness branch. Replace included source/tests.
Do not overwrite the prior development journal or report directories.
This patch includes a separate Markdown experiment/fix record, not a replacement
for any journal you have already updated.

```powershell
git branch --show-current
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
```

Expected local count may be 107 passed, 1 skipped because Windows previously
skipped a test that ran in the author's environment. Stop if tests fail.

Use the same model and snapshot. The 30-question development suite is cheap
to rerun because only unfamiliar numeric questions should require model
planning. Preserve V1 records with a fresh report directory:

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight routing-eval --snapshot sec_fy22_24 --router semantic --backend ollama --reranker lexical --cases configs/robustness/dev.jsonl --out reports/route_dev_semantic_qwen_v2
Get-Content reports/route_dev_semantic_qwen_v2/metrics.json
Get-Content reports/route_dev_semantic_qwen_v2/failure_analysis.md
Get-Content reports/route_dev_semantic_qwen_v2/predictions.jsonl | Select-String 'dev-05|dev-06'
```

Inspect the semantic_attempts field rather than making guesses:
- expected metric absent from candidates: shortlist/embedding problem;
- model chooses clarify: abstention, not span failure;
- model proposes different metric: classification or candidate problem;
- incorrect span: exact-span problem;
- low similarity/margin or BGE disagreement: verification rejected safely;
- accepted: compare actual selected metric to expected, not merely ready status.

Target: keep the original 28 correct routes and zero unexpected ready cases,
ideally recover the two valid unresolved metrics. 30/30 is a target only.
If not reached, analyze the trace; do not relax verification merely to get a
perfect development score. This pair has been exposed, so any improvement
is development tuning. Leave challenge questions untouched until configuration
freeze, and don't present eventual challenge results as independently blind.
Next stages are frozen routing challenge, full-answer tests, separate corpus
expansion, and deployment. Do not push changes until reviewing results.

## Append to the living development journal (never replace existing entries)

Add this chronological entry to DEVELOPMENT_JOURNAL.md; record actual laptop
V2 test/evaluation results later.

```markdown
## 2026-12-25 — Semantic fallback V2 (development)
- Problem: V1 semantic rules and Qwen both routed 28/30 correctly. Two unfamiliar
  questions failed.
- Diagnosis: raw Qwen outputs metric=null and verbatim full clause; model
  abstention, not a fabricated span. BGE verification not reached.
- Fix: BGE top-four concept shortlist, explicit clarify option, constrained
  schema, exact-span and all-catalog agreement, detailed decision trace.
  Thresholds unchanged.
- Offline verification: 108 tests passed; real neural backend mocked.
- Status: patch prepared, laptop V2 evaluation pending.
- Full evidence, report paths, commands and remaining concerns:
  [Semantic fallback V2](docs/SEMANTIC_FALLBACK_V2.md).
```

Add a link to the same document in EXPERIMENT_LOG.md, and record the change in
CHANGELOG.md; use PROJECT_STATUS.md to mark this step pending on the laptop.
