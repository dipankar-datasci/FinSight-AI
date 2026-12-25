# Experiment log — FinSight AI

**Updated 2026-12-25.** Results below were reported by the local developer from
actual CLI outputs. The historical authoring fixture results remain in
`reports/SMOKE_TEST.md`. This log is a compact, Git-trackable record; large detailed
predictions and run directories stay local.

## Fixed inputs

- `sec_fy22_24`, 9 original FY2022–2024 SEC reports (AAPL/MSFT/GOOGL); 7,090 chunks.
- 81 canonical reviewed facts. BGE-small-en-v1.5, 384 dimensions; scoped exact
  retrieval, default top-k 4 **per company/year group**.
- `data/sec_fy22_24/eval/dev.jsonl`: 101 cases. `test.jsonl`: 54 held-back
  cases. `smoke_exposed.jsonl`: 8 previously exercised/exposed numeric tasks.
  15 reference passage labels each in dev/test; all 30 found in local text chunks.
- `dev_retrieval.jsonl`: 12 dev document-bearing cases (6 narrative, 3 mixed,
  3 multi-year risk delta), 15 labels. It is a subset, not additional test data.
- Windows local project, selected Ollama Qwen2.5-3B; no comparison between LLMs
  was performed. Rules evaluation uses no LLM, but BGE embeddings remain active.
- Dataset is temporal, not independent-company; repeated disclosed wording
  and reused fact labels can be correlated. Record full model revision,
  environment and config hashes from actual runs if available.

## EXP-01 — Deterministic full workflow, development

Date: 2026-12-23. Output: `reports/sec_dev_rules_agentic_lexical/`.

```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev.jsonl --out reports/sec_dev_rules_agentic_lexical --backend rules --reranker lexical --modes agentic
```

| Metric | Observed result |
|---|---:|
| Cases | 101 |
| Strict task success | 91.09% (92/101) |
| Expected status accuracy | 99.01% (100/101) |
| Numeric accuracy | 100% (90/90 expected fields) |
| Reference retrieval passage recall | 100% (15/15 labels) |
| Gold passage coverage in answer | 33.33% (5/15 labels) |
| MRR, first matching ranked chunk | 0.7639 |
| Citation ID validity | 100% (structural, not semantic) |
| Median latency | 11.17 ms |
| P95 latency | 152.23 ms |

| Family | Cases | Strict successes | Notes |
|---|---:|---:|---|
| Numeric | 81 | 81 | Deterministic numeric tool path |
| Comparison | 3 | 3 | 6 correct expected numeric fields |
| Narrative | 6 | 3 | 3/6 passage labels emitted |
| Mixed | 3 | 0 | 3/3 numerical fields correct; 0/3 exact gold passage labels |
| Risk delta | 3 | 1 | 2/6 passage labels emitted |
| Abstention | 5 | 4 | One unrelated query wrongly answered |

The weighted aggregate is dominated by numeric questions; it is not general
narrative answer accuracy. Fast latency is for deterministic rules, not Qwen.

### Failure review (9 strict failures)

These assessments are qualitative review of the submitted development
predictions, not newly recomputed automatic metrics.

| Case ID suffix | Finding | Improvement to investigate |
|---|---|---|
| aapl22-comp | Content competition instead of requested pricing risk | Relevance and question-specific extraction |
| msft22-cyber | Open-source usage rather than cybersecurity consequence | Select evidence answering risk, not mere term match |
| googl23-comp | Competitor activities rather than innovation consequence | Better direct question grounding |
| aapl23-mixed | Correct ratio, attack description rather than safeguards | Separate financial and narrative subquestions |
| msft23-mixed | Correct cash flow, alternative valid evidence about malicious software updates | Exact-match rubric misses semantic alternatives; do not inflate original score |
| googl22-mixed | Correct income; incomplete, unrelated excerpt | Better selection and chunk-boundary handling |
| aapl-comp-delta | Relevant competition excerpts, but one truncated and no expected phrase | Complete excerpt and same-theme comparison |
| googl-ad-delta | Privacy risk rather than advertiser-spending theme | Same-theme grouping, relevance |
| out-of-domain | Neptune question answered with Azure Orbital product description | Calibrated abstention/domain relevance guard |

