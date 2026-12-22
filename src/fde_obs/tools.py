"""Knowledge-retrieval tool with retries, timeout and *simulated failures* (Step 6).

Every attempt is its own Langfuse span (`kb_search_attempt`); failed attempts are
recorded with level=ERROR automatically because the exception propagates through
`@observe`. The parent span (`knowledge_retrieval_tool`) is marked WARNING when the
tool finally degrades.
"""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout

from .tracing import mark_span, observe

FAIL_MODES = ("none", "tool_error", "timeout", "flaky")

KNOWLEDGE_BASE = [
    {"id": "kb-001", "title": "RAG architecture patterns",
     "text": "Retrieval augmented generation combines a vector store, chunking strategy, embedding model and a reranker. Use hybrid search (BM25 + dense) for enterprise documents and cache frequent queries.",
     "tags": ["rag", "retrieval", "vector", "embedding", "search", "documents"]},
    {"id": "kb-002", "title": "Multi-agent orchestration with LangGraph",
     "text": "LangGraph models workflows as stateful graphs. Use typed state, reducers for shared fields, conditional edges for routing and checkpointing for resumability.",
     "tags": ["langgraph", "agents", "orchestration", "workflow", "state", "graph"]},
    {"id": "kb-003", "title": "LLM observability essentials",
     "text": "Trace every request end to end. Capture prompts, responses, latency, token usage and cost per span. Alert on error rate, p95 latency and cost per request.",
     "tags": ["observability", "tracing", "monitoring", "latency", "cost", "langfuse"]},
    {"id": "kb-004", "title": "Security and data privacy for AI apps",
     "text": "Mask PII before sending to the model, enforce role-based access on retrieved documents, keep audit logs and store secrets in a vault. Consider private deployment for regulated data.",
     "tags": ["security", "privacy", "pii", "compliance", "access", "audit"]},
    {"id": "kb-005", "title": "Evaluating LLM applications",
     "text": "Combine offline golden datasets with online feedback. Use LLM-as-judge for groundedness and relevance, and track regressions per prompt version.",
     "tags": ["evaluation", "quality", "testing", "feedback", "judge", "prompt"]},
    {"id": "kb-006", "title": "Cost and latency optimisation",
     "text": "Route simple tasks to small models, cache repeated prompts, trim context, stream responses and run independent steps in parallel. Set max_tokens and timeouts on every call.",
     "tags": ["cost", "latency", "optimization", "caching", "models", "performance"]},
    {"id": "kb-007", "title": "Production deployment checklist",
     "text": "Containerise the service, add health checks, rate limits, retries with exponential backoff and circuit breakers. Version prompts and roll out gradually with feature flags.",
     "tags": ["deployment", "production", "reliability", "retries", "scaling", "api"]},
    {"id": "kb-008", "title": "Customer support automation use case",
     "text": "Support copilots classify intent, retrieve policy documents, draft replies and escalate low-confidence cases to humans. Measure deflection rate and resolution time.",
     "tags": ["support", "customer", "chatbot", "automation", "escalation", "helpdesk"]},
]

_STOP = {"the", "a", "an", "and", "or", "to", "of", "for", "in", "on", "with", "is", "are", "we", "our", "that", "this", "it", "be", "as", "by"}


class ToolExecutionError(RuntimeError):
    """Simulated or real tool failure."""


class ToolTimeoutError(TimeoutError):
    """Tool exceeded its time budget."""


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP and len(t) > 2}


def _raw_search(query: str, attempt: int, fail_mode: str, timeout_s: float, top_k: int = 3) -> list[dict]:
    if fail_mode == "tool_error":
        raise ToolExecutionError("Vector store connection refused (simulated)")
    if fail_mode == "flaky" and attempt == 1:
        raise ToolExecutionError("Transient 503 from vector store (simulated)")
    if fail_mode == "timeout":
        time.sleep(timeout_s + 0.3)  # outlive the caller's budget

    q = _tokens(query)
    scored = []
    for doc in KNOWLEDGE_BASE:
        score = len(q & _tokens(doc["text"])) + 2 * len(q & set(doc["tags"])) + len(q & _tokens(doc["title"]))
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [{**d, "score": s} for s, d in scored[:top_k]]


@observe(name="kb_search_attempt")
def _attempt(query: str, attempt: int, fail_mode: str, timeout_s: float) -> list[dict]:
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_raw_search, query, attempt, fail_mode, timeout_s)
    try:
        return future.result(timeout=timeout_s)
    except FuturesTimeout as exc:
        raise ToolTimeoutError(f"knowledge base search exceeded {timeout_s}s") from exc
    finally:
        pool.shutdown(wait=False)


@observe(name="knowledge_retrieval_tool")
def retrieve_with_retry(
    query: str,
    fail_mode: str = "none",
    max_retries: int = 2,
    timeout_s: float = 2.0,
    backoff_s: float = 0.5,
) -> dict:
    """Retrieve docs with retry + graceful degradation. Never raises."""
    if fail_mode not in FAIL_MODES:
        fail_mode = "none"
    started = time.perf_counter()
    last_error = None
    attempts = max_retries + 1
    for attempt in range(1, attempts + 1):
        try:
            docs = _attempt(query, attempt, fail_mode, timeout_s)
            return {
                "status": "ok",
                "docs": docs,
                "attempts": attempt,
                "error": None,
                "latency_s": round(time.perf_counter() - started, 3),
            }
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < attempts:
                time.sleep(backoff_s * attempt)  # linear backoff

    mark_span("WARNING", f"retrieval degraded after {attempts} attempts: {last_error}", fail_mode=fail_mode)
    return {
        "status": "degraded",
        "docs": [],
        "attempts": attempts,
        "error": last_error,
        "latency_s": round(time.perf_counter() - started, 3),
    }
