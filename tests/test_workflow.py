from agent_foundations import RuleBasedParser, ScriptedClient, run_workflow

Q = "About 50,000 API calls per day, EU data residency, webhooks. Which plan?"


def test_workflow_always_runs_every_step(retriever):
    llm = ScriptedClient(["Pro plan. [02_pricing_plans.md#plan-overview]"])
    r = run_workflow(llm, RuleBasedParser(), retriever, Q)
    assert r.llm_calls == 1 and len(llm.calls) == 1
    assert r.steps[0].startswith("parse_requirements") and r.steps[-1] == "answer"
    assert "Documentation passages" in llm.calls[0]["messages"][1]["content"]


def test_workflow_cannot_skip_steps_even_for_a_simple_question(retriever):
    llm = ScriptedClient(["Use a Bearer token."])
    r = run_workflow(llm, RuleBasedParser(), retriever, "How do I authenticate API requests?")
    assert [s.split()[0] for s in r.steps] == ["parse_requirements", "search", "answer"]
