import json
from multiagent import scenario as sc
from multiagent.common.mock_server import ToolCall
from multiagent.crew import make_llm, run_crewai


def run(server, retriever, script, **kw):
    server.script(*script)
    return run_crewai(sc.SAMPLE_REQUEST, retriever=retriever, llm=make_llm("mock", server.url), **kw)


def test_revision_loop_end_to_end(server, retriever):
    r = run(server, retriever, sc.crewai_script())
    assert r.status == "approved" and r.revisions == 1 and not server.queue
    assert r.llm_calls == 11 == len(server.requests)            # accounting matches the wire
    assert [e.seq for e in r.events] == [1, 2, 3, 4, 5]
    assert r.events[2].artifact == "ReviewReport (revise)" and "verdict=revise" in r.events[2].summary


def test_wire_format_is_openai_compatible_with_native_tools(server, retriever):
    run(server, retriever, sc.crewai_script())
    path, body = server.requests[1]                              # researcher's first call
    assert path == "/v1/chat/completions" and body["model"] == "mock"
    assert {t["function"]["name"] for t in body["tools"]} == {"search_documents", "calculate"}


def test_context_handoff_analyst_output_reaches_researcher(server, retriever):
    run(server, retriever, sc.crewai_script())
    researcher_prompt = json.dumps(server.requests[1][1]["messages"])
    assert "Order-sync integration with Zentrix Cloud" in researcher_prompt       # injected via Task(context=...)
    reviewer_prompt = json.dumps(server.requests[6][1]["messages"])
    assert "Order-sync integration" in reviewer_prompt and "Choose Pro in the eu-west region" in reviewer_prompt


def test_reviewer_agent_has_lookup_tool_researcher_does_not(server, retriever):
    run(server, retriever, sc.crewai_script())
    assert {t["function"]["name"] for t in server.requests[6][1]["tools"]} == {"lookup_source"}


def test_revision_round_skips_analyst_and_carries_feedback(server, retriever):
    run(server, retriever, sc.crewai_script())
    round2 = json.dumps(server.requests[7][1]["messages"])      # first call of round 2 = researcher
    assert "REVISION" in round2 and "R3" in round2 and "Order-sync integration" in round2
    assert sum('"Requirement Analyst"' in json.dumps(b["messages"]) and "Analyse the user" in json.dumps(b["messages"])
               for _, b in server.requests[7:]) == 0


def test_guardrail_forces_retry_on_unretrieved_citation(server, retriever):
    bad = sc.NOTES_V1.model_copy(deep=True)
    bad.findings[0].sources = ["99_fake.md#nothing"]
    script = sc.crewai_script()
    script.insert(5, bad.model_dump_json())                     # bad notes before the good ones
    r = run(server, retriever, script)
    assert r.status == "approved" and r.llm_calls == 12
    assert "never retrieved" in json.dumps(server.requests[6][1]["messages"])


def test_max_revisions_zero_ends_in_human_review(server, retriever):
    r = run(server, retriever, sc.crewai_script()[:7], max_revisions=0)
    assert r.status == "needs_human_review" and r.review.verdict == "revise"


def test_tool_results_are_real(server, retriever):
    run(server, retriever, sc.crewai_script())
    calc_result = [m for _, b in server.requests for m in b["messages"] if m.get("role") == "tool"
                   and m.get("content") == "109.0"]
    assert calc_result, "the calculate tool should have returned 109.0"
