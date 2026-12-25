# Dataset expansion — table-based Item heading parsing fix

Date: 2026-12-25

## Problem observed

The new SEC snapshot `sec_five_fy22_24` successfully downloaded 15 10-K
filings for AAPL, MSFT, GOOGL, AMZN and META (FY2022–FY2024).
Parsing stopped at Amazon FY2022:

```text
FinSight error: ValueError: No body chunks found for 0001018724-23-000004; inspect filing/parser
```

The uploaded source file `0001018724-23-000004.html` has SHA-256
`c294eb17884002b805d959d9354174645679e37c846cc0484b867701b980f7c8`,
matching the ingestion manifest. The confirmed failure is a layout
incompatibility, rather than evidence of a corrupted download.

## Root cause

In this filing the Item headings are arranged in tiny layout tables.
After an empty width-setting row, there is one populated row with the
Item label in one cell and the heading title in a separate cell. For
example:

```html
<table>
  <tr><td></td><td></td></tr>
  <tr><td>Item 1A.</td><td>Risk Factors</td></tr>
</table>
<div>Risk disclosure paragraphs follow here.</div>
```

The previous parser only treated ordinary text blocks as candidate Item
boundaries; it excluded their descendants within tables and classified
each table as tabular data. Consequently the section markers were lost.

## Improvement

In `src/finsight/parse.py` introduce `table_item_heading`, which recognizes
a layout table when:

- there is exactly one nonempty row and exactly two nonempty cells;
- the first cell consists only of a recognized SEC Item number;
- the second cell starts with a letter, and the combined heading is short;
- the table contains no nested table or hyperlink.

The matched table is classified as a text heading at the same block
index and passed to the existing section selection algorithm.
Both target and non-target Item boundaries are recognized to prevent
later unrelated sections from leaking into selected chunks. Ordinary
financial tables are still processed as tables. The parser reports
`table_item_headings_detected` in each document's parse report.

This is a general layout heuristic, not a company-specific lookup.
A new layout may still require further inspection; a single non-linked
two-cell table can be ambiguous. Do not interpret heading detection alone
as proof of complete parsing.

## Tests and current verification

New tests: `tests/test_parse_table_headings.py`.

- Mixed layout report including linked and multi-row TOCs, target and
  non-target sections, narrative paragraphs, financial tables.
- Negative cases for linked navigation, multi-row tables, numeric cells,
  ordinary data tables and nested tables.
- Ordinary text headings remain supported.

The patched files passed Python syntax compilation. The new heading
recognizer was exercised against an independent lxml DOM inspection of
the uploaded Amazon source: it recognized 22 unique Item headings
(including 1, 1A, 7 and 8) and rejected six adversarial table examples.
This was a heading-level check, not an end-to-end BeautifulSoup parse.
The current execution environment does not have BeautifulSoup or pytest,
and package installation was unavailable. The full test suite and parsing
of all 15 filings must be confirmed locally before treating the issue as
resolved. Only Amazon FY2022 was supplied for inspection.

## Local verification

From the existing FinSight-AI project root in PowerShell:

```powershell
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
python -m finsight parse --snapshot sec_five_fy22_24
```

The previous suite reported 107 passing tests and 1 skipped test; this
patch adds three tests, so 110 passes and one skip are expected if the
suite is otherwise unchanged.

After successful parsing, inspect the new snapshot's parse report:

```powershell
Get-Content data/sec_five_fy22_24/parse_report.json -Raw |
  ConvertFrom-Json |
  Select-Object doc_id, chunk_count, table_item_headings_detected, missing_sections, quality_warnings |
  Format-Table -AutoSize
```

Review all 15 reports: nonzero chunk counts, target sections present,
Item 8 table coverage and no unexplained warnings. Then restore
`FINSIGHT_QUERY_ROUTER=semantic` for the application and proceed with
normalizing facts, building the index, and validating the new snapshot.
Do not rebuild or overwrite the original `sec_fy22_24` snapshot.

## Development journal entry (append; do not replace existing history)

### 2026-12-25 — Cross-company HTML parsing robustness

- **Problem:** The expanded SEC snapshot failed at Amazon FY2022 with
  no body chunks despite successful ingestion.
- **Diagnosis:** The raw filing checksum matched the ingestion manifest.
  Item headings were stored in layout tables rather than ordinary text
  blocks; the original parser ignored them as section boundaries.
- **Change:** Detect narrow two-cell layout heading tables, exclude
  navigation and ordinary data tables, retain the existing section
  selection strategy and record the count of recognized layout headings.
- **Verification:** Python syntax checks passed. A separate lxml DOM
  inspection recognized 22 unique Item headings and rejected six negative
  examples. Three production-parser regression tests were added.
- **Status:** Pending full local pytest and expanded 15-filing parsing.
  Original snapshot and historical evaluation results remain unchanged.