Do not hard-code benchmark question strings into prompts or use the held-back
test to fix failures. Inspect source and predictions; compare LLM evidence
selection on development data and preserve automatic plus manual assessments
separately.

## EXP-02 — Retrieval ablation, lexical reranking

Date: 2026-12-23. Output: `reports/sec_dev_retrieval_lexical/`.

```powershell
python -c "import json; from pathlib import Path; p=Path('data/sec_fy22_24/eval/dev.jsonl'); rows=[l for l in p.read_text(encoding='utf-8').splitlines() if json.loads(l)['gold_passages']]; (p.parent/'dev_retrieval.jsonl').write_text('\n'.join(rows)+'\n',encoding='utf-8'); print('Retrieval cases:',len(rows))"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_retrieval.jsonl --out reports/sec_dev_retrieval_lexical --backend rules --reranker lexical --modes dense hybrid reranked
```

Same 12 development cases and 15 target reference labels, no LLM calls.
Retrieval-only modes do not call SQL/calculator even for mixed queries.

| Metric | Dense | Hybrid (RRF) | Hybrid + lexical rerank |
|---|---:|---:|---:|
| Reference recall | 100% (15/15) | 100% (15/15) | 100% (15/15) |
| MRR | 0.6736 | **0.8056** | 0.7639 |
| Answer passage coverage (rules) | **46.67%** (7/15) | 33.33% (5/15) | 33.33% (5/15) |
| Median latency (ms) | 107.53 | 90.69 | **82.03** |
| P95 latency (ms) | 285.79 | 303.31 | **266.96** |
| Citation ID validity | 100% | 100% | 100% |

| MRR by family | Dense | Hybrid | Lexical reranked |
|---|---:|---:|---:|
| Narrative | 0.6667 | 0.8333 | 0.8333 |
| Mixed | 0.7500 | 0.7778 | 0.5556 |
| Risk delta | 0.6111 | 0.7778 | 0.8333 |

**Conclusion:** hybrid has the highest observed first-reference MRR on this
small subset. Lexical reranking does not improve it overall. Dense has higher
exact answer anchor coverage with rule selection. All tie in reference recall.
No statistical significance or reproducible speed ranking is established by
these few sequential runs (warmup/cache effects may matter). MRR is computed
on the first match in concatenated retrieval order across company/year groups,
not a per-group rank metric. Numeric score 0 in retrieval-only mode is by
design; task success/status across mixed cases are not fair retrieval metrics.

## Manual Qwen functional smoke (not held-back evaluation)

Selected Ollama tag `qwen2.5:3b` (observed short ID 357c53fb659c).
Examples previously exercised:

- Single-company AAPL FY2024 supply chain: narrative, requested evidence found.
- Single-company AAPL FY2024 supply chain + operating margin: guard corrected
  numeric proposal to mixed; margin 31.51%.
- Multi-company AAPL/MSFT FY2024 operating margins + supply chain risks:
  plural fix corrected missing metric; 31.51% and 44.64% produced; invalid
  evidence rejected and repaired. End-to-end reported 114.07 seconds.
- AAPL/MSFT FY2023–2024 revenue growth and margin: 8 structured rows, reported
  18.43 seconds; no LLM-authored financial values.
- GOOGL FY2023–2024 regulatory disclosure delta with BGE reranker:
  8 chunks retrieved but Ollama selected zero excerpts, insufficient_evidence
  (167.42 s). Separate rules query answered using different retrieved sets
  (87.45 s); cannot isolate root cause to LLM from those differing inputs.

Trace warnings denote actual repairs or deterministic fallback. Do not label
any of these outcomes as an independent test of all queries.

