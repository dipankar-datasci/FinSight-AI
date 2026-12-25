# General model-first query understanding (experimental)
## 2026-12-25 — development journal entry: from keyword-dependent routing to a general planner

### Problem and diagnosis
The five-company application handled explicit metric synonyms and some semantic paraphrases,
but an ambiguous total-loss request fell through to document search, returning unrelated table
excerpts with answered status. Adding a new alias or regular expression for each unexpected
user wording does not solve the general problem. In the measured semantic router, some paths
are selected by lexical rules before the LLM/BGE metric fallback is called. In addition,
document composition could fall back to ranked snippets if the model selected no passage.
The problem is the decision process and evidence acceptance, not the size of the knowledge
corpus or necessarily the size of the model.

### Design decision
Keep `legacy` and the previously measured `semantic` router available. Add an explicitly
experimental `general` router for agentic mode only, using the existing Ollama Qwen2.5:3B
and BGE-small-en-v1.5. Every eligible question that passes deterministic tool/scope prevalidation
goes through a structured LLM full-question classifier; no lexical trigger decides whether
to invoke the model. The model sees the allowed, consolidated annual metric catalog and the
server-resolved scope. The model proposes a typed intent, exact request spans, approved metric
names, a qualitative question span if needed, a scope status and a reason code. It cannot
supply a financial value, citation, SQL or alter the selected scope.

```mermaid
flowchart TD
 A[Arbitrary user question] --> B[Scope and execution guards]
 B --> C[Structured full-question LLM planner]
 C --> D[Deterministic proposal validation]
 D --> E{Validated intent}
 E -->|Numeric| F[Read-only financial SQL and Decimal calculation]
 E -->|Narrative or risk delta| G[Scoped hybrid retrieval]
 E -->|Mixed| H[Structured facts plus scoped retrieval]
 E -->|Ambiguous, unsupported, invalid| I[Clarify or decline without tools]
 F --> J[Evidence and lineage verification]
 G --> K[Model selects exact supporting excerpts]
 H --> K
 K --> J
 J --> L[Answer, partial answer or insufficient evidence]
```

### What is generalized and what remains constrained
* Numeric mapping requires a real approved metric and a verbatim span; exact aliases
  independently verify canonical names, while descriptive spans require BGE agreement
  using the existing similarity/margin checks. Alias lists are verification/fast-path
  resources, not general-mode classification triggers.
* The catalog still has fourteen approved metrics, including five derived ratios/growth
  metrics. The SQL data and its verified period are authoritative. A positive net-income
  fact cannot be turned into a loss by the model. Unsupported metrics, segment breakdowns
  and partial unsupported numeric requests should be clarified rather than substituted.
* Open-ended narrative requests need no hand-maintained question list. The model must
  choose a document task and ground it in the request. The existing scoped retrieval and
  quote verification remain; in general mode a model abstention or failure in evidence
  selection does **not** trigger automatic lexical excerpt substitution. Invalid excerpts
  are discarded without silently filling the result with alternative snippets.
* Mixed tasks need separate spans. Risk delta needs two years. Entity/year scope is
  resolved/checked by Python; the LLM may veto but not change it. Outside-domain, live
  market, forecasting and external-action requests should decline.
* Structural validation, embeddings and evidence relevance are imperfect. The model can
  still misclassify, omit a requested component, select a too-short span, fail to recognize
  an issuer, or choose a shallow quote. BGE is not calibrated entailment or uncertainty.
  This is a constrained general-language prototype, not a guarantee of understanding
  every possible question or independently verifying semantic correctness.
* The full-question LLM call adds latency to every eligible general-mode query (including
  previously very fast numeric queries). The existing semantic mode is the faster
  evaluated fallback/configuration; we do not automatically fall back after a general
  router model error. No fine-tuning, extra weights, data expansion or indexing required.

### Implementation
New src/finsight/general_routing.py; bounded integration changes in agent.py and cli.py.
Add tests/test_general_routing.py and configs/robustness/general_pilot.jsonl.
Keep existing query_understanding.py (with or without the earlier loss patch), corpus,
fact database, BGE index, reports and existing router settings unchanged.

### Verification actually performed
15 isolated contract tests passed with mock structured proposals and mock independent
semantic decisions. The actual Pydantic schema and router checks ran; unused SEC ingestion
imports were stubbed because the authoring environment did not have the complete project
dependencies. Python compilation and pilot case schema checks passed. A synthetic full
Engine integration test is included but has not run in this workspace. No real Qwen or
BGE calls, full pytest run, real routing pilot or end-to-end evaluation have yet been
performed for this mode. Do not claim more accuracy for the experimental router than
the observed test results.

### New evaluation protocol
The 16 pilot labels cover unfamiliar wording, ratio, multi-metric, mixed, narrative,
temporal disclosure comparison, ambiguous loss, unavailable metrics, out-of-domain,
live information, unsupported request parts, aggregation and outside company.
These are development cases, including the already exposed loss case; not an independent
blind test and not numerical/answer-quality scoring. Compare the same model and corpus
with both `semantic` and `general`; record strict routing success, unsafe-ready count
(expected-stop cases incorrectly routed ready) and latency. Do not alter cases to inflate
the score. In particular inspect the aggregation-boundary case: company-wide revenue is
not a segment's revenue. If general is not clearly safe and useful, retain the measured
semantic mode as default. Subsequent independent questions and end-to-end evidence/answer
evaluation are needed if deciding to promote general as the primary release.

Suggested provisional pilot acceptance rule: zero unsafe-ready cases, no incorrect
metric/scope on accepted numeric cases, and improved or comparable strict routing success
relative to semantic. Check actual latency relative to existing CPU behavior before choosing.
More clarifications are acceptable over unsupported numeric guesses; excessive clarifications
are also a usability limitation. Once the approach is chosen, evaluate on a new held-back
set rather than repeatedly tuning these sixteen pilot cases.

The 30-case five-company 90% V2 benchmark remains a measured historical result for its
recorded code/config, not a score for general mode. Current phase: experimental general
query understanding before release; local validation, feature branch commit/push, CI,
Docker and cloud still pending. Record all actual pilot results in DEVELOPMENT_JOURNAL.md.
