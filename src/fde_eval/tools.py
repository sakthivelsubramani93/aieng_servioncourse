"""Agent tools + argument schemas + execution wrapper (Step 6)."""
from __future__ import annotations

import re
from typing import Any

from .kb import Chunk
from .schema_utils import validate

PRICE_PER_1M = {  # (input, output) USD per 1M tokens - approximate, for tests/demo
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
}

TOOL_SPECS: dict[str, dict] = {
    "search_knowledge_base": {
        "description": "Search company policy documents and answer factual questions about them.",
        "parameters": {"type": "object", "required": ["query"], "additionalProperties": False,
                       "properties": {"query": {"type": "string", "minLength": 1},
                                      "top_k": {"type": "integer", "minimum": 1, "maximum": 10}}},
    },
    "calculate_cost": {
        "description": "Estimate LLM API cost in USD for a number of input and output tokens on a given model.",
        "parameters": {"type": "object", "required": ["model", "input_tokens", "output_tokens"], "additionalProperties": False,
                       "properties": {"model": {"type": "string", "minLength": 1},
                                      "input_tokens": {"type": "integer", "minimum": 0},
                                      "output_tokens": {"type": "integer", "minimum": 0}}},
    },
    "get_document": {
        "description": "Fetch the full text of one knowledge-base document by id (format dNN, e.g. d05).",
        "parameters": {"type": "object", "required": ["doc_id"], "additionalProperties": False,
                       "properties": {"doc_id": {"type": "string", "pattern": "^d\\d{2}$"}}},
    },
}


def openai_tool_defs() -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": s["description"], "parameters": s["parameters"]}}
            for n, s in TOOL_SPECS.items()]


class ToolBox:
    """Executes tools. `inject_failure` simulates a crashing backend for error-handling tests."""

    def __init__(self, pipeline, inject_failure: bool = False):
        self.pipeline, self.inject_failure = pipeline, inject_failure
        self.docs = {d["id"]: d for d in pipeline.docs}

    # individual tools -----------------------------------------------------
    def _search(self, query: str, top_k: int = 3) -> dict:
        hits = self.pipeline.retrieve(query, top_k)
        return {"hits": [{"doc_id": c.doc_id, "chunk_id": c.chunk_id, "title": c.title, "text": c.text, "score": c.score} for c in hits]}

    def _cost(self, model: str, input_tokens: int, output_tokens: int) -> dict:
        key = next((k for k in sorted(PRICE_PER_1M, key=len, reverse=True) if model == k), None)
        if key is None:
            raise KeyError(f"unknown model '{model}'")
        i, o = PRICE_PER_1M[key]
        return {"usd": round((input_tokens * i + output_tokens * o) / 1_000_000, 6)}

    def _doc(self, doc_id: str) -> dict:
        if doc_id not in self.docs:
            raise KeyError(f"document '{doc_id}' not found")
        return dict(self.docs[doc_id])

    # public entry ---------------------------------------------------------
    def execute(self, name: str, args: dict) -> dict:
        """Always returns {'ok', 'result', 'error'} - never raises."""
        if name not in TOOL_SPECS:
            return {"ok": False, "result": None, "error": f"unknown_tool: {name}"}
        errs = validate(args, TOOL_SPECS[name]["parameters"])
        if errs:
            return {"ok": False, "result": None, "error": f"invalid_arguments: {'; '.join(errs)}"}
        try:
            if self.inject_failure:
                raise RuntimeError("backend unavailable (injected)")
            fn = {"search_knowledge_base": self._search, "calculate_cost": self._cost, "get_document": self._doc}[name]
            return {"ok": True, "result": fn(**args), "error": None}
        except KeyError as e:
            msg = str(e).strip("'\"")
            return {"ok": False, "result": None, "error": msg}
        except Exception as e:  # noqa: BLE001 - tool boundary
            return {"ok": False, "result": None, "error": f"execution_error: {e}"}


# --------------------------------------------------------------------------
# Routers
# --------------------------------------------------------------------------
def _count(num: str, suffix: str) -> int:
    v = float(num.replace(",", ""))
    mult = {"k": 1_000, "m": 1_000_000}.get(suffix.lower(), 1)
    return int(round(v * mult))


def route_rule_based(query: str) -> dict:
    """Deterministic baseline router -> {'tool': name|None, 'args': {...}}."""
    q = query.strip()
    low = q.lower()
    if re.match(r"^(hi|hello|hey|thanks|thank you)\b", low):
        return {"tool": None, "args": {}}
    doc = re.search(r"\b(d\d{2})\b", low)
    if doc and re.search(r"\b(open|show|get|fetch|read|display)\b", low):
        return {"tool": "get_document", "args": {"doc_id": doc.group(1)}}
    if re.search(r"\b(cost|price|estimate|how much)\b", low) and "token" in low:
        inp = re.search(r"(\d[\d,\.]*)\s*([km]?)\s*(?:input|prompt)", low)
        out = re.search(r"(\d[\d,\.]*)\s*([km]?)\s*(?:output|completion)", low)
        model = re.search(r"(gpt-[\w\.\-]+|gemini-[\w\.\-]+)", low)
        args: dict[str, Any] = {}
        if model:
            args["model"] = model.group(1).rstrip(".-")
        if inp:
            args["input_tokens"] = _count(inp.group(1).rstrip("."), inp.group(2))
        if out:
            args["output_tokens"] = _count(out.group(1).rstrip("."), out.group(2))
        return {"tool": "calculate_cost", "args": args}
    return {"tool": "search_knowledge_base", "args": {"query": q}}


def route_llm(query: str) -> dict:
    """LLM function-calling router (needs API key)."""
    from langchain_core.messages import HumanMessage, SystemMessage

    from .llm import get_chat_model

    llm = get_chat_model().bind_tools(openai_tool_defs())
    resp = llm.invoke([SystemMessage(content="Pick the single best tool for the user's request. "
                                              "If no tool is needed (greetings/chit-chat) answer directly without a tool."),
                       HumanMessage(content=query)])
    calls = getattr(resp, "tool_calls", None) or []
    if not calls:
        return {"tool": None, "args": {}}
    return {"tool": calls[0]["name"], "args": dict(calls[0]["args"])}


def chunks_from_hits(hits: list[dict]) -> list[Chunk]:
    return [Chunk(h["doc_id"], h["chunk_id"], h["title"], h["text"], h["score"]) for h in hits]