## EXP-03 — Learned neural reranker (finished)

Date: 2026-12-24. Output: `reports/sec_dev_retrieval_bge/`.

```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_retrieval.jsonl --out reports/sec_dev_retrieval_bge --backend rules --reranker bge --modes reranked
```

The neural BGE reranker completed on the same 12 cases and 15 passage labels:
recall 93.33% (14/15), MRR 0.5764, answer passage coverage 33.33% (5/15),
task success 33.33% (4/12), status accuracy 75%, citation ID validity 100%,
median latency 29,585.15 ms and p95 83,507.41 ms. Numeric accuracy is 0%
(0/3) in the retrieval-only mode; this does not test the agentic financial tools.
Plain hybrid had the best MRR (0.8056). Lexical reranking retained 15/15
recall, MRR 0.7639 and median 82.03 ms, versus neural BGE's 14/15 and 29.59 s.
Select lexical for the existing agentic mode on CPU; keep plain hybrid as an
ablation reference and BGE reranking optional. This is a small development
comparison, not evidence that lexical is universally superior.

| Metric | Dense | Hybrid | Lexical reranked | BGE reranked |
|---|---:|---:|---:|---:|
| Reference recall | 100% | 100% | 100% | 93.33% |
| MRR | 0.6736 | 0.8056 | 0.7639 | 0.5764 |
| Answer passage coverage | 46.67% | 33.33% | 33.33% | 33.33% |
| Median (ms) | 107.53 | 90.69 | 82.03 | 29585.15 |
| p95 (ms) | 285.79 | 303.31 | 266.96 | 83507.41 |

Same cases, same rules backend and BGE embedding index. The timings are
observed, not controlled repeated latency measurements; exclude general
performance claims. No index rebuild or model training is needed.

## EXP-04 — Paired 26-case development pilot (finished 2026-12-24)

