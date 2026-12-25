# Dataset card

## Three data categories

1. SEC original Form 10-K HTML: annual corporate disclosure evidence. Download via SEC EDGAR using the client's fair-access requirements. The product indexes Item 1, 1A, 7, 8 where found.
2. SEC Company Facts XBRL observations: standardized consolidated USD accounting concepts, as originally filed. Exact period and filing accession are retained; no later comparative data silently substituted.
3. Evaluation data: separately authored and reviewed questions/answers, never inserted into retrieval index. FinanceBench is a separate public benchmark.

There is no SFT or fine-tuning dataset. The fixture generator makes fictional annual filings and facts to exercise the end-to-end code. No real financial data is bundled or fabricated.

## Active snapshot — sec_fy22_24

The fixed historical snapshot reports 3 companies × 3 fiscal years = 9 original
10-K filings, 7,090 chunks (2,021 text + 5,069 table rows), and 81 normalized
accounting facts with no unresolved rows. The BGE-small index has 384 dimensions
and FAISS export. See [PROJECT_STATUS.md](../PROJECT_STATUS.md) for fingerprints.

The initial draft numeric cases (81 dev / 42 test) were cross-checked against
the original consolidated SEC statements, and derived ratios independently
recalculated: 123/123 matched. The reviewed pack adds 40 manual/source-backed
cases and separates eight previously exposed numeric examples. Current counts:
101 dev, 54 held-back test and 8 smoke. Keep evaluation cases outside indexed
content. The check script found all 30 text anchors locally; this establishes
availability, not retrieval accuracy or actual disclosure change.

The pack includes source_fact_review.csv, numeric_case_review.csv,
passage_review.csv and check_eval.py under `data/sec_fy22_24/eval/`.
These audit ledgers document the project reference review; they are not an
independent professional accounting audit. Use the source URLs for further review.

## Artifacts generated in data/<snapshot>

| Artifact | Description |
|---|---|
| raw/ | Cached annual HTML, company submissions, ticker map, XBRL JSON |
| manifest.json | selected filing metadata, source URL, SHA256, scope, kind |
| chunks.jsonl | text/table retrieval records with source and locator |
| parse_report.json | counts and missing sections by document |
| facts.jsonl | unambiguous normalized records and original observations |
| facts.sqlite | read-only queryable verified_facts view (automatically selected, not independently audited) |
| facts_report.json | missing/ambiguous records and candidates |
| vectors.npy / index.json | embedding matrix, hash, revision and dimensions |
| index.faiss | optional FAISS export when installed |
| logs/trace.jsonl | sanitized agent node trace |
| eval_drafts/ | original unreviewed numeric candidates |
| eval/ | reviewed dev/test/smoke and review CSVs; never indexed |

## Human verification

For each company-year, open exact SEC filing from manifest. Verify fiscal year-end date and reporting start, target Item headings, and manually check raw values for revenue, operating income, net income, current assets and current liabilities against consolidated statements. Check unit scale; normalized values in USD unscaled. Record checked source link, statement label, value, period, tag and reviewer. Use manual override only for confirmed tag selection. Label uncertain values or sections as missing. Never relabel financial disclosure text as proof of underlying risk.

The current implementation is conservative. The filing parser may miss body headings or complex nested tables. The audit trail and validation expose issues but do not replace actual accounting review. Source reports may have licensing restrictions; keep raw files local and follow official data terms.

## Sources

- SEC API: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- SEC fair access: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- SEC webmaster FAQs: https://www.sec.gov/about/webmaster-frequently-asked-questions
- FinanceBench: https://github.com/patronus-ai/financebench
- FinQA and TAT-QA can be separately used for supplied-context numerical reasoning, not directly treated as filing retrieval benchmarks.
