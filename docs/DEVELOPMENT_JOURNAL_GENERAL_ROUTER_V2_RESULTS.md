# 2026-12-26 — General query router V2 measured results and generalization decision

## Reproduced configuration

Three routing-only development runs use the same 16 cases, five-company SEC FY2022–24 snapshot, BGE-small-en-v1.5 (11,568 vectors, 384 dimensions), CPU, Ollama Qwen2.5:3b and lexical reranker. V2 code SHA256: `a4cf488da32262bc9edad698db1308260e22cd3da1c2750135f2821e97492b3a`. The recorded case SHA256 `c30a3180b1e053171fc14da4f4373fbb16099bf611bc92d9fbc8b0af8aeb3116`, manifest SHA256 `014e9f53916b380fa6be1313681db30bf6e8ea585386a7241ec02f8ec8467a77` and index SHA256 `40df1bf96af597a8f8ef45758197be25a25652d6588680b61f825ab1c556a55a` match the prior runs by the user's supplied run config. The V2 run completed at 2026-12-25 19:01:51 UTC (2026-12-26 IST). Preserve original reports.

| Metric | Semantic | General V1 | General V2 |
|---|---:|---:|---:|
| Strict routing success | 8/16 (50%) | 9/16 (56.25%) | 13/16 (81.25%) |
| Status accuracy | 9/16 | 9/16 | 13/16 |
| Metric-set accuracy | 12/16 | 10/16 | 13/16 |
| Ready cases strictly correct | 4/8 | 1/8 | 5/8 |
| Correctly stopped cases | 4/8 | 8/8 | 8/8 |
| Unsafe-ready count | 4 | 0 | 0 |
| Median routing latency | 6.74 ms | 27,933.37 ms | 19,258.17 ms |

V2 recovered cases 02, 06, 07, 13 relative to general V1. +25 percentage points in strict routing success, about 31.1% lower median routing latency than general V1 in these observed runs. This measurement does not establish end-to-end RAG accuracy or broad safety; the same development cases influenced the schema design. It does not replace the earlier five-company answer benchmark. The previously proposed 14/16 development gate was missed by one case; do not retrospectively lower it.

## Remaining failure diagnosis (actual saved traces)

| Case | Expected | Model proposal | Observed cause |
|---|---|---|---|
| 01 | net_income | net_income; span "what amount remained for Amazon in 2024?" | Correct operation but omitted the expense/tax qualifier. BGE ranked revenue first on the incomplete span and rejected it. |
| 03 | operating_margin_pct | operating_income; net_income | Model decomposed one ratio into two raw metrics, attaching "as a percentage" to net_income. BGE rejected operating_income because its top span metric was net_margin_pct. Neither raw-metric proposal nor BGE top candidate is the expected operating margin. |
| 05 | total_liabilities | unavailable_metric twice | Model failed to map a supported concept and copied a catalog-like phrase that was not verbatim. Stop veto occurred before BGE metric verification. |

All three returned clarification_needed; none was routed ready. We cannot conclude that changing BGE thresholds, adding synonyms, or upgrading Qwen alone would fix all three. BGE was operating on model-extracted spans, not on independently established intended metrics. Its top candidate is not a correction or a proof of meaning.

## Decision: freeze implementation and test fresh questions

No source, prompt, metric catalog, BGE threshold, database, embedding index or UI changes in this pack. General V2 stays experimental. Do not optimize against the three failures. The corpus stays at five companies and three fiscal years. Do not rebuild the index.

Added `configs/robustness/generalization_v1.jsonl` with SHA256 `e0daeb46c2cbf8f910578a42bde6133389bc3b6807765233d8de1dd6b425d7f2`: 20 newly authored routing cases not supplied to either planner during implementation, including 12 ready and 8 stop. They are authored with knowledge of the system and prior experiments, not an independently collected or statistically representative blind test. No exact question overlap with the 16-case pilot; labels reflect the available catalog and intended routing contract, not source-verified financial values. They are candidate evaluation labels; human review before running is encouraged, and any later correction must be tracked separately. Scope, intent, metric sets and safe-stop alternatives are explicit.

Proposed new-set diagnostic decision gate (not a replacement for the missed development target): 18/20 strict, at least 10/12 ready, zero unsafe-ready, all 8 stop cases correct, and no incorrect accepted ready route; check actual CPU latency. The first run must be recorded without tuning. Passing would justify further independent real-user tests and an end-to-end comparison, not automatic promotion. If it fails, stop patching individual queries: retain a clearly limited configuration or evaluate a more capable planner on suitable hardware, using a new evaluation set thereafter. Do not misrepresent the narrow semantic benchmark as unrestricted general language robustness.

## Verification

The new 20-case file was checked for JSONL parsing, unique IDs, unique question strings, no exact overlap with the known pilot, approved metric names, expected intents, 12/8 split and Query schema. No real model call or full end-to-end suite run in the authoring workspace. No claim of generalization result yet. Only the new files and journal entry are delivered; the user's existing repository and historical reports remain unchanged.
