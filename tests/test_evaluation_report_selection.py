"""Release report selection and provenance (no model/retrieval calls)."""
import json

from finsight.api import _discover_reports

SNAPSHOT = "sec_five_fy22_24"
SHA = "a" * 64


def write_report(directory, *, snapshot=SNAPSHOT, kind="sec",
                 role="development", scoring="strict-v2",
                 created="2026-12-27T12:00:00Z", success=0.9667):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "run_config.json").write_text(json.dumps({
        "snapshot": snapshot, "dataset_kind": kind, "benchmark_role": role,
        "scoring_version": scoring, "case_sha256": SHA, "backend": "rules",
        "manifest_sha256": "b" * 64, "index_sha256": "c" * 64, "facts_sha256": "d" * 64,
        "query_router": "semantic", "reranker": "lexical", "created_at": created,
    }), encoding="utf-8")
    (directory / "metrics.json").write_text(json.dumps({
        "agentic": {"n": 30, "task_success": success}
    }), encoding="utf-8")


def test_current_regression_preferred_when_local_reports_exist(tmp_path, monkeypatch):
    reports = tmp_path / "reports"
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    write_report(reports / "release_benchmark", scoring=None, success=.8667)
    write_report(reports / "portfolio_frozen_challenge_v1", role="frozen_challenge", success=.8)
    write_report(reports / "portfolio_challenge_regression_v1")
    chosen, history, _, paths = _discover_reports(SNAPSHOT, "sec")
    assert chosen == reports / "portfolio_challenge_regression_v1" / "metrics.json"
    assert set(paths) == {"release_benchmark", "portfolio_frozen_challenge_v1", "portfolio_challenge_regression_v1"}
    initial = next(r for r in history if r["id"] == "portfolio_frozen_challenge_v1")
    assert (initial["benchmark_role"], initial["scoring_version"], initial["case_sha256"]) == ("frozen_challenge", "strict-v2", SHA)
    assert (initial["manifest_sha256"], initial["index_sha256"], initial["facts_sha256"]) == ("b" * 64, "c" * 64, "d" * 64)


def test_clean_checkout_uses_committed_archive(tmp_path, monkeypatch):
    monkeypatch.delenv("FINSIGHT_REPORTS_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    archives = tmp_path / "docs" / "evaluation_artifacts"
    monkeypatch.setenv("FINSIGHT_ARTIFACTS_DIR", str(archives))
    base = archives / "five_company"
    write_report(base / "v2", scoring=None)
    write_report(base / "frozen_initial", role="frozen_challenge", success=.8)
    write_report(base / "development_final", success=1.)
    write_report(base / "challenge_regression_final")
    chosen, history, _, paths = _discover_reports(SNAPSHOT, "sec")
    assert chosen == base / "challenge_regression_final" / "metrics.json"
    assert "archived_five_company_frozen_initial" in paths
    assert all(r["is_archived"] for r in history)


def test_mismatching_preferred_report_never_default(tmp_path, monkeypatch):
    reports = tmp_path / "reports"
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    write_report(reports / "portfolio_challenge_regression_v1", snapshot="demo", kind="synthetic")
    write_report(reports / "portfolio_real_rules_v5", kind="synthetic")
    write_report(reports / "matching_run")
    chosen, _, _, paths = _discover_reports(SNAPSHOT, "sec")
    assert chosen == reports / "matching_run" / "metrics.json"
    assert "portfolio_challenge_regression_v1" in paths  # still selectable with mismatch notice


def test_fallback_prefers_strict_then_date_not_directory_name(tmp_path, monkeypatch):
    reports = tmp_path / "reports"
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    write_report(reports / "z_legacy", scoring=None, created="2027-01-01")
    write_report(reports / "z_old", created="2026-12-01")
    write_report(reports / "a_new", created="2026-12-27")
    chosen, _, _, _ = _discover_reports(SNAPSHOT, "sec")
    assert chosen == reports / "a_new" / "metrics.json"


def test_synthetic_fixture_requires_matching_provenance(tmp_path, monkeypatch):
    reports = tmp_path / "reports"
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    reports.mkdir()
    (reports / "fixture_metrics.json").write_text('{"agentic":{"n":30}}', encoding="utf-8")
    config = reports / "fixture_run_config.json"
    config.write_text('{"snapshot":"demo","dataset_kind":"synthetic"}', encoding="utf-8")
    assert _discover_reports("demo", "synthetic")[0] == reports / "fixture_metrics.json"
    config.write_text('{"snapshot":"demo","dataset_kind":"sec"}', encoding="utf-8")
    assert _discover_reports("demo", "synthetic")[0] is None


def test_routing_only_report_cannot_be_default(tmp_path, monkeypatch):
    reports = tmp_path / "reports"
    monkeypatch.setenv("FINSIGHT_REPORTS_DIR", str(reports))
    run = reports / "portfolio_challenge_regression_v1"
    write_report(run)
    cfg_path = run / "run_config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg["evaluation_type"] = "routing_only"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    chosen, history, routing, paths = _discover_reports(SNAPSHOT, "sec")
    assert chosen is None and not history and not paths
    assert len(routing) == 1
