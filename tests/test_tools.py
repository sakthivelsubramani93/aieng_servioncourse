import json
import pytest
from agent_foundations import LLMRequirementParser, RuleBasedParser, ScriptedClient
from agent_foundations.tools import safe_calculate

Q = ("We're building an integration that will make about 50,000 API calls per day. Our data must stay in "
     "the EU, we need webhooks, and our budget is $150 per month for 1 developer.")


def test_rule_based_parser_extracts_requirements():
    reqs = {r.category: r for r in RuleBasedParser().parse(Q).requirements}
    assert reqs["volume"].value == "50000" and reqs["budget"].value == "150"
    assert reqs["region"].value == "eu-west" and reqs["team"].value == "1" and "feature" in reqs


def test_rule_based_parser_never_returns_empty():
    p = RuleBasedParser().parse("How do I authenticate?")
    assert len(p.requirements) == 1 and p.requirements[0].category == "other"


def test_llm_parser_retries_then_succeeds():
    good = json.dumps({"summary": "s", "requirements": [{"id": "R1", "category": "region", "description": "EU"}]})
    llm = ScriptedClient(["not json", good])
    p = LLMRequirementParser(llm)
    out = p.parse(Q)
    assert out.requirements[0].category == "region" and p.last_source == "llm" and len(llm.calls) == 2


def test_llm_parser_falls_back_to_rules():
    p = LLMRequirementParser(ScriptedClient(["x", "y", "z"]))
    out = p.parse(Q)
    assert p.last_source.startswith("rule-based") and any(r.category == "volume" for r in out.requirements)


def test_calculator():
    assert safe_calculate("29 * 8") == "232"
    assert safe_calculate("(500000*3 - 500000) / 1000 * 0.08") == "80.0"
    assert safe_calculate("$1,500 / 3") == "500.0"
    assert safe_calculate("__import__('os')").startswith("ERROR")
    assert safe_calculate("2 ** 99999").startswith("ERROR")
    assert safe_calculate("1/0").startswith("ERROR")


def test_search_documents_finds_rate_limit_and_changelog(tools):
    out = tools.call("search_documents", {"query": "Pro plan rate limit requests per minute"})
    assert "03_rate_limits.md#limits-per-plan" in out and "04_changelog.md" in out


def test_search_documents_no_match(tools):
    assert "No relevant" in tools.call("search_documents", {"query": "xylophone quantum zebra"})


def test_read_document_and_path_traversal(tools):
    assert "Bearer" in tools.call("read_document", {"name": "01_getting_started.md"})
    assert tools.call("read_document", {"name": "../../etc/passwd"}).startswith("ERROR")


def test_registry_errors_are_text_not_exceptions(tools):
    assert tools.call("nope", {}).startswith("ERROR: unknown tool")
    assert tools.call("calculate", {}).startswith("ERROR: missing required")
    # extra / junk arguments are ignored instead of crashing
    assert tools.call("calculate", {"expression": "1+1", "k": 0, "junk": "x"}) == "2"
