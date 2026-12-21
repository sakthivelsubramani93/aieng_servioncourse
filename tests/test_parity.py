"""The point of the project: the SAME workflow, two frameworks, same observable behaviour."""
from multiagent import scenario as sc
from multiagent.crew import make_llm, run_crewai
from multiagent.common import OllamaClient
from multiagent.graph import run_langgraph


def both(server, retriever):
    server.script(*sc.crewai_script())
    a = run_crewai(sc.SAMPLE_REQUEST, retriever=retriever, llm=make_llm("mock", server.url))
    server.script(*sc.langgraph_script())
    b = run_langgraph(sc.SAMPLE_REQUEST, retriever=retriever, client=OllamaClient(model="mock", host=server.url))
    return a, b


def test_same_handoffs_same_outputs_same_status(server, retriever):
    a, b = both(server, retriever)
    key = lambda r: [(e.from_role, e.to_role, e.artifact) for e in r.events]
    assert key(a) == key(b) and a.status == b.status == "approved" and a.revisions == b.revisions == 1
    assert a.notes == b.notes and a.review == b.review and a.spec == b.spec


def test_reports_have_identical_structure(server, retriever):
    a, b = both(server, retriever)
    headings = lambda md: [l for l in md.splitlines() if l.startswith("## ")]
    assert headings(a.report_md) == headings(b.report_md)


def test_langgraph_needs_fewer_llm_calls_in_this_scenario(server, retriever):
    """Structural, not a quality claim: CrewAI's agent loop spends one call per tool call; the graph node plans once."""
    a, b = both(server, retriever)
    assert (a.llm_calls, b.llm_calls) == (11, 7)
