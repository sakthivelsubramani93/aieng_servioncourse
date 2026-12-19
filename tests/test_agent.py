import json
from conftest import act

CITE = "03_rate_limits.md#limits-per-plan"


def final(answer, *sources):
    return act("final_answer", answer=answer, sources=list(sources))


def test_full_loop_parse_search_calculate_final(make_agent):
    agent, llm = make_agent([
        act("parse_requirements", text="50,000 calls per day, EU data, $150 budget"),
        act("search_documents", query="Pro plan rate limit"),
        act("calculate", expression="29 + 80"),
        final(f"Pro fits. Cost is $109. [{CITE}]", CITE),
    ])
    s = agent.run("50,000 calls per day, EU data, $150 budget. Which plan?")
    assert s.status == "finished" and s.llm_calls == 4
    assert dict(s.tools_used) == {"parse_requirements": 1, "search_documents": 1, "calculate": 1}
    assert CITE in s.sources and not s.warnings
    assert llm.calls[-1]["messages"][-1]["content"] == "Observation from calculate:\n109"   # 29 + 80


def test_agent_can_answer_without_tools(make_agent):
    agent, _ = make_agent([final("Hello! Ask me about Zentrix Cloud.")])
    s = agent.run("hi")
    assert s.status == "finished" and sum(s.tools_used.values()) == 0


def test_invalid_json_is_repaired(make_agent):
    agent, llm = make_agent(["this is not json", act("search_documents", query="authentication bearer"),
                             final("Use a Bearer token. [01_getting_started.md#api-keys-and-authentication]",
                                   "01_getting_started.md#api-keys-and-authentication")])
    s = agent.run("How do I authenticate?")
    assert s.status == "finished" and s.llm_calls == 3
    assert "Invalid reply" in json.dumps(llm.calls[1]["messages"])


def test_unknown_action_gets_feedback(make_agent):
    agent, llm = make_agent([act("delete_database"), final("ok")])
    s = agent.run("x")
    assert s.status == "finished" and "Unknown action 'delete_database'" in json.dumps(llm.calls[1]["messages"])


def test_repeated_call_is_blocked(make_agent):
    q = act("search_documents", query="rate limit")
    agent, _ = make_agent([q, q, final("done")])
    s = agent.run("x")
    assert s.tools_used["search_documents"] == 1                # second identical call not executed
    assert s.steps[1].ok is False and "already made this exact call" in s.steps[1].observation


def test_tool_error_becomes_observation(make_agent):
    agent, _ = make_agent([act("calculate", expression="2 ** 10"), act("calculate", expression="2 * 10"), final("20")])
    s = agent.run("x")
    assert s.status == "finished" and s.steps[0].ok is False and s.steps[1].observation == "20"


def test_hallucinated_citation_rejected_then_fixed(make_agent):
    agent, llm = make_agent([
        act("search_documents", query="refund policy monthly"),
        final("14 days. [99_fake.md#nothing]", "99_fake.md#nothing"),
        final("14 days.", "05_refunds_billing.md#refund-policy"),
    ])
    s = agent.run("refund?")
    assert s.status == "finished" and s.steps[1].ok is False and "REJECTED" in s.steps[1].observation
    assert s.sources == ["05_refunds_billing.md#refund-policy"] and not s.warnings


def test_hallucinated_citation_stripped_after_second_attempt(make_agent):
    bad = final("x [99_fake.md#nothing]", "99_fake.md#nothing")
    agent, _ = make_agent([bad, bad])
    s = agent.run("q")
    assert s.status == "finished" and s.sources == [] and s.warnings


def test_read_document_allows_file_level_citations(make_agent):
    agent, _ = make_agent([act("read_document", name="04_changelog.md"),
                           final("Raised to 1,200.", "04_changelog.md#2026-09-15-rate-limit-and-webhook-updates")])
    s = agent.run("q")
    assert s.status == "finished" and not s.warnings


def test_max_steps_forces_final_answer(make_agent):
    agent, llm = make_agent([act("search_documents", query="a b"), act("search_documents", query="c d"),
                             final("best effort")], max_steps=3)
    s = agent.run("q")
    assert s.status == "finished" and s.answer == "best effort"
    last_schema = llm.calls[-1]["schema"]
    assert last_schema["properties"]["action"]["enum"] == ["final_answer"]


def test_model_ignoring_forced_final_ends_in_error(make_agent):
    # On the forced last step the schema only allows final_answer; a model that keeps picking tools
    # exhausts its repair attempts (1 call + 2 repairs) and the run ends with status "error".
    agent, _ = make_agent([act("search_documents", query="a b"), act("search_documents", query="c d"),
                           act("calculate", expression="1+1"), act("calculate", expression="2+2"),
                           act("calculate", expression="3+3")], max_steps=3)
    s = agent.run("q")
    assert s.status == "error" and s.warnings


def test_plan_is_injected_into_system_prompt(make_agent):
    plan = json.dumps({"steps": ["Parse the requirements", "Search the docs", "Answer"]})
    agent, llm = make_agent([plan, final("ok")], plan=True)
    s = agent.run("q")
    assert s.plan == ["Parse the requirements", "Search the docs", "Answer"]
    assert "Initial plan" in llm.calls[1]["messages"][0]["content"]


def test_bad_plan_is_non_fatal(make_agent):
    agent, _ = make_agent(["garbage", final("ok")], plan=True)
    s = agent.run("q")
    assert s.status == "finished" and s.plan == [] and any("Planning skipped" in w for w in s.warnings)


def test_state_carries_across_turns(make_agent):
    agent, llm = make_agent([final("You should use Pro."), final("Pro gets email support.")])
    agent.run("Which plan?")
    agent.run("What support do I get on that plan?")
    prompt = llm.calls[1]["messages"][0]["content"]
    assert "Which plan?" in prompt and "You should use Pro." in prompt
    agent.reset()
    assert agent.history == []


def test_action_schema_restricts_actions_and_includes_args(make_agent):
    agent, llm = make_agent([final("ok")])
    agent.run("q")
    props = llm.calls[0]["schema"]["properties"]
    assert set(props["action"]["enum"]) == {"parse_requirements", "search_documents", "read_document",
                                             "calculate", "final_answer"}
    assert {"query", "text", "expression", "answer", "sources"} <= set(props["args"]["properties"])


def test_pretty_trace_and_dict(make_agent):
    agent, _ = make_agent([act("calculate", expression="1+1"), final("2")])
    s = agent.run("1+1?")
    txt = s.pretty()
    assert "STEP 1 [calculate]" in txt and "ANSWER: 2" in txt
    assert json.loads(json.dumps(s.to_dict()))["status"] == "finished"
