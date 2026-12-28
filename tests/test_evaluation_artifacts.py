"""Keep archived strict benchmark inputs and report provenance reproducible."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "docs/evaluation_artifacts/five_company"


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def verify_cases(filename, config):
    raw = (ROOT / filename).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == config["case_sha256"], (
        f"{filename} bytes differ from the measured run; check newline conversion"
    )
    cases = [json.loads(line) for line in raw.splitlines() if line.strip()]
    assert len(cases) == config["case_count"] == 30
    assert len({case["case_id"] for case in cases}) == len(cases)


def test_development_archive_matches_case_file():
    config = read_json("development_final/run_config.json")
    assert config["benchmark_role"] == "development"
    verify_cases("five_company_benchmark_v1.jsonl", config)


def test_frozen_challenge_matches_source_record_and_initial_run():
    config = read_json("frozen_initial/run_config.json")
    sources = read_json("five_company_frozen_challenge_v1_sources.json")
    assert config["benchmark_role"] == sources["benchmark_role"] == "frozen_challenge"
    verify_cases("five_company_frozen_challenge_v1.jsonl", config)
    verify_cases("five_company_frozen_challenge_v1.jsonl", sources)
    assert sources["snapshot"] == config["snapshot"]


def test_challenge_regression_is_comparable_but_not_unseen():
    initial = read_json("frozen_initial/run_config.json")
    regression = read_json("challenge_regression_final/run_config.json")
    verify_cases("five_company_frozen_challenge_v1.jsonl", regression)
    assert initial["benchmark_role"] == "frozen_challenge"
    assert regression["benchmark_role"] == "development"
    for key in (
        "snapshot", "dataset_kind", "case_sha256", "case_count",
        "scoring_version", "manifest_sha256", "facts_sha256", "index_sha256",
        "backend", "query_router", "reranker", "modes", "model_settings",
        "embedding",
    ):
        assert regression[key] == initial[key], f"Run mismatch for {key}"


def test_archived_metrics_have_matching_case_counts():
    for path in ("development_final", "frozen_initial", "challenge_regression_final"):
        config = read_json(f"{path}/run_config.json")
        metrics = read_json(f"{path}/metrics.json")["agentic"]
        assert metrics["n"] == config["case_count"]
        assert config["dataset_kind"] == "sec"
        assert config["scoring_version"] == "strict-v2"
        assert 0 <= metrics["task_success"] <= 1
