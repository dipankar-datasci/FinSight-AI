# Supported scope and limitations

## Domain coverage

| Dimension | Supported | Not supported |
|---|---|---|
| Source | Ingested SEC Form 10-K and CompanyFacts; especially Item 1A and Item 7 disclosures | Live market feeds, 10-Q/8-K ingestion workflows, arbitrary external documents in the workbench |
| Period | Available full fiscal years (2022–2024 in the prepared snapshots) | Live, monthly, quarterly, YTD or forecast figures |
| Entity | Companies in the active snapshot | Unknown or un-ingested issuers |
| Granularity | Consolidated company financials and relevant narrative disclosures | Unindexed segment/product/geographic numeric breakdowns |
| Metrics | Nine base concepts and five ratios | Arbitrary derived metrics such as EPS, EBITDA, free cash flow, CapEx or ROE |

Synthetic demo values and entities are fictional. They are not substitutes for real SEC evidence.

## Known limitations

- **Accuracy:** the initial 30-case frozen challenge passed 24 cases; after targeted fixes, 29 passed. The remaining case has grounded claims but mismatches both exact expected passages. The post-fix run is not an independent holdout. Perfect measured numeric precision is not a guarantee of correct future answers.
- **Evaluation size:** the two 30-case datasets cover a small issuer/year universe, and challenge label review was AI-assisted, not an external audit.
- **Fiscal calendars:** annual reports have different period ends (Apple in late September, Microsoft in June, and the others in December for this snapshot). Values expose the reported period end; peer comparisons are fiscal-year comparisons, not identical calendar intervals. Growth needs a prior-year row.
- **Narrative answers:** source checks establish excerpt provenance, not necessarily completeness or the best interpretation. Risk comparisons show excerpts rather than proving that a risk changed in severity.
- **Runtime:** BGE needs model files and ML dependencies even with rules extraction. CPU narrative latency varies with warm-up and load. Optional Ollama/HF models can add considerable latency. Single-flight analysis limits concurrent work.
- **Deployment:** SQLite and per-process guards suit a bounded single-worker demo, not scalable multi-tenant service. Use HTTPS, ingress protections and monitoring. Guest workspaces expire; cleanup is delayed and opportunistic. Do not enter confidential information.
- **Snapshot reproducibility:** raw sources are not included in Git; refetching or rebuilding can change fingerprints. Archived reports are measured on historical code and data, not live scores.

FinSight provides research support, not investment advice, an audit opinion or a compliance certification. See [Evaluation](EVALUATION.md) for measured results and [Setup](SETUP_AND_DEPLOYMENT.md) for operating limits.
