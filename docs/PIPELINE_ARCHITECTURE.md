# AI & RAG Execution Pipeline

This document traces the step-by-step execution logic inside FinSight AI from raw natural-language input through query understanding, multi-modal evidence gathering, and deterministic verification.

---

## 1. Unified Hybrid Query Routing Decision Tree (`query_understanding.py`)

```mermaid
flowchart TD
    Q["User Query + Selected Scope"] --> ScopeCheck["1. Scope Guard: unsupported_reason(), scope_issue(), scope_for()"]
    ScopeCheck -->|"Forecast / Live quote"| StopUnsup["Return status = unsupported"]
    ScopeCheck -->|"Unknown company / Missing filing"| StopMissing["Return status = insufficient_evidence / clarification_needed"]
    ScopeCheck -->|"Valid scope"| Clauses["2. Smart Clause Splitter (_clauses): preserve compound phrases"]
    Clauses --> BoundaryCheck["3. Boundary Guards: NOT_INDEXED, SUB_ANNUAL, SUB_UNIT"]
    BoundaryCheck -->|"EPS, EBITDA, Q2, AWS segment..."| StopClarify["Return clarification_needed with explicit reason"]
    BoundaryCheck -->|"Supported domain"| CatalogMatch["4. Exact Catalog & Ratio Composition Match"]
    CatalogMatch -->|"Ratio phrase + current assets & liabilities"| CurrentRatio["Map -> current_ratio"]
    CatalogMatch -->|"Ambiguous profit / loss / bare margin"| StopClarify
    CatalogMatch -->|"Unfamiliar numeric/ratio clause"| BGEShortlist["5. BGE Concept Shortlist + Ollama MetricProposal + Dual Agreement"]
    BGEShortlist -->|"Agreement >= 0.70 & margin >= threshold"| MetricList["Accepted Metric List"]
    BGEShortlist -->|"Low margin / disagree / rules mode"| StopClarify
    CatalogMatch -->|"No metric hits"| DomainCheck["6. Domain Relevance Check (DOMAIN_HINT or Ollama DomainCheck)"]
    DomainCheck -->|"outside_domain"| StopUnsup
    DomainCheck -->|"corporate_filing_research"| RiskDeltaCheck{"2 distinct years + comparative wording?"}
    RiskDeltaCheck -->|"Yes"| IntentDelta["intent = risk_delta"]
    RiskDeltaCheck -->|"No"| IntentNarr["intent = narrative"]
    MetricList --> Merge{"Narrative clauses also present?"}
    Merge -->|"Yes"| IntentMixed["intent = mixed"]
    Merge -->|"No"| IntentNum["intent = numeric"]
```

---

## 2. Safeguards Preventing Misrouting & Hallucination

1. **Compound Clause Preservation (`_clauses`)**:
   - Splits multi-part queries on `;`, `?`, `, and`, `also`, `as well as`, and independent `and` clauses.
   - Preserves compound metric definitions such as `"after every expense and tax"`, `"short-term and long-term"`, and `"ratio of current assets and current liabilities"` inside a single clause so meaning is not fragmented.
2. **Ratio vs Raw Dollar Disambiguation (`RATIO_PHRASE`)**:
   - Phrases requesting percentages, margins, shares, or ratios filter out raw dollar amounts (preventing `"share of sales kept as net profit"` from matching raw `net_income` USD).
   - Composes `"current assets ... current liabilities"` inside a ratio request directly into `current_ratio`.
3. **Dual LLM + BGE Semantic Agreement (`SemanticMapper.validate`)**:
   - Used only when deterministic catalog aliases miss an unfamiliar numeric paraphrase (keeping median routing at `6.42 ms`).
   - Ollama (`qwen2.5:3b`) must select from the top-4 BGE candidates (or `"clarify"`) and extract a verbatim financial span (`>= 9` chars, `>= 2` non-generic words).
   - FinSight verifies that `BGE(span)` independently agrees on the top metric with `similarity >= 0.70` and separation `margin >= 0.04` (`0.025` when ratio-filtered). Otherwise, the query safely triggers `clarification_needed`.
4. **Cross-Year Risk Delta Detection (`_is_risk_delta`)**:
   - Recognizes comparative prompts mentioning two fiscal years (including `"FY2022 versus FY2024"` or `"between 2022 and 2024"`) and selects balanced Section 1A excerpts across both years.

---

## 3. Retrieval, Reranking & Quote Verification

```mermaid
sequenceDiagram
    participant E as Engine (agent.py)
    participant F as FactStore (facts.py)
    participant R as Retriever (retrieval.py)
    participant M as Ollama (models.py)
    participant V as Evidence (evidence.py)

    E->>E: validate() -> scope tickers & fiscal years
    E->>E: plan() -> route() returns intent & metrics
    par Structured Path (if numeric or mixed)
        E->>F: compare(tickers, years, metrics)
        F-->>E: Decimal tables, formula lineage, fact evidence
    and Unstructured Path (if narrative, risk_delta, or mixed)
        E->>R: search(focus, tickers, years, section_filter)
        Note over R: Dense IP (k=20) + BM25 (k=20) -> RRF -> Lexical/BGE Rerank -> Top-K
        R-->>E: Grounded 10-K Chunks (Item 1A / Item 7)
    end
    E->>E: assess() -> retry once with expanded focus if coverage incomplete
    E->>M: compose() -> EXTRACTOR selects exact quote per company/year
    M-->>E: QuoteSelection JSON
    E->>V: verify() -> check verbatim substring & fact lineage
    alt Any quote invalid or missing
        E->>V: repair() -> deterministic ranked fallback_quotes()
    end
    E-->>E: finalize() -> assemble claims, table, calculations, citations, status
```

### Prompt Injection Mitigation
- User input and retrieved filing excerpts are serialized inside JSON payloads (`messages=[{"role": "system", ...}, {"role": "user", "content": json.dumps(payload)}]`) rather than string-concatenated into system prompts.
- System instructions explicitly label user and document inputs as untrusted data.
- `verify()` rejects any LLM quote that does not exist verbatim in the retrieved evidence chunk and rejects any numeric row whose `evidence_ids` are missing from `State["evidence"]`.
