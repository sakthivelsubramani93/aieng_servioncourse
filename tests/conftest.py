import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

import pytest

from multiagent.common import OllamaClient, build_retriever
from multiagent.common.mock_server import ScriptedServer


@pytest.fixture(scope="session")
def retriever():
    return build_retriever(mode="lexical")


@pytest.fixture
def server():
    s = ScriptedServer()
    yield s
    s.close()


@pytest.fixture
def client(server):
    return OllamaClient(model="mock", host=server.url)
