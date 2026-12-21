import json
from multiagent import scenario as sc
from multiagent.graph import graph_mermaid, run_langgraph


def run(server, client, retriever, script, **kw):
    server.script(*script)
    return run_langgraph(sc.SAMPLE_REQUEST, retriever=retriever, client=client, **kw)


def test_revision_loop_end_to_end(server, client, retriever):
    r = run(server, client, retriever, sc.langgraph_script())
    assert r.status == "approved" and r.revisions == 1 and r.llm_calls == 7 and not server.queue
    assert [(e.from_role, e.to_role) for e in r.events] == [
        ("Requirement Analyst", "Technical Researcher"), ("Technical Researcher", "Solution Reviewer"),
        ("Solution Reviewer", "Technical Researcher"), ("Technical Researcher", "Solution Reviewer"),
        ("Solution Reviewer", "Final report")]
    assert [e.seq for e in r.events] == [1, 2, 3, 4, 5]
    assert len(r.notes.recommendations) == 3 and "## Handoff trace" in r.report_md


def test_automatic_check_overrides_llm_approval(server, client, retriever):
    r = run(server, client, retriever, sc.langgraph_script())
    first_review_event = r.events[2]
    assert first_review_event.artifact == "ReviewReport (revise)" and "verdict=revise" in first_review_event.summary


def test_feedback_reaches_researcher_on_revision(server, client, retriever):
    run(server, client, retriever, sc.langgraph_script())
    round2_plan_prompt = json.dumps(server.requests[4][1]["messages"])
    assert "REVISION" in round2_plan_prompt and "R3" in round2_plan_prompt and "automatic check" in round2_plan_prompt


def test_handoff_via_state_spec_visible_to_researcher_and_reviewer(server, client, retriever):
    run(server, client, retriever, sc.langgraph_script())
    for idx in (1, 3):                           # researcher plan, reviewer
        assert "Order-sync integration with Zentrix Cloud" in json.dumps(server.requests[idx][1]["messages"])


def test_reviewer_receives_cited_evidence(server, client, retriever):
    run(server, client, retriever, sc.langgraph_script())
    reviewer_prompt = json.dumps(server.requests[3][1]["messages"])
    assert "Cited source passages" in reviewer_prompt and "$0.08 per 1,000" in reviewer_prompt


def test_max_revisions_zero_ends_in_human_review(server, client, retriever):
    r = run(server, client, retriever, sc.langgraph_script()[:4], max_revisions=0)
    assert r.status == "needs_human_review" and r.revisions == 0 and r.review.verdict == "revise"
    assert r.events[-1].to_role == "Final report"


def test_hallucinated_citation_is_retried_inside_the_node(server, client, retriever):
    bad = sc.NOTES_V1.model_copy(deep=True)
    bad.findings[0].sources = ["99_fake.md#nothing"]
    script = sc.langgraph_script()
    script.insert(2, bad.model_dump_json())                     # bad notes before the good ones
    r = run(server, client, retriever, script)
    assert r.llm_calls == 8 and r.status == "approved"
    assert "never retrieved" in json.dumps(server.requests[3][1]["messages"])


def test_wire_format_is_ollama_native_with_schema(server, client, retriever):
    run(server, client, retriever, sc.langgraph_script())
    path, body = server.requests[0]
    assert path == "/api/chat" and body["format"]["title"] == "Specification" and body["options"]["temperature"] == 0


def test_graph_has_the_review_loop():
    mm = graph_mermaid()
    assert "reviewer -.-> researcher" in mm and "analyst --> researcher" in mm and "finalize --> __end__" in mm
