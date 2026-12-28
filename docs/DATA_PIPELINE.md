# Data pipeline and snapshot preparation

FinSight serves pre-built local snapshots. Query execution does not contact SEC EDGAR for new filings. Data preparation is separate from the API.

```mermaid
flowchart LR
    SEC["SEC Submissions + CompanyFacts"] --> ING["Acquire and cache source files"]
    ING --> PARSE["Parse 10-K HTML / chunk with document metadata"]
    ING --> NORMAL["Normalize annual XBRL observations"]
    REVIEW["Reviewed balance-sheet derivations"] --> NORMAL
    PARSE --> EMB["BGE embeddings or fixture hashing"]
    EMB --> STORE["Manifest, chunks and vectors"]
    NORMAL --> FACT["Read-only facts.sqlite"]
    STORE --> CHECK["Structural and integrity validation"]
    FACT --> CHECK
```

## Snapshot inventory

| Snapshot | Kind | Issuers | Years | Documents | Chunks | Facts |
|---|---|---|---|---:|---:|---:|
| `demo` | Synthetic | ALP, BRV, CRN (fictional) | 2022–2024 | 9 | 126 | 81 |
| `sec_fy22_24` | SEC | AAPL, MSFT, GOOGL | 2022–2024 | 9 | 7,090 | 81 |
| `sec_five_fy22_24` | SEC | AAPL, MSFT, GOOGL, AMZN, META | 2022–2024 | 15 | 11,568 | 135 |

Counts describe the author's verified local snapshots; they need not be identical after reacquisition. SEC artifacts and model weights are not committed to Git.

## Generate the fictional demo

After installing the base project:

```powershell
python -m finsight demo-init --snapshot demo
python -m finsight validate --snapshot demo
```

The demo uses feature hashing and synthetic facts. It does not require an SEC contact, BGE weights or a generative model.

## Prepare the five-company SEC snapshot

Install optional ML dependencies as described in [Setup](SETUP_AND_DEPLOYMENT.md). Set `SEC_USER_AGENT` to your real project/name and contact email in a private environment or ignored `.env` file. Respect SEC access policies; the client uses approved HTTPS hosts, request pacing, retries, and cached inputs.

From the repository root, run the following on a fresh snapshot location. Do not overwrite a previously validated or benchmarked snapshot unless you have backed it up.

```powershell
python -m finsight ingest --snapshot sec_five_fy22_24 --tickers AAPL MSFT GOOGL AMZN META --years 2022 2023 2024
python -m finsight parse --snapshot sec_five_fy22_24
python -m finsight normalize-facts --snapshot sec_five_fy22_24 --balance-sheet-reviews configs/reviewed_balance_sheets.json
python -m finsight build-index --snapshot sec_five_fy22_24 --embedding bge --device cpu
python -m finsight validate --snapshot sec_five_fy22_24
```

The review configuration is tied to source observations and accession IDs. A new source version can invalidate reviewed values; inspect normalization diagnostics instead of forcing a match. If you already have a trusted complete snapshot, copy it into `data/` and validate it rather than rebuilding it.

## Normalization and lineage

Nine base metrics: revenue, operating income, net income, assets, current assets, current liabilities, total liabilities, operating cash flow, cash and equivalents.

The normalizer checks source form, filing accession, fiscal period, unit and duration (350–380 days for yearly flows), or period-end date for instant values. Reviewed Amazon total liabilities for FY2022–FY2024 can be derived from liabilities-and-equity minus equity using the included review records; the original five-company snapshot contains 132 direct and three reviewed derived facts. The fact store preserves provenance and identifies unresolved values instead of inventing them.

Ratios are computed using `Decimal`: operating margin, net margin, current ratio, revenue growth, and operating cash flow margin. Growth requires a prior fiscal year.

## Artifacts and validation

- `manifest.json`, raw filing HTML and CompanyFacts: source identity and file hashes.
- `chunks.jsonl`, `parse_report.json`: issuer/year/document metadata and extracted text.
- `facts.jsonl`, `facts.sqlite`, `facts_report.json`: normalized values, lineage and diagnostics.
- `vectors.npy`, `index.json`, optional `index.faiss`: normalized vectors and index fingerprints.

Run `python -m finsight validate --snapshot sec_five_fy22_24` before serving. This checks structurally consistent artifacts, not independent manual verification of financial values. Rebuilt data, embedding revisions or environment differences may produce different hashes. The archived run configurations record the actual historical inputs but do not contain the raw dataset.
