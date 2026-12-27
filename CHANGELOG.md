# Changelog

## Unreleased — Portfolio release preparation (2026-12-27)

- Strengthened financial operation, multi-request, issuer/year pair, ratio and follow-up scope guards.
- Improved metric paraphrase recognition, contextual evidence selection and risk comparisons.
- Made synthetic versus SEC provenance explicit across queries, sources, reports, memos and CSV exports.
- Added isolated guest sessions with expiration/action quotas; bounded API request size, rate and concurrency; improved HTTP cache and security headers.
- Verified local Docker workflows for both fictional and real SEC snapshots; added separate liveness/readiness checks.
- Introduced strict-v2 evaluation, source-lineage checks, a frozen source-reviewed challenge and separate post-fix regression.
- Updated the evaluation dashboard to preserve the distinction between first-run and regression results.
- Consolidated public documentation and protected archived benchmark case-file hashes from newline conversion.

## [2.2.0] - 2026-12-26

- Added account/session authentication, CSRF checks, owner isolation, persistent conversation context and light/dark theme.

## [2.1.0] - 2026-12-26

- Added filing-locked research, owner-scoped watchlists and research memos, PDF print and Markdown export, numeric and disclosure screening.

## [2.0.0] - 2026-12-25

- Modularized the React frontend, expanded FastAPI analytics/evaluation endpoints, consolidated query routing and cached lexical retrieval.

## [1.5.0] — Five-company corpus

- Expanded the real SEC corpus to AAPL, MSFT, GOOGL, AMZN and META, FY2022–2024; retained BGE-based dense retrieval and bounded evidence verification.

## Earlier — Initial pipeline

- Implemented SEC ingestion, annual XBRL fact normalization, deterministic financial calculations, fictional fixture generation and reproducible evaluation tools.

Detailed earlier development notes remain in Git history. See [Evaluation](docs/EVALUATION.md) for verified benchmark values and their limitations.
