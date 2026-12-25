"""Merge the reviewed five-company V2 milestone into existing Markdown history.

No project source changes, no network, no third-party packages.
Run from the project root or pass --project-root. Use --dry-run to preview.
Existing text is preserved; repeated execution does not duplicate the entries.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

MARKER = "<!-- finsight-five-company-v2-reviewed-2026-12-25 -->"

README = """## Current release candidate — five-company V2 (2026-12-25)

**Current stage:** core implementation and expanded-data development benchmark complete;
five-company local UI acceptance, feature-branch publication/CI, Docker and cloud pending.

- Historical SEC snapshot: `sec_five_fy22_24`, AAPL/MSFT/GOOGL/AMZN/META, FY2022–2024, 15 filings, 11,568 chunks, 135 normalized facts (three reviewed derivations), zero unresolved.
- Agentic RAG: guarded semantic query router, BGE-small-en-v1.5 embeddings, hybrid retrieval, lexical reranker, Qwen2.5:3b via Ollama, safe SQL and exact Decimal calculations.
- Reviewed 30-case **exposed development/regression benchmark**: V1 24/30 (80%) → V2 27/30 (90%) strict task success; numeric 23/23, retrieval reference recall 14/14, answer reference coverage 11/14, citation ID validity 53/53.
- Reported regression suite: 131 passed, 1 skipped. Numeric and mixed workflows performed well on the compact suite; narrative latency and paired-year evidence selection remain limitations.

Read [current evaluation and failure review](docs/FIVE_COMPANY_FINAL_EVALUATION.md),
[release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md), [project status](PROJECT_STATUS.md)
and [living development journal](DEVELOPMENT_JOURNAL.md).

The older three-company benchmark, commands and progress notes retained below are historical;
use the five-company release checklist for the current local demonstration. No live market or investment advice.
"""

STATUS = """## CURRENT STATUS — five-company V2, 2026-12-25

**Active phase:** pre-deployment release candidate acceptance. The original project was pushed
at reported commit `664d08e`; the improvements are on reported local branch
`improve/query-robustness`. New commit, push and CI have not been confirmed.

| Milestone | Observed state |
|---|---|
| Original SEC pipeline, historical benchmark, local UI | Complete for the 3-company baseline |
| Query robustness | Semantic router implemented; dev routing 30/30 after guarded LLM/BGE candidate improvement; routing-only, not answer accuracy |
| Five-company dataset | 15 filings, 11,568 chunks, 135 facts, 0 unresolved after reviewed Amazon derivation |
| Five-company V1/V2 | 24/30 → 27/30 strict success; status 30/30, numeric 23/23, retrieval 14/14, answer passages 11/14 |
| Local regression | Reported 131 passed, 1 skipped |
| V2 case-level failure review | Complete; three failures retained, risk-delta regression documented |
| Five-company frontend/API smoke | Pending; earlier three-company UI tests were completed |
| New Git commit / remote push / CI | Pending verification |
| Docker / cloud deployment | Pending |

**Local demonstration settings:** `sec_five_fy22_24`; `semantic` router;
`ollama`; `qwen2.5:3b`; CPU embedding/reranking; `lexical`; top-k 4.
Evaluation dashboard: `reports/sec_five_benchmark_qwen_v2/metrics.json`.
Keep `sec_fy22_24` intact as a baseline. Do not rebuild either snapshot or run more tuning on the exposed benchmark.

**Next step:** [five-company release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md), starting with local API/UI.
[Final V2 benchmark and limitations](docs/FIVE_COMPANY_FINAL_EVALUATION.md).

### Historical status records (retained below)

The earlier checkpoints below describe the prior stages, not the active release candidate.
"""

JOURNAL = """## 2026-12-25 — expanded SEC corpus, focused evidence and release-candidate review

**Problem:** The original query planner handled canonical metric words but not arbitrary paraphrases. The
three-company legacy rule router succeeded on 10/30 routing dev cases, with eight expected-stop routes marked ready.
Legacy Qwen reached 14/30, with four such unsafe-ready routes.

**Diagnosis and fix:** The guarded semantic router matched supported aliases and clause intent before using
a model fallback. Initial semantic rules and semantic Qwen each achieved 28/30 with zero unsafe-ready routes.
The two flexible phrases about operating cash flow and income after all costs/taxes returned null proposals.
A candidate-aware structured prompt plus independent BGE agreement recovered both with similarities/margins
0.8498/0.0932 and 0.8215/0.0967. Semantic Qwen V2 got 30/30 dev routes, zero unsafe-ready routes; this
measures only routing, not answer quality. Reported old 54-case semantic full-answer regression remained
47/54 strict success, 44/44 numeric fields, 11/15 retrieval refs and 7/15 answer refs; median 15.66 ms
instead of legacy Qwen's 10,743.2 ms. A known old benchmark became an exposed regression set.

