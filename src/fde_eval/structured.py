"""Structured LLM output: "solution brief" JSON, schema, tolerant parser, generator (Step 5)."""
from __future__ import annotations

import json
import re

from .generator import ABSTAIN_TEXT
from .kb import Chunk
from .schema_utils import validate
from .text import split_sentences

SOLUTION_BRIEF_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "SolutionBrief",
    "type": "object",
    "required": ["summary", "components", "risks", "confidence", "sources"],
    "additionalProperties": False,
    "properties": {
        "summary": {"type": "string", "minLength": 20},
        "components": {
            "type": "array", "minItems": 1,
            "items": {
                "type": "object", "required": ["name", "purpose"], "additionalProperties": False,
                "properties": {"name": {"type": "string", "minLength": 1}, "purpose": {"type": "string", "minLength": 1}},
            },
        },
        "risks": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "sources": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": "^d\\d{2}$"}},
    },
}


class SchemaError(ValueError):
    def __init__(self, errors: list[str], raw: str = ""):
        super().__init__("; ".join(errors))
        self.errors, self.raw = errors, raw


def parse_llm_json(raw: str) -> dict:
    """Tolerant parse: strips ```json fences and surrounding prose (common LLM habits)."""
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        a, b = text.find("{"), text.rfind("}")
        if a != -1 and b > a:
            return json.loads(text[a : b + 1])
        raise


def validate_brief(obj) -> list[str]:
    return validate(obj, SOLUTION_BRIEF_SCHEMA)


def _offline_brief(question: str, chunks: list[Chunk]) -> dict:
    docs: dict[str, Chunk] = {}
    for c in chunks:
        docs.setdefault(c.doc_id, c)
    first = chunks[0].text if chunks else ABSTAIN_TEXT
    return {
        "summary": " ".join(split_sentences(first)[:2]) or ABSTAIN_TEXT,
        "components": [{"name": c.title, "purpose": split_sentences(c.text)[0]} for c in docs.values()] or
                      [{"name": "none", "purpose": "no documents retrieved"}],
        "risks": ["Answer limited to retrieved documents"],
        "confidence": round(min(0.95, 0.5 + 0.15 * len(docs)), 2),
        "sources": list(docs) or ["d00"],
    }


def generate_brief(question: str, chunks: list[Chunk], mode: str = "offline") -> dict:
    """mode='offline' -> deterministic stub; mode='llm' -> real model with one repair retry."""
    if mode == "offline":
        brief = _offline_brief(question, chunks)
        errs = validate_brief(brief)
        if errs:
            raise SchemaError(errs)
        return brief

    from langchain_core.messages import HumanMessage, SystemMessage

    from .llm import get_chat_model

    llm = get_chat_model()
    ctx = "\n".join(f"[{c.doc_id}] {c.title}: {c.text}" for c in chunks)
    system = ("Return ONLY a JSON object (no markdown) that follows this JSON Schema exactly:\n"
              + json.dumps(SOLUTION_BRIEF_SCHEMA) + "\nUse only the context. 'sources' are doc ids like d03.")
    user = f"Context:\n{ctx}\n\nTask: write a solution brief answering: {question}"
    msgs = [SystemMessage(content=system), HumanMessage(content=user)]
    last_errs: list[str] = []
    raw = ""
    for attempt in range(2):
        resp = llm.invoke(msgs)
        raw = resp.content if isinstance(resp.content, str) else "".join(
            p.get("text", "") if isinstance(p, dict) else str(p) for p in resp.content)
        try:
            obj = parse_llm_json(raw)
            last_errs = validate_brief(obj)
            if not last_errs:
                return obj
        except json.JSONDecodeError as e:
            last_errs = [f"invalid JSON: {e}"]
        msgs += [HumanMessage(content=f"Your previous output was invalid: {last_errs}. Return corrected JSON only.")]
    raise SchemaError(last_errs, raw)