The pilot contains 26 reviewed development cases: all 20 non-numeric cases
(6 narrative, 3 mixed, 3 comparison, 3 risk delta, 5 abstention) and six
numeric cases, one per company/year in FY2022–2023, across different metrics.
It is a targeted functional pilot, not a statistically representative
estimate of full-dev accuracy. The original 101 dev, 54 held-back test and
8 exposed smoke cases remain unchanged. Never index the evaluation answers.
The rules comparator and selected Qwen backend have been run with the
same case file and CLI retrieval settings. This compares system
configurations, not multiple learned LLMs; verify hashes from run configs.

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_rules_lexical_pilot --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_qwen3b_lexical_pilot --backend ollama --reranker lexical --modes agentic
```

Both pilot configurations have been measured (26 cases, 15 numeric fields,
15 reference passage labels, 12 document-bearing cases).

| Metric | Rules / lexical | Ollama Qwen2.5-3B / lexical |
|---|---:|---:|
| Strict task success | 65.38% (17/26) | 69.23% (18/26) |
| Expected status | 96.15% (25/26) | 100% (26/26) |
| Numeric accuracy | 100% (15/15) | 100% (15/15) |
| Retrieval reference recall | 100% (15/15) | 93.33% (14/15) |
| Answer reference coverage | 33.33% (5/15) | 33.33% (5/15) |
| First-match MRR | 0.7639 | 0.5903 |
| Citation ID validity | 100% | 100% |
| Median latency (ms) | 54.33 | 33556.54 |
| P95 latency (ms) | 549.99 | 127867.21 |

| Family | Rules strict success | Qwen strict success |
|---|---:|---:|
| Numeric | 6/6 | 6/6 |
| Comparison | 3/3 | 3/3 |
| Abstention | 4/5 | 5/5 |
| Narrative | 3/6 | 3/6 |
| Mixed | 0/3 | 0/3 |
| Risk delta | 1/3 | 1/3 |

Qwen gained one strict success on abstention, not on document-bearing task
counts. Both backends returned all 15 expected numerical fields accurately.
All three mixed questions had the right numerical field but no matching answer
passage, despite retrieving all three reference labels. This is evidence of
a gap between retrieval and final evidence selection/coverage. In narrative
queries Qwen retrieved 5/6 reference passages (rules 6/6); for risk delta,
both retrieved 6/6 but covered only 2/6 in final claims. The 100% citation-ID
metric checks reference existence, not semantic support.

The strict scorer checks whether the normalized expected substring occurs in
a final claim for the same ticker and fiscal year. A valid alternate excerpt
can fail this metric. The reported percentage is not a human-rated measure
of answer correctness. Do not alter reference labels to improve the score.

Possible mechanisms in the current code: the model may rewrite the retrieval
query; the composer provides only two truncated chunks per group to the LLM;
the rules selector and verifier limit final output to one excerpt per
company/year. These are code observations, not confirmed diagnoses of the
eight failed cases. Inspect actual predictions before selecting a fix.

### Qwen strict failures flagged by the evaluator

| Case ID | Family | Expected passages matched |
|---|---|---:|
| dev-manual-aapl22-comp | Narrative | 0/1 |
| dev-manual-msft23-comp | Narrative | 0/1 |
| dev-manual-googl23-comp | Narrative | 0/1 |
| dev-manual-aapl23-mixed | Mixed | 0/1 |
| dev-manual-msft23-mixed | Mixed | 0/1 |
| dev-manual-googl22-mixed | Mixed | 0/1 |
| dev-manual-aapl-comp-delta | Risk delta | 0/2 |
| dev-manual-googl-ad-delta | Risk delta | 0/2 |

All eight reported the expected answered status; all applicable numeric
fields passed. The actual per-case outputs have not yet been reviewed.
No claims of hallucination, semantic correctness or root cause are justified
from the aggregate metrics and automated failure list alone.

### EXP-04A — Case-level diagnosis (finished 2026-12-24)

The user supplied both run configs and 52 predictions (26 per backend).
The two configs agree on case/index/manifest/facts/code hashes, BGE embedding
metadata, lexical reranker, top-k 4, mode agentic, Python 3.12.7 and LangGraph
1.3.5. The Qwen run records `qwen2.5:3b`. The rules run records an unused
Ollama 7B environment default; it does not invoke that model. The original
working source matched the reported code SHA-256:

`d6c050db88e7e349957184ca19287d5d755fb03b0e8bdfb847d125ba7c9c5086`

| Qwen strict failure | Directly observed finding |
|---|---|
| AAPL FY2022 pricing competition | Expected reference not retrieved; cited a relevant alternative about aggressive pricing and low cost structures. |
| MSFT FY2023 market competition | Retrieved reference but cited competition law rather than competition across product markets. |
| GOOGL FY2023 innovation | Retrieved reference; selected partially relevant general technology competition excerpt. |
| AAPL FY2023 ratio + cybersecurity | Numeric correct; cited exposure to cyberattacks, not prevention of unauthorized access. Planner scope guard restored mixed intent. |
| MSFT FY2023 cash flow + malicious updates | Numeric correct; cited customer cloud-account security, not malicious software updates. Planner scope guard restored mixed intent. Rules returned a relevant alternate excerpt for this question. |
| GOOGL FY2022 income + advertising | Numeric correct; fabricated/incorrectly copied quote rejected, deterministic repair chose a truncated partner-related excerpt, while expected anchor was in its cited source chunk. |
| AAPL FY2022/23 competition delta | Both references retrieved and present in cited source chunks; model composition timed out (ReadTimeout), fallback selected imperfect excerpts. |
| GOOGL FY2022/23 advertiser spending delta | Both references retrieved after a broad search retry; output discussed marketing expenses and broad economic factors rather than two comparable advertiser-spending-risk excerpts. |

Rules also selected an unrelated Azure Orbital sentence for a Neptune orbital
period question; a single coincidental word match was sufficient in the old
pipeline. Qwen correctly abstained there. Strict reference mismatch is not
itself proof of a false answer: review valid alternatives separately, with
the rubric unchanged. Source-substring verification is not entailment.

### EXP-04B — Evidence selection patch (rules development run measured)

Changes from the tested pilot version (no question-specific or gold-reference
rules): preserve original retrieval query rather than relying on model rewrite;
isolate clear qualitative clauses in mixed questions for evidence selection;
rank complete source sentences from **all retrieved chunks** with topic-word
overlap, lightweight morphology, adjacent topic pairs and frequency-based
tie-breaking; provide up to four ranked excerpts per company-year in a
round-robin compact prompt (roughly 8,000 character budget); reject unrelated
or fabricated quotes and deduplicate; allow up to two excerpts per group for
narrative/mixed, one for risk delta. Use the same selector for rules and bounded
model fallback. Exact quote/source checks and all SQL/calculator logic remain.

The offline selector was tested with 8 synthetic unit tests (8 passed) and
Python compilation passed. Three additional integration tests were added but
not executed in the authoring workspace because the project's LangGraph and
other test dependencies are unavailable there. A limited replay using only
cited chunks in the uploaded predictions (not the full retrieved set) picked
the advertiser-spending sentence for the GOOGL FY2022 mixed case and comparable
competition/technological-change sentences for AAPL FY2022/23. This illustrates
the change; it does **not** establish real-data retrieval quality, Qwen success,
or overall score improvement. The heuristics may reject valid paraphrasing
or fragmentary disclosures and may still match irrelevant text. The user
must run the complete local test suite and rerun dev before claiming improvement.
No test examples, source facts, metrics calculator or reference labels changed.


### EXP-04C — Rules v2 pilot (finished)

The local developer reported the v2 rules pilot on 2026-12-24 (26 existing
development cases, 15 numeric fields and 15 reference passage labels).
Command and output directory:

```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_rules_lexical_pilot_v2 --backend rules --reranker lexical --modes agentic
```

| Metric | Rules v1 | Rules v2 |
|---|---:|---:|
| Strict task success | 65.38% (17/26) | 92.31% (24/26) |
| Expected status accuracy | 96.15% (25/26) | 100% (26/26) |
| Numeric accuracy | 100% (15/15) | 100% (15/15) |
| Reference retrieval recall | 100% (15/15) | 100% (15/15) |
| Answer reference passage coverage | 33.33% (5/15) | 86.67% (13/15) |
| First-match MRR | 0.7639 | 0.7639 |
| Citation ID validity (structural) | 100% | 100% |
| Median latency (ms) | 54.33 | 40.81 |
| P95 latency (ms) | 549.99 | 294.71 |

| Family | Strict success v1 | Strict success v2 |
|---|---:|---:|
| Numeric | 6/6 | 6/6 |
| Comparison | 3/3 | 3/3 |
| Abstention | 4/5 | 5/5 |
| Narrative | 3/6 | 6/6 |
| Mixed | 0/3 | 1/3 |
| Risk delta | 1/3 | 3/3 |

The patch improves strict success by 7/26 (26.92 percentage points), and
answer passage coverage by 8/15 (53.33 points). Retrieval reference recall and
MRR are unchanged, consistent with a downstream evidence-selection improvement.
The remaining failures are dev-manual-aapl23-mixed and dev-manual-msft23-mixed;
both returned the expected status and numeric value but did not match the
expected answer passage. New predictions have not yet been inspected. Timings
are individual observations, not a controlled speed benchmark. The user
reported the metrics and failure list; the new run config/hash and full
pytest output have not yet been supplied. Do not infer that Qwen improved
until its v2 results exist. This development set informed optimization,
so the 24/26 result is not independent final test accuracy.

### EXP-04D — Qwen v2 pilot (finished)

The developer reported completing the unchanged 26-case Qwen3B v2 pilot on
2026-12-24. Its failure report contained only the header and the automatic
flagging disclaimer. No strict failures were flagged.

```powershell
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/dev_qwen_pilot.jsonl --out reports/sec_dev_qwen3b_lexical_pilot_v2 --backend ollama --reranker lexical --modes agentic
```

| Metric | Rules V1 | Qwen V1 | Rules V2 | Qwen V2 |
|---|---:|---:|---:|---:|
| Strict task success | 17/26 (65.38%) | 18/26 (69.23%) | 24/26 (92.31%) | 26/26 (100%) |
| Expected status | 25/26 | 26/26 | 26/26 | 26/26 |
| Numeric accuracy | 15/15 | 15/15 | 15/15 | 15/15 |
| Retrieval reference recall | 15/15 | 14/15 | 15/15 | 15/15 |
| Answer reference coverage | 5/15 | 5/15 | 13/15 | 15/15 |
| First-match MRR | 0.7639 | 0.5903 | 0.7639 | 0.7639 |
| Citation ID validity | 100% | 100% | 100% | 100% |
| Median latency (ms) | 54.33 | 33556.54 | 40.81 | 18803.35 |
| P95 latency (ms) | 549.99 | 127867.21 | 294.71 | 52412.87 |

Qwen v2 passed all families: numeric 6/6, comparison 3/3, abstention 5/5,
narrative 6/6, mixed 3/3 and risk delta 3/3. Strict success improved by 8/26
(30.77 percentage points) and reference coverage by 10/15 (66.67 points)
compared with Qwen v1. Observed median latency decreased by about 44%; p95
also decreased. These timings are run observations, not a controlled repeated
measurement of speed. This pilot informed development and is not an independent
generalization test. Citation validity checks ID existence, not entailment;
review actual answer content separately. The reported metrics and empty
failure list are available; the Qwen v2 dev run config and full local pytest output have since been supplied; predictions and final test run configs remain to be reviewed.

Decision: keep the 3B model and evidence-selection patch; no further development
tuning is planned before the fixed held-back run, subject to passing the local
preflight and checking representative development answers. Do not change labels,
prompts, retrieval settings or code based on held-back results.

## EXP-05 — Final holdback (both runs completed by 2026-12-25)

**Archived preflight and commands:** completed runs are recorded below; do not rerun merely to reproduce the same score.

1. Keep the tested V2 application, snapshot `sec_fy22_24`, Qwen2.5-3B
   via Ollama (`qwen2.5:3b`), BGE-small-en-v1.5, hybrid retrieval,
   lexical reranking, top-k 4 and agentic mode. CPU embeds/reranks;
   Ollama chooses inference device. No new model, code patch or data rebuild.
2. If the full post-patch suite has not already passed, run
   `python -m pytest -q`. If it reports a failure, stop and share the output.
3. Check the existing v2 run config, model identity (`ollama list`) and
   representative development predictions, especially mixed questions. Confirm
   the actual model/settings match the selected configuration, and answers
   are grounded/relevant rather than merely matching reference words.
   Keep the existing v2 run configs/predictions for reproducibility.
4. Check that the held-back file exists and has 54 nonblank records;
   do not read answer labels or tune against it.

```powershell
Get-Content reports/sec_dev_qwen3b_lexical_pilot_v2/run_config.json
ollama list
(Get-Content data/sec_fy22_24/eval/test.jsonl | Where-Object { $_.Trim() }).Count
```

If model/settings differ unexpectedly, the count is not 54, there is a test
failure, or a major grounding concern appears, pause before the holdback.
Otherwise run both fixed configurations sequentially in fresh output folders.
The evaluator records input, snapshot, facts, index and code hashes in
run_config.json. Preserve the model ID/digest and actual config, and do not
change tuning choices between runs.

```powershell
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_rules_lexical_v2 --backend rules --reranker lexical --modes agentic
python -m finsight evaluate --snapshot sec_fy22_24 --cases data/sec_fy22_24/eval/test.jsonl --out reports/sec_test_qwen3b_lexical_v2 --backend ollama --reranker lexical --modes agentic
```

The rules run is the fast final comparison baseline; Qwen v2 is the chosen
application. These are the same 54 held-back questions, not new data or a new
model selection exercise. No test-driven tuning or relabeling is permitted.
If interrupted, resume only with identical settings and compatible output
directory. Report both complete metrics and failure reports; preserve
predictions.jsonl and run_config.json for qualified case-level analysis.


Results (reported local outputs, not independently rerun): 66 passed, 1 skipped in local regression; rules 48/54 strict successes, Qwen 47/54. Both 44/44 numeric fields, 11/15 retrieval recall, 7/15 answer coverage, MRR 0.5397, 100% citation ID validity. Median rules 10.52 ms vs Qwen 10.74 s; p95 633.85 ms vs 64.19 s.

See [FINAL_EVALUATION_REPORT.md](FINAL_EVALUATION_REPORT.md) for all metrics, family breakdown, flagged cases, reproducibility and limitations. Retain fixed current configuration; do not tune on the now-exposed test. Next: local API/UI verification, with post-hoc prediction review still pending. This is a within-snapshot held-back benchmark, not an independent external dataset benchmark or production guarantee.

## Add an experiment

Copy this block per run, including failed/aborted runs:

```text
ID / date:
Purpose / hypothesis:
Snapshot / split / case count:
Code commit or hash / case hash / index hash:
Backend / model tag+digest / embedder / reranker / top-k / device:
Command:
Report path:
Measured metrics with denominators / latency:
Trace or issue notes:
Conclusion / next action:
Status: planned | running | finished | failed | superseded
```

A new configuration needs a new run directory; never overwrite historical
measurements or report estimated timings as actual timings.

## 2026-12-25 — query robustness patch, offline only

Targeted synthetic 18-case routing-only comparison, rules + lexical, hash embeddings: legacy 4/18 correct routes, semantic 18/18; expected-stop but ready 6 vs 0. Median 0.12 vs 1.09 ms. This is a targeted regression, not a generalization measure. Workspace pytest passed 101 tests with one dependency deprecation warning (mock neural agreement). Vite production build succeeded. Real Qwen/BGE, SEC snapshot routing and answer runs pending; see [QUERY_ROBUSTNESS.md](QUERY_ROBUSTNESS.md). Original evaluation records remain unchanged.

<!-- finsight-five-company-v2-reviewed-2026-12-25 -->

## EXP — Five-company V1 versus V2 (2026-12-25)

Same `sec_five_fy22_24` snapshot, 30 reviewed cases, 23 numeric fields, 14 passage labels;
semantic router, Ollama qwen2.5:3b, agentic, BGE-small-en-v1.5, lexical, top-k 4, CPU.
V1 and V2 configs match except code hash and timestamp. V1-informed improvements make this
an exposed development/regression benchmark, not an independent test.

| Run | Strict success | Numeric | Retrieval refs | Answer refs | MRR | Median / P95 |
|---|---:|---:|---:|---:|---:|---:|
| `sec_five_benchmark_qwen_v1` | 24/30 | 23/23 | 9/14 | 7/14 | .5909 | 29.50 ms / 49.72 s |
| `sec_five_benchmark_qwen_v2` | 27/30 | 23/23 | 14/14 | 11/14 | .7727 | 32.65 ms / 43.84 s |

Both 30/30 statuses and 53/53 citation IDs. Four fail-to-pass, one pass-to-fail.
V2 still misses labeled answer evidence on three cases (-17, -24, -26);
risk-delta regressed to 1/3. Local regression reported 131 passed, 1 skipped.
Run configs, original compact outputs, and exact case definitions:
[evaluation_artifacts/five_company](evaluation_artifacts/five_company/).
See [case-level review](FIVE_COMPANY_FINAL_EVALUATION.md). No further tuning on these cases.

