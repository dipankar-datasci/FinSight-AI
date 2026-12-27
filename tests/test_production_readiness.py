"""Readiness and immutable-snapshot regression tests (offline, CPU-only)."""
import json
import shutil

import pytest
from fastapi.testclient import TestClient

from finsight.agent import Engine
from finsight.api import create_app
from finsight.schemas import Query


def client_for(path, tmp_path, **kwargs):
    return TestClient(create_app(snapshot=path.name, home=path.parent, backend="rules",
                                  reranker="lexical", app_db=tmp_path / "test.sqlite", **kwargs))


def copy_snapshot(snapshot, tmp_path):
    target = tmp_path / "demo"
    shutil.copytree(snapshot, target)
    return target


def authenticate(client):
    res = client.post("/api/v1/auth/register", json={
        "email": "readiness@example.com", "display_name": "Test", "password": "Password123!",
    })
    assert res.status_code == 200, res.text
    client.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})


def query(client):
    return client.post("/api/v1/query", json={
        "question": "What was revenue for ALP in FY2024?",
        "tickers": ["ALP"], "fiscal_years": [2024], "mode": "agentic",
    })


def test_liveness_independent_of_snapshot_readiness(tmp_path):
    client = client_for(tmp_path / "missing", tmp_path)
    assert client.get("/live").status_code == 200
    res = client.get("/health")
    assert res.status_code == 503
    assert res.json()["status"] == "setup_required"
    assert "manifest.json" in res.json()["missing_artifacts"]
    assert res.json()["engine_loaded"] is False


def test_valid_snapshot_readiness_does_not_initialize_engine(snapshot, tmp_path):
    client = client_for(snapshot, tmp_path)
    res = client.get("/health")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ok"
    assert body["artifacts_present"] and body["metadata_valid"]
    assert body["dataset_kind"] == "synthetic"
    assert body["risk_rules_available"]
    assert body["engine_loaded"] is False


@pytest.mark.parametrize("artifact", ["chunks.jsonl", "facts.sqlite", "vectors.npy"])
def test_empty_required_artifact_is_not_ready(snapshot, tmp_path, artifact):
    path = copy_snapshot(snapshot, tmp_path)
    (path / artifact).write_bytes(b"")
    res = client_for(path, tmp_path).get("/health")
    assert res.status_code == 503
    assert artifact in res.json()["missing_artifacts"]


@pytest.mark.parametrize("artifact", ["manifest.json", "index.json"])
def test_invalid_metadata_is_not_ready(snapshot, tmp_path, artifact):
    path = copy_snapshot(snapshot, tmp_path)
    (path / artifact).write_text('{"broken": true}', encoding="utf-8")
    res = client_for(path, tmp_path).get("/health")
    assert res.status_code == 503
    assert res.json()["metadata_valid"] is False
    assert res.json()["issues"]


def test_missing_risk_rule_file_is_not_ready(snapshot, tmp_path, monkeypatch):
    import finsight.screening as screening
    monkeypatch.setattr(screening, "DEFAULT_RULES_PATH", tmp_path / "missing.json")
    res = client_for(snapshot, tmp_path).get("/health")
    assert res.status_code == 503
    assert not res.json()["risk_rules_available"]


def test_missing_ml_dependencies_are_not_ready(snapshot, tmp_path, monkeypatch):
    path = copy_snapshot(snapshot, tmp_path)
    meta_path = path / "index.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["embedding"] = "bge"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    monkeypatch.setattr("finsight.api.find_spec", lambda name: None)
    res = client_for(path, tmp_path).get("/health")
    assert res.status_code == 503
    assert res.json()["missing_runtime_dependencies"] == ["sentence_transformers", "torch"]
    assert res.json()["engine_loaded"] is False


def test_default_api_queries_do_not_write_snapshot_logs(snapshot, tmp_path, monkeypatch):
    path = copy_snapshot(snapshot, tmp_path)
    monkeypatch.delenv("FINSIGHT_TRACE_DIR", raising=False)
    client = client_for(path, tmp_path)
    authenticate(client)
    res = query(client)
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "answered"
    assert res.json()["trace"]
    assert not (path / "logs").exists()
    assert client.get("/health").json()["engine_loaded"] is True


def test_opt_in_external_trace_is_written(snapshot, tmp_path, monkeypatch):
    path = copy_snapshot(snapshot, tmp_path)
    trace = tmp_path / "private_traces"
    monkeypatch.setenv("FINSIGHT_TRACE_DIR", str(trace))
    client = client_for(path, tmp_path)
    authenticate(client)
    res = query(client)
    assert res.status_code == 200, res.text
    records = (trace / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(records) == 1
    assert json.loads(records[0])["request_id"] == res.json()["request_id"]
    assert not (path / "logs").exists()


def test_optional_trace_failure_does_not_fail_answer(snapshot, tmp_path, caplog):
    blocked = tmp_path / "not_a_directory"
    blocked.write_text("cannot write under a file", encoding="utf-8")
    e = Engine(snapshot, backend="rules", reranker="lexical", trace_dir=blocked)
    result = e.query(Query(question="What was revenue for ALP in FY2024?",
                           tickers=["ALP"], fiscal_years=[2024]))
    assert result["status"] == "answered"
    assert result["trace"]
    assert "Optional trace write failed" in caplog.text
