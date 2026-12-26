# Interview Demonstration Guide

A structured 6-minute end-to-end demonstration workflow showcasing FinSight AI's research-to-report product loop and technical architecture.

---

## 1. 60-Second Opening Pitch

> *"FinSight AI is an evidence-grounded Agentic RAG and financial research workbench over historical SEC Form 10-K filings (`FY2022–FY2024`). Rather than letting an LLM guess financial numbers or hallucinate filings, FinSight pairs read-only SQLite XBRL + Python `Decimal` calculations with hybrid BGE/BM25 retrieval, strict single-filing scoping, deterministic risk screening, and persistent exportable research memos."*

---

## 2. Step-by-Step Live Walkthrough (`http://127.0.0.1:8000` or `:5173`)

1. **Authentication, Theme & Dashboard (45s)**:
   - Sign in (or register an account) on `LoginPage`, toggle **Dark / Light Mode** (`finsight.theme`), and show fixed historical scope (`sec_five_fy22_24`, `5` companies, `15` filings, `11,568` passages, `135` XBRL facts) with disabled out-of-scope templates.
2. **Financials & Comps + Watchlists (45s)**:
   - Inspect the synchronized **2×2 chart grid** (`Revenue`, `Operating Margin`, `Net Income`, `Operating Cash Flow`), save/load an owner-scoped **Watchlist** persisted in `app_data/finsight.sqlite`, and click **Export CSV**.
3. **Conversational Copilot (`F12`) & Filing-Specific AI (`F1`) + View in Filing (90s)**:
   - Ask *"What was Apple revenue in FY2024?"* in **AI Research Copilot**, then follow up with *"What about 2023?"* and *"What about its supply chain risks?"* — demonstrating inherited scope and fresh DB/filing lookups.
   - Open **SEC Filings**, click **Ask AI** on `AAPL FY2024` to start a locked-filing chat, click **View in Filing** to inspect exact Form 10-K text/coordinates, and show cross-company/cross-year queries clarifying cleanly.
4. **Risk Screener (`F4`) (60s)**:
   - Open **Risk Screener**, run **Run Numeric Screening** across all 5 companies (`Current Ratio < 1.0x`, `Revenue Growth < 0.0%`), then click **Evaluate** on one company's `Cybersecurity Disclosures` cell to show opt-in sequential `Review` vs `Insufficient evidence` (never false `Pass`).
5. **Research Memos & Export (`F3`) (60s)**:
   - Click **Save to Memo** (or create a **Peer Comparison Brief**), add analyst commentary separated from verified evidence, preview the formatted report, and trigger **Export PDF (Print)** / **Download Markdown (.md)**.
6. **Guardrails & Model Governance (60s)**:
   - Show safe abstention on *"What was Apple's Q2 2024 revenue?"* or *"Should I buy AAPL?"*, then open **Model Governance** to walk through measured `reports/release_benchmark` (`86.67%` task success, `95.65%` numeric accuracy, `100%` passage recall) and frozen `release_router_holdout` (`90.0%`, `0` unsafe ready).
