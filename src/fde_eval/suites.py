"""Reusable validation suites (used by pytest AND the report builder)."""
from __future__ import annotations

import json

from . import DATA_DIR
from .structured import generate_brief, parse_llm_json, validate_brief
from .tools import TOOL_SPECS, ToolBox, route_rule_based

VALID_BRIEF = {
    "summary": "Escalate to a human when confidence is below 0.65.",
    "components": [{"name": "Escalation Policy", "purpose": "Defines handover rules"}],
    "risks": ["Threshold may be too strict"],
    "confidence": 0.8,
    "sources": ["d03"],
}


def _mut(**changes):
    b = json.loads(json.dumps(VALID_BRIEF))
    for k, v in changes.items():
        if v == "__DEL__":
            b.pop(k)
        else:
            b[k] = v
    return b


SCHEMA_CASES = [
    ("valid brief", VALID_BRIEF, True),
    ("missing required field 'confidence'", _mut(confidence="__DEL__"), False),
    ("confidence wrong type (string)", _mut(confidence="high"), False),
    ("confidence out of range (1.5)", _mut(confidence=1.5), False),
    ("empty components", _mut(components=[]), False),
    ("component missing 'purpose'", _mut(components=[{"name": "x"}]), False),
    ("bad source id format", _mut(sources=["doc-3"]), False),
    ("unexpected extra field", {**VALID_BRIEF, "notes": "hi"}, False),
    ("summary too short", _mut(summary="short"), False),
    ("risks wrong type", _mut(risks="none"), False),
    ("not an object", ["a", "b"], False),
]


def run_schema_suite() -> list[dict]:
    out = []
    for name, obj, expect_valid in SCHEMA_CASES:
        errs = validate_brief(obj)
        out.append({"case": name, "expected_valid": expect_valid, "valid": not errs, "errors": errs[:2],
                    "passed": (not errs) == expect_valid})
    # parser robustness cases (LLMs often wrap JSON in markdown / prose)
    raw_valid = json.dumps(VALID_BRIEF)
    for name, raw in [("parse: markdown fenced JSON", f"```json\n{raw_valid}\n```"),
                      ("parse: JSON with leading/trailing prose", f"Here you go:\n{raw_valid}\nHope that helps!")]:
        try:
            ok = not validate_brief(parse_llm_json(raw))
        except Exception as e:  # noqa: BLE001
            ok = False
        out.append({"case": name, "expected_valid": True, "valid": ok, "errors": [], "passed": ok})
    try:
        parse_llm_json("totally not json")
        passed = False
    except Exception:  # noqa: BLE001
        passed = True
    out.append({"case": "parse: garbage raises", "expected_valid": False, "valid": False, "errors": [], "passed": passed})
    return out


def run_tool_suite(pipeline, router=route_rule_based) -> list[dict]:
    cases = json.loads((DATA_DIR / "tool_cases.json").read_text())
    toolbox = ToolBox(pipeline)
    rows = []
    for c in cases:
        d = router(c["query"])
        sel_ok = d["tool"] == c["expected_tool"]
        args_ok = all(d["args"].get(k) == v for k, v in c["expected_args"].items())
        arg_errors = []
        result_ok = True
        if d["tool"] is not None:
            from .schema_utils import validate
            arg_errors = validate(d["args"], TOOL_SPECS[d["tool"]]["parameters"]) if d["tool"] in TOOL_SPECS else ["unknown tool"]
            res = toolbox.execute(d["tool"], d["args"])
            result_ok = res["ok"] == c["expected_ok"]
            if "expected_result" in c and res["ok"]:
                result_ok = result_ok and abs(res["result"]["usd"] - c["expected_result"]) < 1e-9
            if "expected_error" in c:
                result_ok = result_ok and c["expected_error"] in (res["error"] or "").lower()
        rows.append({"id": c["id"], "query": c["query"], "expected_tool": c["expected_tool"], "got_tool": d["tool"],
                     "selection_ok": sel_ok, "args_ok": args_ok, "args_valid": not arg_errors, "result_ok": result_ok,
                     "passed": sel_ok and args_ok and not arg_errors and result_ok})
    return rows
