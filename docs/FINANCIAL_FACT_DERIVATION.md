# Reviewed total-liabilities derivation — dataset expansion

Date: 2026-12-25

## Problem

The expanded SEC snapshot `sec_five_fy22_24` contains 15 annual reports,
11,568 chunks and a successfully generated BGE/FAISS index. Structural
validation reported 132 financial facts and three unresolved ones. All
three are Amazon (AMZN) total liabilities, FY2022–FY2024, with zero
matching consolidated annual `us-gaap:Liabilities` candidates.

The uploaded Amazon 10-K HTMLs and Company Facts JSON matched the
SHA-256 values in the ingestion manifest. Inspection of the consolidated
balance sheets confirmed that they display current liabilities and
individual noncurrent liability categories, total assets and total
stockholders' equity, but no separate consolidated total liabilities
row. A liabilities tag in another context is not a suitable substitute.

## Independent source check

Figures below are USD millions. The XBRL values for assets, equity,
combined liabilities and equity, and current liabilities matched the
consolidated balance sheet for each original accession. Calculated
liabilities were independently reconciled against the four displayed
liability category totals in each of the three uploaded filings.

| Fiscal year | Assets | Total equity | Assets minus equity | Sum of liability categories |
|---|---:|---:|---:|---:|
| 2022 | 462,675 | 146,043 | 316,632 | 155,393 + 72,968 + 67,150 + 21,121 = 316,632 |
| 2023 | 527,854 | 201,875 | 325,979 | 164,917 + 77,297 + 58,314 + 25,451 = 325,979 |
| 2024 | 624,894 | 285,970 | 338,924 | 179,431 + 78,277 + 52,623 + 28,593 = 338,924 |

Source accessions: 0001018724-23-000004, 0001018724-24-000008,
0001018724-25-000004. These three values are derived, not a separately
reported consolidated total.

## Solution and safeguards

- Preserve directly reported totals; conflicting direct values remain
  unresolved. Only try the fallback when there are no matching direct
  candidates and no explicit direct-tag override.
- Require an explicit reviewed consolidated balance sheet, keyed by
  accession in `configs/reviewed_balance_sheets.json`. Bind the review
  to the exact filing hash and Company Facts JSON hash. Ingestion/raw
  integrity verification runs before normalization. No numeric answer
  values are stored in the review configuration.
- Match original 10-K accession, filing date, end date, instant
  observations and USD. Require a unique value for total assets,
  total equity, current liabilities and liabilities plus equity.
- Check total assets equal combined liabilities and equity, and that
  calculated total liabilities are nonnegative and at least current
  liabilities. Reject known nonzero temporary equity and incompatible
  parent-only equity / noncontrolling interests.
- Use Decimal subtraction. The extra guards are not a general proof of
  accounting completeness; the accession-specific layout review is
  mandatory. Future filings with unfamiliar equity structures, or changed
  source hashes, require a new review. Do not relax the guards just to
  obtain 100% coverage.
- Persist the calculation formula, two contributing XBRL observations
  and two additional balance-sheet checks in facts.jsonl and SQLite
  derivation_json. The result is marked as derived, not as a reported
  us-gaap:Liabilities fact. The existing API and UI calculation-lineage
  display can show the two inputs; the derived result and both inputs
  have citations. Existing direct inputs and metric catalog are unchanged.
- Old SQLite snapshots remain read-compatible; only re-normalized
  databases receive the new nullable column. No change to document
  chunks, embeddings, FAISS, or original snapshot is required.

## Verification

Six new regression tests cover success, exact source review requirement,
direct-fact priority and conflict abstention, incompatible inputs,
special equity observations, and persisted SQL lineage/citations.
All six test functions passed in an isolated Python harness. The
execution runtime lacked pytest, BeautifulSoup and requests; import-only
stubs for the unused download/HTML dependencies were used to execute the
real financial normalization and SQLite functions. The full pytest
suite must still be run in the local rag environment.

An isolated snapshot using all three uploaded Amazon filings and
their actual JSON facts was normalized before and after the change:

| Result | No review | Reviewed fallback |
|---|---:|---:|
| Selected | 24 | 27 |
| Directly reported | 24 | 24 |
| Derived | 0 | 3 |
| Unresolved | 3 | 0 |

All existing 24 directly reported records were byte-equivalent as
Python records (including their evidence IDs), and the three SQL query
results matched the independently reconciled figures above. Calculation
lineage and evidence references were tested. This is an isolated
three-filing check, not the entire five-company snapshot or an
end-to-end RAG evaluation.

## Apply and verify locally

From the project root, stop any running FastAPI backend if necessary
to avoid an open SQLite file on Windows. Extract the patch over the
existing repository; keep existing data and the journal.

```powershell
$env:FINSIGHT_QUERY_ROUTER="legacy"
python -m pytest -q
python -m finsight normalize-facts --snapshot sec_five_fy22_24 --balance-sheet-reviews configs/reviewed_balance_sheets.json
python -m finsight validate --snapshot sec_five_fy22_24
python -m finsight facts --snapshot sec_five_fy22_24 --tickers AMZN --years 2022 2023 2024 --metrics total_liabilities
python -m finsight validate --snapshot sec_fy22_24
```

Expected if the local snapshot matches the uploaded inputs and no other
tests were added: 116 passed and 1 skipped; 135 total financial records
(132 directly selected and 3 derived), zero unresolved. The original
snapshot remains 81 direct records, zero unresolved. The existing
11,568-vector index should pass validation without rebuilding.
Review the actual results before reporting completion. If the original
source bytes changed, the review must be redone rather than overriding
the checksum.

Use the explicit review option whenever rebuilding the expanded
snapshot's fact database. Without this option, the three records remain
unresolved by design. Keep the original three-company snapshot untouched
and restore the semantic router for application tests.

## Development journal entry (append; do not replace existing history)

### 2026-12-25 — Source-reviewed derived financial facts

Problem: Amazon's original FY2022–FY2024 10-K consolidated balance
sheets did not supply a matching total liabilities XBRL observation.
The expanded snapshot therefore had 132/135 selected financial facts.

Improvement: Added an opt-in, exact-source-hash-bound accounting
fallback using assets minus total equity for independently reviewed
consolidated balance sheets. Direct reported values retain priority,
ambiguous or incompatible inputs abstain, and derived facts preserve
source inputs and calculation lineage.

Verification: The uploaded filings reconciled to USD 316.632B,
325.979B, and 338.924B for FY2022–FY2024. Six targeted test functions
passed and an isolated Amazon-only normalization improved from 24
direct facts plus three missing to 24 direct plus three derived
facts; no existing direct records changed. Full local pytest, the
expanded 15-filing validation and UI/agentic smoke tests remain pending.

No embedding or FAISS rebuild is needed. The historical snapshot and
its evaluation reports were not modified.
