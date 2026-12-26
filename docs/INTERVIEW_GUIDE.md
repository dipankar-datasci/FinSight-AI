# Interview Demonstration Guide

A structured 5–7 minute walkthrough for demonstrating FinSight AI to recruiters, hiring managers, and senior AI engineering interviewers.

---

## 1. 60-Second Executive Pitch (Problem & Architecture)

> *"Standard RAG chatbots fail on corporate financial analysis in two ways: they either hallucinate or miscalculate numbers inside LLM prose, or they blindly retrieve plausible-sounding excerpts for questions outside their filings. **FinSight AI** solves both with a guarded Hybrid Agentic RAG architecture on local hardware: a fast hybrid router (`6.4 ms` median) separates deterministic SQLite + Python `Decimal` financial arithmetic from verified verbatim SEC Form 10-K quote extraction inside a bounded LangGraph state machine."*

---

## 2. Live UI Walkthrough Sequence

Start the server (`FINSIGHT_SNAPSHOT=sec_five_fy22_24`, `FINSIGHT_BACKEND=ollama`, `FINSIGHT_QUERY_ROUTER=semantic`) and open `http://127.0.0.1:8000`:

1. **Overview & Coverage Tab**:
   - Point out the `5` issuers, `15` Form 10-K filings (`FY2022–FY2024`), `11,568` indexed chunks (`BAAI/bge-small-en-v1.5`), and `135` verified XBRL facts (`132` direct + `3` reviewed Amazon derived liabilities).
2. **Financial Analytics Tab**:
   - Toggle `AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META` and switch Chart Metric to `Operating Margin (%)` and `Revenue` — emphasize that charts and CSV exports come directly from `GET /api/v1/analytics` backed by SQLite + Python `Decimal`, with auditable formula lineage cards underneath.
3. **AI Financial Assistant — Multi-Company Numeric Comparison**:
   - Query: *"Compare operating margin and net margin across AAPL, MSFT, GOOGL, AMZN, and META in FY2024."*
   - Show the **System Transparency Strip** (`intent: numeric`, `query_router: semantic`, `< 50 ms` latency without even invoking the LLM!) and the **Calculation Audit** cards (`operating_income / revenue`).
4. **AI Financial Assistant — Qualitative + Mixed Query**:
   - Query: *"What was Amazon's net profit after tax in 2024, and what AWS or cloud competition risks were cited?"*
   - Highlight how `intent: mixed` executes both SQLite XBRL lookup and Hybrid (`BGE + BM25 + Lexical Rerank`) retrieval, and how `verify()` guarantees every claim is a verbatim 10-K substring linked to its `Item 1A` citation and SEC EDGAR URL.
5. **AI Financial Assistant — Unseen Paraphrase & Boundary Guardrails**:
   - Unseen ratio paraphrase: *"What is Apple's ratio of current assets and current liabilities in FY2024?"* -> maps automatically to `current_ratio`.
   - Sub-annual / ambiguity guardrails: *"What was Apple's Q2 2024 revenue?"* or *"What is the quadratic formula?"* -> demonstrates safe `clarification_needed` / `unsupported` abstention (`0` unsafe routes).
6. **Evaluation & Benchmarks Tab**:
   - Switch between `sec_five_benchmark_qwen_v2` (`90.0%` task success, `100%` numeric accuracy, `100%` passage recall) and the `Query Routing & Generalization Benchmarks` table (`100%` on `generalization_v1.jsonl` vs `50%` LLM-first General V2).

---

## 3. High-Signal Technical Interview Q&A

- **Why didn't you use an LLM-only router or multi-agent swarm?**
  *"We benchmarked an LLM-first 22-operation schema (`general`) on `qwen2.5:3b` and measured `50.0%` routing accuracy at `19.3s` median latency. Our Unified Hybrid Router keeps common queries at `6.4 ms` while reserving `qwen2.5:3b` + BGE candidate verification solely for unfamiliar paraphrases and out-of-domain checks — hitting `100%` (`20/20`) on `generalization_v1.jsonl`."*
- **How do you prevent numeric hallucination?**
  *"The LLM never generates or manipulates numbers. Ratios are computed in Python `decimal.Decimal` from SQLite XBRL facts, and every table cell carries a verifiable `evidence_ids` lineage check inside LangGraph's `verify` node."*
- **How do you handle prompt injection inside 10-K filings or user queries?**
  *"All external text is passed inside JSON payloads labeled as untrusted data, SQL/code execution tools do not exist, and extracted quotes must pass exact verbatim substring verification against retrieved chunks."*
