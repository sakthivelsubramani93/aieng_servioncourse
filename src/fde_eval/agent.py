"""Minimal tool-using agent (route -> execute -> answer). Mirrors the Day 18/19 multi-agent flow in a
dependency-free form so the *workflow behaviour* can be regression-tested offline."""
from __future__ import annotations

from .tools import ToolBox, chunks_from_hits, route_rule_based


def run_agent(question: str, pipeline, router=route_rule_based, toolbox: ToolBox | None = None) -> dict:
    toolbox = toolbox or ToolBox(pipeline)
    decision = router(question)
    steps = []
    if decision["tool"] is None:
        return {"question": question, "steps": steps, "answer": "Hello! Ask me about policies, documents or LLM costs.", "ok": True}

    result = toolbox.execute(decision["tool"], decision["args"])
    steps.append({"tool": decision["tool"], "args": decision["args"], "result": result})
    if not result["ok"]:
        return {"question": question, "steps": steps, "answer": f"Sorry, I couldn't complete that: {result['error']}", "ok": False}

    if decision["tool"] == "search_knowledge_base":
        chunks = chunks_from_hits(result["result"]["hits"])
        res = pipeline.answer_with_chunks(question, chunks)
        return {"question": question, "steps": steps, "answer": res.answer, "ok": True, "abstained": res.abstained}
    if decision["tool"] == "calculate_cost":
        return {"question": question, "steps": steps, "answer": f"Estimated cost: ${result['result']['usd']} USD", "ok": True}
    return {"question": question, "steps": steps, "answer": result["result"]["text"], "ok": True}
