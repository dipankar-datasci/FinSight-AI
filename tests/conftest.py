"""Deterministic test settings, independent of local deployment configuration."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


def pytest_configure(config):
    """Set test-only defaults before importing API tests during collection."""

    env = pytest.MonkeyPatch()
    temp = TemporaryDirectory(prefix="finsight-pytest-")

    config.add_cleanup(temp.cleanup)
    config.add_cleanup(env.undo)

    defaults = {
        "FINSIGHT_ALLOW_REGISTRATION": "1",
        "FINSIGHT_ALLOW_GUEST": "0",
        "FINSIGHT_COOKIE_SECURE": "0",
        "FINSIGHT_CORS_ORIGINS": (
            "http://localhost:5173,http://127.0.0.1:5173"
        ),
        "FINSIGHT_DEMO_EMAIL": "",
        "FINSIGHT_DEMO_PASSWORD": "",
        "FINSIGHT_TRACE_DIR": "",
        "FINSIGHT_APP_DB": str(
            Path(temp.name) / "collection.sqlite"
        ),
    }

    for key, value in defaults.items():
        env.setenv(key, value)


@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    from finsight.demo import init_demo
    from finsight.retrieval import build_index

    p = tmp_path_factory.mktemp("finsight") / "demo"

    init_demo(p)
    build_index(p)

    return p


@pytest.fixture(scope="module")
def engine(snapshot):
    from finsight.agent import Engine

    return Engine(
        snapshot,
        backend="rules",
        reranker="lexical",
        query_router="legacy",
    )