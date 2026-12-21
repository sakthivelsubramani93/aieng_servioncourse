"""Tools shared by both frameworks: document search, source lookup, calculator."""
from __future__ import annotations

import ast
import operator as op
from dataclasses import dataclass, field

from .knowledge import Chunk
from .retriever import HybridRetriever

_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Mod: op.mod}


def safe_calculate(expression: str) -> str:
    """Arithmetic only (+ - * / %), parsed with ast. No eval, no names, no powers."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        raise ValueError("unsupported expression")
    try:
        value = ev(ast.parse(expression.replace(",", "").replace("$", "").strip(), mode="eval"))
    except ZeroDivisionError:
        return "ERROR: division by zero"
    except Exception:
        return "ERROR: only basic arithmetic (+ - * / %) with numbers is supported"
    return str(round(value, 4) if isinstance(value, float) else value)


def search_passages(retriever: HybridRetriever, query: str, k: int = 3) -> list[Chunk]:
    """Relevant chunks only (relevance-filtered)."""
    return [h.chunk for h in retriever.search(query, k=k) if h.is_relevant()]


def format_passages(chunks: list[Chunk]) -> str:
    if not chunks:
        return "No relevant documents found for this query."
    return "\n\n".join(f"[{c.cite}] (updated {c.updated})\n{c.text}" for c in chunks)


@dataclass
class RunContext:
    """Shared run state for the CrewAI path (tools cannot return state, so they write here).
    In LangGraph the same information lives in the graph state instead."""
    retriever: HybridRetriever
    chunks_by_cite: dict = field(default_factory=dict)
    retrieved: set = field(default_factory=set)

    def __post_init__(self):
        self.chunks_by_cite = {c.cite: c for c in self.retriever.chunks}

    def search(self, query: str, k: int = 3) -> str:
        found = search_passages(self.retriever, str(query), k)
        self.retrieved.update(c.cite for c in found)
        return format_passages(found)

    def lookup(self, cite: str) -> str:
        cite = str(cite).strip().strip("[]")
        c = self.chunks_by_cite.get(cite)
        if c is None:
            return f"ERROR: unknown source '{cite}'."
        self.retrieved.add(cite)
        return f"[{c.cite}] (updated {c.updated})\n{c.text}"
