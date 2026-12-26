# Data Pipeline & Snapshot Schema

FinSight AI builds self-contained, immutable, SHA-256-verified snapshots under `data/<snapshot>/`. This keeps online query serving deterministic, offline-capable, and reproducible without hitting SEC EDGAR on every user question.

---

## 1. Ingestion to Index Construction Flow

```mermaid
flowchart LR
    SEC1["SEC Submissions JSON (CIK -> 10-K Accession)"] --> DL["ingest.py: Download Primary HTML"]
    SEC2["SEC CompanyFacts API (companyfacts/CIK*.json)"] --> DL2["ingest.py: Cache XBRL Facts JSON"]
    DL --> Parse["parse.py: Clean HTML + Recover Table Headings + Split Item 1A & Item 7"]
    DL2 --> Norm["facts.py: Match Taxonomy Tags + Prioritized Period End + Reviewed Derivations"]
    Overrides["configs/reviewed_balance_sheets.json (Audit-Reviewed Total Liabilities)"] --> Norm
    Parse --> Chunk["retrieval.py: 550-word Chunks (100-word overlap) + Section Metadata"]
    Chunk --> Vec["Encode Vectors (BAAI/bge-small-en-v1.5 or Hash 384-d)"]
    Vec --> Store["Snapshot Directory: manifest.json, chunks.jsonl, vectors.npy, index.json, facts.sqlite"]
    Norm --> Store
    Store --> Val["validate.py: Schema, Integrity & SHA-256 Check"]
```

---

## 2. Built Snapshots Inventory

| Snapshot | Issuers | Fiscal Years | 10-K Filings | Indexed Chunks | SQLite Facts | Embedding |
|---|---|---|---|---|---|---|
| `demo` | `ALP`, `BRV`, `CRN` (Synthetic) | 2022–2024 | 9 | Synthetic fixture | Synthetic fixture | `hash` (384-d) |
| `sec_fy22_24` | `AAPL`, `MSFT`, `GOOGL` | 2022–2024 | 9 | 7,090 | 81 direct XBRL facts | `BAAI/bge-small-en-v1.5` (384-d) |
| `sec_five_fy22_24` | `AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META` | 2022–2024 | 15 | 11,568 | 135 (`132` direct + `3` reviewed derived) | `BAAI/bge-small-en-v1.5` (384-d) |

---

## 3. Parsing & XBRL Normalization Details

### HTML Section Extraction (`parse.py`)
- SEC Form 10-K HTML varies significantly across issuers and filing years (nested `<div>`/`<table>` tags, non-breaking spaces, multi-line TOC headings).
- Table-heading recovery ensures Item 1A (`Risk Factors`) and Item 7 (`Management's Discussion and Analysis`) boundaries are detected cleanly rather than matching table-of-contents links.
- Each extracted chunk carries `id`, `doc_id`, `ticker`, `company`, `fiscal_year`, `section`, `source_url`, and `text`.

### XBRL Tag Selection & Reviewed Fact Derivation (`facts.py`)
- Maps issuer-specific US-GAAP tags to FinSight's `9` canonical base concepts:
  - Example: `Revenues`, `RevenueFromContractWithCustomerExcludingAssessedTax`, `SalesRevenueNet` -> `revenue`.
  - Handles full-year `10-K` duration matching (`~350–380` days for flow metrics; instant period-end date matching for balance sheet items).
- **Reviewed Balance Sheet Derivation (`configs/reviewed_balance_sheets.json`)**:
  - Amazon (`AMZN`) reports consolidated `Total liabilities and stockholders' equity` and `Stockholders' equity` in its Form 10-K XBRL/balance sheets without a standalone `us-gaap:Liabilities` total tag in CompanyFacts for FY2022–FY2024.
  - Instead of silently imputing or letting an LLM guess, `facts.py` supports deterministic, audit-logged derivation (`total_liabilities = liabilities_and_stockholders_equity - stockholders_equity`) backed by reviewed values and filing provenance (`3` derived facts in `sec_five_fy22_24`, `0` unresolved).

---

## 4. Compatibility & Reproducibility Guarantees

- Embedding `11,568` chunks with `BAAI/bge-small-en-v1.5` on CPU takes roughly 30+ minutes.
- On-disk snapshot files (`manifest.json`, `chunks.jsonl`, `vectors.npy`, `index.json`, `facts.sqlite`, `facts_report.json`) preserve backward-compatible schemas across versions so pre-built indexes load immediately without re-embedding.
- Run `python -m finsight validate --snapshot <name>` to verify SHA-256 hashes, file completeness, and non-NaN normalized vectors before serving.
