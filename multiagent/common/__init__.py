from .checks import enforce_review, programmatic_checks
from .knowledge import load_chunks
from .llm import DEFAULT_MODEL, OllamaClient, StructuredOutputError, structured
from .report import build_report
from .retriever import HybridRetriever
from .schemas import (Finding, Recommendation, Requirement, ResearchNotes, ReviewIssue, ReviewReport,
                      SearchPlan, Specification)
from .tools import RunContext, safe_calculate
from .types import HandoffEvent, RunResult
from pathlib import Path

DEFAULT_KB = Path(__file__).resolve().parents[2] / "data" / "knowledge_base"


def build_retriever(llm=None, mode: str = "lexical", kb_dir=DEFAULT_KB) -> HybridRetriever:
    """lexical needs no embedding model. hybrid uses embeddings via `llm.embed` and falls back to lexical."""
    return HybridRetriever(load_chunks(kb_dir), llm, mode=mode)
