# Apply the five-company V2 documentation update

This archive contains no changes to the application, data snapshot, index, model, benchmark scoring or existing run directories. It is a documentation-only archive with a small standard-library merge script.

1. Close editors with unsaved Markdown changes. Back up your existing repository if desired.
2. Extract the contents directly into your existing `D:\FinSight-AI` root (not a nested project). These are new files, not replacements for your existing journal or README. If a newly added filename already exists from another edit, review before replacing it.
3. From the activated environment at the project root:
   ```powershell
   python tools/update_five_company_release_docs.py --dry-run
   python tools/update_five_company_release_docs.py
   git status --short
   ```
   The updater checks the original local V1/V2 metrics and run configurations and benchmark checksum, then inserts a clearly marked current milestone into README, PROJECT_STATUS, CHANGELOG, FINAL_EVALUATION_REPORT and RUN_GUIDE, and appends entries to DEVELOPMENT_JOURNAL and EXPERIMENT_LOG. It preserves prior text, uses the existing UTF-8 BOM/newline convention, and does not duplicate entries when rerun. If the dry run errors, do not force an update. Review the path/error first. A source-code hash mismatch prints a warning; do not claim current source is the measured release until verified.
4. Read `docs/FIVE_COMPANY_FINAL_EVALUATION.md` and proceed to `docs/FIVE_COMPANY_RELEASE_GUIDE.md` for local five-company UI acceptance. The historical version of the prior report is retained.
5. Review before Git commit. Compact metrics, configs, failure lists, comparison CSVs and the exact 30-case definition in docs/evaluation_artifacts are intentional small archival files, not the knowledge corpus. Their source-reviewed case definitions describe public annual filings. Detailed prediction logs, raw SEC inputs and other generated data remain local. The review documentation itself doesn't prove a new run, CI or deployment.

No further evaluation or embedding index build is required for this documentation update.