**Dataset expansion problem:** Added AMZN and META to a separate five-company snapshot. Amazon FY2022
parser reported no body chunks (accession 0001018724-23-000004); fix handling table-based filing headings.
Building BGE index on the 8 GB i3 laptop consumed high CPU and took over 30 minutes, but finished.
It produced 15 filings, 11,568 chunks, 384 dimensions. The original 9-filings snapshot was preserved.
Three AMZN total-liabilities tags were missing; reviewed total-assets minus total-equity derivations
resolved them without silently substituting a different concept. Result: 135 facts, 0 unresolved.
The expanded corpus remains fixed at FY2022–2024.

**Evaluation problem:** Automatically generated numeric drafts were not independent reviewed answers.
Created a compact source-reviewed benchmark of 30 cases (23 labels for numeric fields, 14 for reference
passages); offline validation passed. V1 Qwen: 24/30 strict success; 23/23 numeric; 9/14 retrieved;
7/14 selected. Six automatically flagged failures required manual diagnosis.

**Focused evidence fix:** V2 improves topic-focused sparse candidates/reciprocal-rank fusion, extraction
of complete filing bullet spans, relevance, and evidence selection. This changed application code, not
weights, data, index or benchmark labels. Reported tests: 131 passed, 1 skipped. V2: 27/30 strict
success, 30/30 status, 23/23 numeric, 14/14 retrieved references, 11/14 chosen references, 53/53
valid citation IDs. Four cases improved, one regressed. All four abstention cases succeeded.
Risk-delta strict performance fell from 2/3 to 1/3; mixed improved from 1/3 to 3/3, narrative 2/5 to 4/5.
Narrative latency remains material: V2 median 23.56 s, mixed 32.40 s, risk-delta 43.84 s.

**Diagnosis of remaining failures:** Meta five-v1-17 uses relevant alternative evidence rather than the
labeled passage; Amazon five-v1-24 and Microsoft five-v1-26 retrieve both references but select a less
specific FY2022 excerpt. Preserve strict 27/30; no relabeling or inflated adjusted score.
See [full review](docs/FIVE_COMPANY_FINAL_EVALUATION.md). This is an exposed iterative benchmark;
not a blind independent test, population-wide accuracy or production certification.

**Status:** verified against supplied output and paired reports; V2 local five-company UI acceptance,
new Git commit/push and CI pending. Stop iterative tuning on these labels. Next action:
[release checklist](docs/FIVE_COMPANY_RELEASE_GUIDE.md). Continue appending each problem, change,
actual result and limitation rather than deleting the old history.
"""

EXPERIMENT = """## EXP — Five-company V1 versus V2 (2026-12-25)

Same `sec_five_fy22_24` snapshot, 30 reviewed cases, 23 numeric fields, 14 passage labels;
semantic router, Ollama qwen2.5:3b, agentic, BGE-small-en-v1.5, lexical, top-k 4, CPU.
V1 and V2 configs match except code hash and timestamp. V1-informed improvements make this
an exposed development/regression benchmark, not an independent test.

| Run | Strict success | Numeric | Retrieval refs | Answer refs | MRR | Median / P95 |
|---|---:|---:|---:|---:|---:|---:|
| `sec_five_benchmark_qwen_v1` | 24/30 | 23/23 | 9/14 | 7/14 | .5909 | 29.50 ms / 49.72 s |
| `sec_five_benchmark_qwen_v2` | 27/30 | 23/23 | 14/14 | 11/14 | .7727 | 32.65 ms / 43.84 s |

Both 30/30 statuses and 53/53 citation IDs. Four fail-to-pass, one pass-to-fail.
V2 still misses labeled answer evidence on three cases (-17, -24, -26);
risk-delta regressed to 1/3. Local regression reported 131 passed, 1 skipped.
Run configs, original compact outputs, and exact case definitions:
[evaluation_artifacts/five_company](evaluation_artifacts/five_company/).
See [case-level review](FIVE_COMPANY_FINAL_EVALUATION.md). No further tuning on these cases.
"""

CHANGELOG = """## 2026-12-25 — five-company V2 evaluation reviewed

- Completed guarded query robustness development and preserved the legacy route.
- Expanded to a separate five-company FY2022–2024 corpus; repaired Amazon table-heading parsing and reviewed liabilities derivation. Preserved original snapshot.
- Added source-reviewed 30-case benchmark and focused retrieval/evidence V2 patch.
- Recorded paired V1/V2 strict success 24/30 → 27/30, retrieval refs 9/14 → 14/14, answer refs 7/14 → 11/14; numeric 23/23 unchanged. Risk-delta regression remains.
- Documented remaining three strict failures, CPU latency, run configuration and non-independent benchmark caveat; added aggregate reproducibility artifacts.
- Reported 131 passed, 1 skipped. Documentation-only release review; five-company UI acceptance, feature-branch publication/CI, Docker and cloud not confirmed.
"""

FINAL = """## Latest evaluation: five-company V2

