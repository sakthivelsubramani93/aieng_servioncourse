"""Step 6 - tool correctness: selection, argument validity, execution results, error handling."""
import pytest

from fde_eval.suites import run_tool_suite
from fde_eval.tools import ToolBox, route_llm, route_rule_based
from helpers import needs_llm

ROWS = None


def _rows(pipeline):
    global ROWS
    if ROWS is None:
        ROWS = run_tool_suite(pipeline)
    return ROWS


@pytest.mark.parametrize("cid", [f"t{i:02d}" for i in range(1, 11)])
def test_tool_case(cid, pipeline):
    row = next(r for r in _rows(pipeline) if r["id"] == cid)
    assert row["selection_ok"], f"wrong tool: expected {row['expected_tool']} got {row['got_tool']}"
    assert row["args_ok"] and row["args_valid"], row
    assert row["result_ok"], row


def test_invalid_arguments_are_rejected_not_executed(pipeline):
    tb = ToolBox(pipeline)
    for name, args in [("calculate_cost", {"model": "gpt-4o", "input_tokens": -5, "output_tokens": 1}),
                       ("calculate_cost", {"model": "gpt-4o", "input_tokens": 5}),
                       ("get_document", {"doc_id": "../etc/passwd"}),
                       ("search_knowledge_base", {"query": ""}),
                       ("search_knowledge_base", {"query": "x", "top_k": 99}),
                       ("get_document", {"doc_id": "d01", "extra": 1})]:
        res = tb.execute(name, args)
        assert res["ok"] is False and res["error"].startswith("invalid_arguments"), (name, args, res)


def test_unknown_tool_is_handled(pipeline):
    assert ToolBox(pipeline).execute("delete_database", {})["error"].startswith("unknown_tool")


def test_backend_failure_returns_error_instead_of_raising(pipeline):
    res = ToolBox(pipeline, inject_failure=True).execute("get_document", {"doc_id": "d01"})
    assert res["ok"] is False and "execution_error" in res["error"]


def test_cost_arithmetic(pipeline):
    r = ToolBox(pipeline).execute("calculate_cost", {"model": "gpt-4o-mini", "input_tokens": 1_000_000, "output_tokens": 1_000_000})
    assert r["result"]["usd"] == 0.75


def test_tool_suite_overall(pipeline):
    rows = _rows(pipeline)
    assert sum(r["passed"] for r in rows) / len(rows) == 1.0


@needs_llm
@pytest.mark.parametrize("cid", ["t01", "t03", "t06", "t08"])
def test_live_llm_router_matches_expected_tool(cid, pipeline):
    import json

    from fde_eval import DATA_DIR
    case = next(c for c in json.loads((DATA_DIR / "tool_cases.json").read_text()) if c["id"] == cid)
    d = route_llm(case["query"])
    assert d["tool"] == case["expected_tool"]
    for k, v in case["expected_args"].items():
        assert d["args"].get(k) == v
