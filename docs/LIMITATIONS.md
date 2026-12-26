# Known Limitations & Supported Scope

FinSight AI prioritizes **epistemic honesty** over broad, unverified answers. Understanding its exact boundaries is essential for both production use and technical evaluation.

---

## 1. Explicitly Supported Scope

| Dimension | Supported | Unsupported (Rejected Safely) |
|---|---|---|
| **Filing Types** | SEC Form 10-K (`Item 1A` Risk Factors & `Item 7` MD&A) + CompanyFacts XBRL | 10-Q quarterly filings, 8-K events, earnings transcripts, PDF pitch decks |
| **Issuers (Built Snapshots)** | `sec_five_fy22_24`: `AAPL`, `MSFT`, `GOOGL`, `AMZN`, `META`; `sec_fy22_24`: `AAPL`, `MSFT`, `GOOGL`; `demo`: `ALP`, `BRV`, `CRN` | Any issuer not ingested into the active snapshot |
| **Time Horizon** | Full fiscal years `2022–2024` (historical only) | Quarterly (`Q1–Q4`), monthly, YTD, real-time stock prices, future forecasts |
| **Granularity** | Consolidated whole-company financials | Segment/division/product/geographic revenue breakdowns (unless qualitative prose exists) |
| **Structured Metrics** | `14` audited concepts (`9` base USD facts + `5` `Decimal` ratios) | Unindexed GAAP/non-GAAP figures (`EPS`, `EBITDA`, `gross margin`, `FCF`, `CapEx`, `ROE`) |

---

## 2. Technical & Hardware Limitations

1. **Fiscal Year Calendar Alignment**:
   - Companies end their fiscal years on different dates (e.g., Apple ends late September; Microsoft ends June 30; Alphabet, Amazon, and Meta end December 31). FinSight surfaces `period_end` explicitly in every table cell and adds a limitation reminder so cross-company comparisons note calendar offsets.
2. **Risk-Delta Excerpt Alignment (`33.3%` strict match in 5-company v2)**:
   - While hybrid retrieval locates relevant passages from both years `100%` of the time, the `3B` local extractor model (`qwen2.5:3b`) occasionally picks high-level introductory sentences rather than the exact year-differentiated clause. FinSight mitigates this by presenting both verbatim excerpts side by side with a clear `"Excerpt comparison only"` qualification.
3. **Single-Flight CPU Concurrency**:
   - Local `qwen2.5:3b` generation takes ~15–40 seconds per multi-chunk narrative extraction on a dual-core CPU (`i3-10110U`). A non-blocking mutex enforces `HTTP 429` during concurrent `/api/v1/query` calls to keep memory inside 8 GB RAM.
4. **Static Snapshot Model**:
   - New SEC filings require running the CLI ingestion pipeline (`ingest -> parse -> normalize-facts -> build-index -> validate`) rather than auto-syncing live from EDGAR.
