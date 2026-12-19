"""Single-agent prototype: loop, tools (requirement parsing + document search), state, planning."""
from pathlib import Path

from .agent import Agent, AgentState
from .knowledge import load_chunks
from .llm import OllamaClient, ScriptedClient
from .retriever import HybridRetriever
from .tools import LLMRequirementParser, RuleBasedParser, ToolRegistry, build_default_tools
from .workflow import run_workflow

DEFAULT_KB = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"


def build_agent(llm=None, *, kb_dir=DEFAULT_KB, retrieval="hybrid", parser="llm", **agent_kw):
    """One-call setup used by the examples.
    retrieval: lexical (no models needed) | semantic | hybrid (falls back to lexical if embeddings fail)
    parser:    llm (validated, with rule-based fallback) | rule (deterministic)"""
    llm = llm or OllamaClient()
    chunks = load_chunks(kb_dir)
    retriever = HybridRetriever(chunks, llm, mode=retrieval)
    p = LLMRequirementParser(llm) if parser == "llm" else RuleBasedParser()
    return Agent(llm, build_default_tools(retriever, p, kb_dir), **agent_kw), retriever, p


__all__ = ["Agent", "AgentState", "HybridRetriever", "OllamaClient", "ScriptedClient", "ToolRegistry",
           "LLMRequirementParser", "RuleBasedParser", "build_default_tools", "build_agent",
           "load_chunks", "run_workflow", "DEFAULT_KB"]
