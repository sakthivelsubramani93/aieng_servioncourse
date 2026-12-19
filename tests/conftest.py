import json
import pytest
from agent_foundations import (Agent, HybridRetriever, RuleBasedParser, ScriptedClient,
                               build_default_tools, load_chunks, DEFAULT_KB)


def act(action, thought="t", **args):
    """Build one scripted model reply."""
    return json.dumps({"thought": thought, "action": action, "args": args})


@pytest.fixture(scope="session")
def retriever():
    return HybridRetriever(load_chunks(DEFAULT_KB), llm=None, mode="lexical")


@pytest.fixture
def tools(retriever):
    return build_default_tools(retriever, RuleBasedParser(), DEFAULT_KB)


@pytest.fixture
def make_agent(tools):
    def _make(responses, **kw):
        llm = ScriptedClient(list(responses))
        kw.setdefault("plan", False)
        return Agent(llm, tools, **kw), llm
    return _make
