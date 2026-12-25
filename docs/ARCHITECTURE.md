# Architecture and implementation walkthrough

## Problem and scope

Corporate researchers need cited annual filing evidence and exact numbers. The active release candidate analyzes a frozen FY2022–2024 universe of AAPL, MSFT, GOOGL, AMZN and META; the earlier three-company snapshot remains a reproducible historical baseline. It is not a live market platform. Every company/year group is explicitly scoped. Different fiscal year ends are displayed.

## Architecture decision

FinSight uses a bounded, dual-path Agentic RAG architecture: deterministic
structured tools own financial values and arithmetic; scoped retrieval owns
qualitative filing evidence; a small, typed LangGraph workflow decides which
path is needed and verifies the returned evidence. This is deliberately less
ambitious than a general autonomous agent because the supported domain is a
small, frozen filing universe and auditability matters more than open-ended
tool use.

| Alternative | Decision | Reason |
|---|---|---|
| Plain document RAG | Not sufficient alone | It can quote disclosures but should not calculate financial values from prose or tables. |
| Structured facts only | Not sufficient alone | It cannot answer contextual disclosure, risk, or management questions. |
| Selected bounded dual-path workflow | Selected | It combines exact Decimal calculations with filing evidence, explicit scope, citations, and bounded retries. |
| Multi-agent orchestration | Rejected | The implemented tasks are deterministic routing, retrieval, calculation, and verification; additional agents add latency and failure modes without a measured benefit. |
| GraphRAG | Rejected | The current corpus has no maintained entity-relationship graph requiring multi-hop traversal. |
| Vision/VLM pipeline | Deferred | Primary inputs are SEC HTML and XBRL. A visual pipeline would not improve the current supported data path without a measured document-image gap. |

## Code map

| File | Responsibility |
|---|---|
| common.py | Environment, root, JSON/JSONL, checksums |
| ingest.py | SEC public endpoints, original 10-K selection and manifest |
| parse.py | Actual HTML parsing, table rows and section-aware chunks |
| facts.py | US-GAAP metric mapping, accession/period filters, SQLite, Decimal formulas |
| retrieval.py | Pretrained and fallback embeddings, BM25, RRF, cross-encoder, scoped exact search |
| models.py | Ollama and HF JSON inference, deterministic backend marker |
| schemas.py | Pydantic query, plan, exact-excerpt schemas |
| agent.py | LangGraph StateGraph and typed state; tool routing, correction, verification |
| demo.py | Fictional HTML and XBRL generation |
| evaluation.py | Product cases, draft reference labels, per-case scoring, resumable evaluation |
| financebench.py | Isolated PDF corpus, gold page retrieval benchmark |
| validate.py | Cross-artifact structural checks |
| api.py | FastAPI + static frontend, request validation and concurrency guard |
| cli.py | Command-line entrypoints for all build/run steps |

## Offline retrieval pipeline

SEC submission metadata selects one original annual 10-K per report-period end year, for the named companies only; inline DEI fiscal focus is checked when available. The Company Facts JSON is cached as downloaded; later observations are filtered away using selected original filing accession, exact report-period end, USD and annual versus instant context. Conflicts are excluded rather than resolved arbitrarily. Fiscal start is inferred from a unique annual-duration date among the selected core concepts; manually verify semantics and period dates. If no unique start exists, duration facts remain unresolved.

HTML parsing uses BeautifulSoup. It drops hidden/script nodes, detects Item headings, prioritizes body sections over short TOC occurrences, and extracts ordered paragraphs/table rows. The table serializer preserves visible cells and span attributes, not a perfect reconstruction of every merged financial table; numbers always come from reviewed normalized XBRL facts. Chunk source locators describe ordered parser block ranges and row indices, not fabricated page numbers. The parser regression fix ignores repeated page number/PART/bare Item header groups in Microsoft reports rather than treating them as new section starts. Narrative defaults are 220 words with 35-word overlap (not tokens); table rows use separate contextual serialization.

