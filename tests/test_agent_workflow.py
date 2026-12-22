"""Step 3 - end-to-end agent workflow behaviour (route -> tool -> answer)."""
from fde_eval.agent import run_agent
from fde_eval.tools import ToolBox


def test_policy_question_uses_search_and_answers(pipeline):
    out = run_agent("How many days after purchase can a customer request a refund on an annual plan?", pipeline)
    assert [s["tool"] for s in out["steps"]] == ["search_knowledge_base"]
    assert out["ok"] and "14" in out["answer"]


def test_cost_question_uses_calculator(pipeline):
    out = run_agent("Estimate the cost of 120000 input tokens and 30000 output tokens on gpt-4o-mini.", pipeline)
    assert out["steps"][0]["tool"] == "calculate_cost" and "0.036" in out["answer"]


def test_document_lookup(pipeline):
    out = run_agent("Show me document d05.", pipeline)
    assert out["steps"][0]["tool"] == "get_document" and "ap-south-1" in out["answer"]


def test_missing_document_fails_gracefully(pipeline):
    out = run_agent("Open document d99 please.", pipeline)
    assert out["ok"] is False and "not found" in out["answer"]


def test_chitchat_calls_no_tools(pipeline):
    out = run_agent("Hello!", pipeline)
    assert out["steps"] == [] and out["ok"]


def test_out_of_scope_question_abstains(pipeline):
    out = run_agent("What is the CEO's annual salary at Nimbus Telecom?", pipeline)
    assert out.get("abstained") is True


def test_tool_outage_is_reported_not_crashed(pipeline):
    out = run_agent("Show me document d05.", pipeline, toolbox=ToolBox(pipeline, inject_failure=True))
    assert out["ok"] is False and "execution_error" in out["answer"]