For the expanded historical dataset and current release candidate, see
[five-company final evaluation and failure review](FIVE_COMPANY_FINAL_EVALUATION.md).
Measured 27/30 strict development/regression successes, 23/23 numeric fields,
14/14 retrieved reference labels and 11/14 answer reference labels.
The following older **three-company** evaluation remains a separate historical record.
Do not treat the two different suites as a direct accuracy comparison.
"""

RUN = """## Current run path — five-company V2

For the already prepared snapshot `sec_five_fy22_24`, use the
[five-company release checklist](FIVE_COMPANY_RELEASE_GUIDE.md).
It specifies the current environment, correct V2 report, local five-company UI
checks and Git review. Do not repeat data ingestion, parsing, fact normalization
or indexing. The original three-company setup below is retained for reproducibility.
"""

ENTRIES = {
    "README.md": (README, "readme"),
    "PROJECT_STATUS.md": (STATUS, "top"),
    "DEVELOPMENT_JOURNAL.md": (JOURNAL, "append"),
    "docs/EXPERIMENT_LOG.md": (EXPERIMENT, "append"),
    "CHANGELOG.md": (CHANGELOG, "top"),
    "docs/FINAL_EVALUATION_REPORT.md": (FINAL, "top"),
    "docs/RUN_GUIDE.md": (RUN, "top"),
}

def merge(original: bytes, block: str, placement: str) -> bytes:
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    s = original[len(bom):].decode("utf-8")
    if MARKER in s:
        return original
    nl = "\r\n" if "\r\n" in s else "\n"
    block = (MARKER + "\n\n" + block.strip()).replace("\n", nl) + nl * 2
    if placement == "append":
        return bom + (s + (nl if s.endswith(nl) else nl * 2) + block).encode("utf-8")
    # Insert without replacing any of the previous content.
    offset = s.find("\n") + 1
    if placement == "readme":
        m = re.search(r"^## Project status[^\n]*", s, re.M)
        if m:
            offset = m.start()
    if offset == 0:
        return bom + (block + s).encode("utf-8")
    return bom + (s[:offset] + nl + block + s[offset:]).encode("utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.project_root.resolve()
    evidence = root / "docs/evaluation_artifacts/five_company"
    required = [root / "pyproject.toml", *[root / f for f in ENTRIES],
                root / "docs/FIVE_COMPANY_FINAL_EVALUATION.md",
                root / "docs/FIVE_COMPANY_RELEASE_GUIDE.md"]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        parser.error("Missing project/docs: " + ", ".join(missing))
    # Check packaged and local provenance before labeling this project's current milestone.
    for v in ("v1", "v2"):
        for name in ("metrics.json", "run_config.json"):
            a = evidence / v / name
            b = root / "reports" / f"sec_five_benchmark_qwen_{v}" / name
            if not a.is_file() or not b.is_file() or json.loads(a.read_bytes()) != json.loads(b.read_bytes()):
                parser.error(f"Report missing or different: {b}. Preserve the original reports and check before updating docs.")
    cfg = json.loads((evidence / "v2/run_config.json").read_bytes())
    cases = root / "data/sec_five_fy22_24/eval/five_company_benchmark_v1.jsonl"
    if not cases.is_file() or hashlib.sha256(cases.read_bytes()).hexdigest() != cfg["case_sha256"]:
        parser.error(f"Benchmark bytes differ or are missing: {cases}")
    archived_cases = evidence / cases.name
    if not archived_cases.is_file() or hashlib.sha256(archived_cases.read_bytes()).hexdigest() != cfg["case_sha256"]:
        parser.error(f"Archived benchmark bytes differ or are missing: {archived_cases}")
    source = sorted((root / "src/finsight").glob("*.py"))
    code_hash = hashlib.sha256(b"".join(p.read_bytes() for p in source)).hexdigest()
    if code_hash != cfg["code_sha256"]:
        print("WARNING: current source bytes differ from the recorded V2 code hash (possibly line endings).")
        print("The report describes the measured run, not a new execution. Review or restore the evaluated source before release.")
    changes = {}
    for path, (block, location) in ENTRIES.items():
        p = root / path
        raw = p.read_bytes()
        new = merge(raw, block, location)
        if new != raw:
            changes[p] = new
        print(f"{'Would update' if args.dry_run and new != raw else 'Update' if new != raw else 'Already present'}: {path}")
    if not args.dry_run:
        for p, new in changes.items():
            temporary = p.with_name(p.name + ".finsight-docs-tmp")
            if temporary.exists():
                parser.error(f"Unexpected temporary file exists: {temporary}")
            temporary.write_bytes(new)
            temporary.replace(p)
    print(f"{'Previewed' if args.dry_run else 'Updated'} {len(changes)} Markdown files. Existing historical text preserved.")

if __name__ == "__main__":
    main()
