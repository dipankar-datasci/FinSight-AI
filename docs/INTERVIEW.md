# Interview guide

## 60-second project explanation

FinSight AI is a corporate financial research copilot. Analysts need to combine lengthy public filings with structured accounting figures. I built a hybrid retrieval layer with dense embeddings, BM25, RRF and reranking, plus a validated query-plan tool for read-only financial SQL. LangGraph routes narrative, numeric and mixed questions, performs bounded corrective retrieval and verifies evidence. The system computes financial ratios deterministically and renders citations, comparisons and source traces. I evaluate retrieval and complete task success separately, and run a full-stack local application.

Use that description only after you have personally implemented or studied and run the corresponding features. Report actual results, not fixture scores as real benchmarks.

## Current evidence for interviews

The project currently uses historical SEC EDGAR 10-K filings (three companies,
FY2022–2024), 7,090 chunks, 81 normalized source facts and a locally selected
Qwen2.5-3B Ollama model. The measured deterministic dev baseline was 92/101
strict successes and 90/90 expected numeric fields, but only 5/15 answer
reference labels. The 12-case retrieval ablation found all 15 reference labels
in all modes, with best first-match MRR for hybrid (0.8056). Lexical reranking
did not improve MRR on this small subset. This is a useful failure-analysis
finding, not final model accuracy. BGE neural reranking retrieved 14/15 labels
with MRR 0.5764 and median latency 29.59 s; lexical was selected for the CPU
agentic development pilot. On the shared 26-case development pilot, rules
achieved 17/26 strict successes and Qwen 18/26. Both correctly returned all
15 expected numeric fields, but both covered only 5/15 reference passage
labels in final claims. Qwen improved abstention from 4/5 to 5/5; no family
of document-bearing questions improved in strict success counts. The
reference match is strict substring coverage, not a semantic answer-quality
grade. Case-level failure review confirmed evidence-selection weaknesses and a timeout.
The patch improved strict rules task success from 17/26 to 24/26 and answer
reference coverage from 5/15 to 13/15 without changing the embedding, index,
financial tools or labels. These are development metrics. Qwen v2 achieved 26/26 strict successes on the same development pilot, up from
18/26; reference passage coverage improved from 5/15 to 15/15, and numeric
accuracy remained 15/15. These are development outcomes, not a general
accuracy claim. Local pytest subsequently reported 66 passed, 1 skipped. In the frozen 54-case test, rules achieved 48/54 strict successes (88.89%) and Qwen 47/54 (87.04%). Both scored 44/44 numeric fields, 11/15 reference retrieval recall and 7/15 answer passage coverage. Only 6/12 document-bearing cases passed strictly on both backends. Qwen median latency was 10.74 s, rules 10.52 ms; rules scored one extra case. Qwen is the selected local demonstration model, not the benchmark winner. The local real-data UI smoke checks completed successfully with limitations (see [local test report](LOCAL_APPLICATION_TEST_REPORT.md)); GitHub, CI, Docker and cloud deployment remain pending. Do not claim production readiness. See [final report](FINAL_EVALUATION_REPORT.md) and [experiment log](EXPERIMENT_LOG.md). Distinguish tool-owned arithmetic, structured-output constraints,
intent correction and exact-quote checks from semantic model correctness.

## Suggested live demo

1. Show supported company/year snapshot.
2. Ask about reported supply chain risks; open exact source excerpt and original SEC link (check the link before the demo).
3. Ask for an operating margin; expand calculator lineage.
4. Compare AAPL and MSFT revenue growth across FY2023–2024; highlight period ends.
5. Compare disclosure wording across two years; avoid conclusions about actual risk severity.
6. Ask a forecasting question; show unsupported status.
7. Open measured evaluation report; explain failure cases.

Test every demo prompt on your own snapshot before interview. If network unavailable, cache filings/index and local model. A recorded backup should be clearly labelled.

## Questions and answers

- **Why not fine-tune?** This is a time-varying evidence and calculation problem; retrieving source facts and using exact calculators is more appropriate than memorizing figures.
- **Why hybrid retrieval?** Semantic and exact accounting terms complement one another. RRF merges ranks without comparing raw scores across different scales.
- **What is agentic?** A typed routing/planning workflow dynamically selects tools, verifies scope and performs bounded retrieval correction.
- **How are facts grounded?** Original selected filing accession, unit and reporting dates, canonical tag mapping, exact numeric tool outputs with lineage.
- **Text-to-SQL?** The model emits approved metrics and scoped structured plans; the server compiles parameterized read-only SQL rather than executing arbitrary text.
- **Why not GraphRAG?** The company/year/metric relations fit a relational database; adding graph storage without a relational reasoning need increases complexity.
- **Are citations foolproof?** No. Exact quotation and ID validation prevent certain fabrications, but relevance and completeness still need independent human review.
- **What is the limitation of your dataset?** Frozen historical filings, small universe, missing facts and heuristic HTML parsing. The synthetic test only proves software behavior.
- **How do you evaluate?** Fixed corpus, held-out reviewed cases, reference passage coverage, numerical accuracy, structural citation validity and latency. FinanceBench is separate retrieval-only evaluation.
- **How does it differ from ResolveAI?** ResolveAI uses PEFT and workflow automation; FinSight demonstrates retrieval-intensive research and verified numerical analytics.

## Query robustness (upgrade under evaluation)

Explain why alias-limited planning missed paraphrases; the selectable new route uses controlled financial vocabulary and typed LLM proposal plus BGE similarity agreement only for unfamiliar numeric clauses. Never let LLM guess values. Mention targeted offline fixture results separately from old real held-back results, and say real neural upgrade evaluation remains pending.
