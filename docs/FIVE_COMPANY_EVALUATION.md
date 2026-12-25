# Five-company benchmark v1 — source review and run guide

Date: 2026-12-25. Status: **reference preparation verified; end-to-end benchmark pending**.

## 1. Scope and purpose

- Snapshot: `sec_five_fy22_24`; Apple, Microsoft, Alphabet, Amazon, Meta; FY2022–FY2024.
- Inputs: 15 original 10-K HTML files, five SEC Company Facts JSON files, 11,568 parsed chunks, 135 normalized facts (132 direct and 3 derived), no unresolved facts.
- The automatic `make-eval` run yielded 135 development and 70 test drafts, all unreviewed. These remain unchanged.
- A new compact, author-created source-reviewed benchmark is prepared for the CPU laptop. It is a **fixed expanded-snapshot evaluation / regression suite**, not an independent blind industry benchmark. The narrow source universe and earlier testing overlap; case five-v1-07 deliberately checks a previously exposed liability value. Do not tune the system on this suite and then report its repeated score as unseen performance.

| Family | Cases | Numeric fields | Passage labels |
|---|---:|---:|---:|
| Numeric | 12 | 12 | 0 |
| Narrative | 5 | 0 | 5 |
| Comparison | 3 | 8 | 0 |
| Mixed | 3 | 3 | 3 |
| Risk disclosure delta | 3 | 0 | 6 |
| Abstention | 4 | 0 | 0 |
| **Total** | **30** | **23** | **14** |

The 30 questions cover five companies and all three fiscal years, include requests using paraphrased financial metrics, cross-company and cross-year comparisons, combined SQL/document questions, and explicit unsupported requests. Case families are evaluation categories rather than individual agent intent names.

## 2. Reference review

The supplied manifest and the file SHA-256 digests agree for all 15 HTML files and five Company Facts JSON files. The selected direct numeric values were read from visible inline XBRL facts in original HTML, checking the metric tags, dimension-free consolidated USD context, annual duration or exact balance-sheet date, scale and sign. Source values were checked against accession-specific Company Facts observations and normalized facts; ratios and growth were independently calculated using Python Decimal. Amazon FY2023 liabilities were reconciled as assets minus equity and as current plus noncurrent liability categories. This value is not a directly reported total. For every narrative label, the exact phrase was located in the original HTML and in the correct company's fiscal-year Item 1A parsed text. The source review records original accession, source URLs, context/element IDs where present, displayed values, formula inputs, table rows and narrative anchor chunk IDs. The four abstention labels are project-scope expectations, not claims that no real-world facts exist.

- Cases: `data/sec_five_fy22_24/eval/five_company_benchmark_v1.jsonl`
- Audit: `data/sec_five_fy22_24/eval/source_review_v1.json`
- Preflight: `data/sec_five_fy22_24/eval/check_five_company_eval.py`

All 23 numeric fields and 14 passage anchors passed reference checks during authoring. `reviewed:true` denotes this source review; it does **not** denote external expert adjudication or successful model answers. The files contain evaluation labels, not system prompt additions. Do not index these files or use them as answer context.

## 3. Run on Windows

Extract the ZIP in a separate folder, then merge its `data` and `docs` directories into the project root. Only new evaluation/documentation files are included. Do not overwrite the raw filings, vector index, reviewed prior tests, or existing journal contents.

From `D:\FinSight-AI`, in the existing `rag` environment:

```powershell
python data/sec_five_fy22_24/eval/check_five_company_eval.py
```

Expected: status ok, 30 cases, 23 numerical fields, 14/14 passages, no issues. Stop on mismatch. It checks bytes and anchor availability only, not top-k recall or model answers. It does not rebuild the vector index.

```powershell
$env:FINSIGHT_QUERY_ROUTER="semantic"
$env:FINSIGHT_OLLAMA_MODEL="qwen2.5:3b"
$env:FINSIGHT_DEVICE="cpu"
$env:FINSIGHT_TOP_K="4"
python -m finsight evaluate --snapshot sec_five_fy22_24 --cases data/sec_five_fy22_24/eval/five_company_benchmark_v1.jsonl --out reports/sec_five_benchmark_qwen_v1 --backend ollama --reranker lexical --modes agentic
```

The 11 document-bearing cases may take several minutes on the CPU; do not start BGE reranker or a 7B model. The run writes per-case predictions as it proceeds and creates aggregate metrics at completion. If interrupted, rerun with identical data, configuration, code, case file, model and output directory to resume. A changed run should use a new report directory. No `--allow-draft`, `build-index`, `normalize-facts`, or model download is needed.

```powershell
Get-Content reports/sec_five_benchmark_qwen_v1/metrics.json
Get-Content reports/sec_five_benchmark_qwen_v1/failure_analysis.md
Get-Content reports/sec_five_benchmark_qwen_v1/run_config.json
```

Keep predictions.jsonl and comparison.csv as evidence. Do not publish a success score until the run finishes. Capture code version and the actual run configuration.

## 4. Interpret the results

- Task success = exact expected status, all required numerical fields within tolerance, all specified reference passages in claims, and structurally valid citation IDs. It is a strict benchmark metric, not general financial answer correctness.
- Numeric accuracy counts requested gold fields (23); not a guarantee for all financial metrics. Dollar tolerance zero; ratios/percentages within 0.01 in displayed units.
- Retrieval recall counts expected anchors appearing in retrieved chunks (14 labels). Gold passage coverage counts anchors appearing in answered excerpts. A useful alternate quote can be scored as a miss.
- Citation ID validity verifies references to returned IDs, not all aspects of claim meaning or source completeness.
- The risk-delta cases check references for both years. They do not establish change in realized risk or prove the generated comparative assessment is correct. Case 25 deliberately uses a repeated disclosure; manually ensure no invented change.
- Abstention cases require exact status; a safe alternative status may be a usability classification failure rather than fabricated evidence. Manually check the four responses contain no invented table/claims, since the existing evaluator can count a correctly labeled stop as successful even if extra output is present.
- Read failed narrative answers and manually inspect evidence; separate retrieval misses from selection misses. No tuning or post-hoc label changes before recording v1.
- The old three-company metrics and the new set have different questions/denominators. Do not interpret changes as a controlled before/after comparison. Do not say the 121 automated unit/integration passes imply 100% benchmark accuracy.

## 5. Documentation

Append the journal entry in `docs/DEVELOPMENT_JOURNAL_FIVE_COMPANY_EVAL.md` to the existing root `DEVELOPMENT_JOURNAL.md` once. Add actual measured outcomes to `PROJECT_STATUS.md`, `CHANGELOG.md`, and `docs/EXPERIMENT_LOG.md` only after the local benchmark. This package intentionally does not overwrite those files, because the live laptop may have newer edits.