Indexing takes text with company/year/section metadata. BGE-small produces normalized vectors; index uses exact inner-product search within company-year scope. NumPy exact search is the portable default. FAISS may be enabled explicitly with `FINSIGHT_USE_FAISS=true` when its native package is verified for the host. BM25 uses scoped document term frequencies and RRF merges rank lists. Cross-encoder gives query/passage relevance order. CPU fixture hash vectors and lexical overlap reranker are clearly distinct from pretrained neural modes.

## Online workflow

```mermaid
flowchart TD
 Q[Validate company / year / request] --> P[Plan narrative, numeric, mixed or risk delta]
 Q --> C[Clarify or refuse unsupported]
 P --> T[Execute document and/or financial tools]
 T --> G[Assess evidence coverage]
 G -->|Missing group, at most 2| R[Rewrite and broaden section search]
 R --> T
 G -->|Ready or retry limit| S[Compose source excerpts and tool-owned table]
 S --> V[Exact quotation and ID validation]
 V -->|Invalid, at most one| X[Deterministic extractive repair]
 X --> V
 V --> F[Finalize answered, partial or insufficient evidence]
```

The route is a real LangGraph StateGraph. All state is request-local. The LLM can propose typed plan or quote IDs, never raw SQL, shell or filesystem actions. Explicit scope and recognized metrics are enforced. Issuer aliases are derived from the loaded snapshot, with only a small set of well-known current-company aliases retained for user-friendly names such as Google. In the patched Ollama route, a response JSON Schema constrains fields and allowed metrics. A conservative deterministic scope guard compares the LLM proposal against recognized requested intent and metrics, retains the requested route on conflict, and logs model_proposal and warning. The plural metric patch accepts terms such as operating margins and current ratios. Unknown aliases and ambiguity remain limitations; ask for clarification rather than inventing metrics. Numeric facts are fetched using parameter placeholders and an allowlist. Calculator functions ensure matching periods/units and nonzero positive denominator. Growth requires consecutive annual dates. Values are displayed with scale but stored as exact decimal strings.

The selected local model is qwen2.5:3b in Ollama, set explicitly per terminal. The agent traces tool names and sanitized arguments, durations, retries, warning status, model proposals, validation field/type details and counts. It does not output hidden internal reasoning. In fixture mode rules plan and extract; in Ollama/HF mode invalid model outputs trigger explicit fallback in trace.

## Verification and limitations

- Evidence-selection patch (rules and Qwen development and held-back runs measured): retain the original retrieval question; separate clearly identifiable mixed-question document clauses; rank complete source sentences across all returned chunks based on lexical topic relevance and send compact, balanced excerpts to the LLM. Allow up to two verified excerpts per group for narrative/mixed, one for risk delta. Exact quote checks plus topic matching are not semantic entailment. The 8 GB laptop retains Qwen2.5-3B.
- Citation IDs link to facts or chunks in the original snapshot. Table values and ratio outputs are deterministic tool results; no model-authored numerical synthesis.
- Missing values, invalid scope and unsupported forecasting are intended to yield non-answer or partial status. The observed rules baseline wrongly answered one irrelevant astronomy query via lexical overlap; out-of-domain rejection is not guaranteed.
- Paired risk excerpt comparison distinguishes identical/different retrieved wording; it never claims that exposure increased, decreased or disappeared without sufficient evidence.
- No user authentication, production-grade multi-tenant isolation, distributed tracing, public network search, cross-filing restatement modeling or full visual multimodal processing. Local prototype only; use additional security controls before public exposure.
- Model inference and real data were exercised locally; the selected 3B model completed the 54-case held-back evaluation (47/54 strict successes), with weaker text-reference coverage than numeric accuracy. Exact quote selection remains a limitation (including empty selections and chunk-edge truncation). See [current project status](../PROJECT_STATUS.md) and [measured experiments](EXPERIMENT_LOG.md).

## Selectable query router (Chapter 18A)

The agentic mode can choose legacy or semantic using FINSIGHT_QUERY_ROUTER. Semantic routing uses scoped validations, approved aliases, clause splitting, an optional typed LLM metric proposal and BGE description agreement. It retains existing financial tools and source verification. Unknown mappings clarify; BGE thresholds are provisional. See [QUERY_ROBUSTNESS.md](QUERY_ROBUSTNESS.md) for flow and limitations.
