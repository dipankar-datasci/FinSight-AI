import pytest
from finsight.demo import init_demo
from finsight.retrieval import build_index
from finsight.agent import Engine
@pytest.fixture(scope="module")
def snapshot(tmp_path_factory):
    p=tmp_path_factory.mktemp("finsight")/"demo"
    init_demo(p);build_index(p)
    return p
@pytest.fixture(scope="module")
def engine(snapshot):
    return Engine(snapshot,backend="rules",reranker="lexical",query_router="legacy")
