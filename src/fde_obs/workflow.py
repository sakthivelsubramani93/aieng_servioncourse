"""Traced entry point. One call = one Langfuse trace containing every stage as a span."""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime

from .graph import build_graph
from .metrics import summarize
from .tracing import (
    current_trace_id, flush, get_callback_handler, init_langfuse,
    mark_span, observe, score_trace, trace_url, update_trace,
)

logger = logging.getLogger("fde_obs.workflow")

SCENARIOS = {
    "happy": "none",
    "tool_error": "tool_error",
    "timeout": "timeout",
    "flaky": "flaky",
    "llm_error": "llm_error",
}

DEFAULT_REQUIREMENT = (
    "A telecom client wants an AI assistant that answers customer-support questions from "
    "5,000 internal policy PDFs, escalates low-confidence answers to humans, and must keep "
    "PII inside their private cloud."
)

_GRAPH = None


def _graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


@observe(name="fde-day19-multi-agent-workflow")
def run_workflow(
    requirement: str = DEFAULT_REQUIREMENT,
    scenario: str = "happy",
    session_id: str | None = None,
    user_id: str = "fde-learner",
) -> dict:
    """Run the multi-agent graph under a single trace and return a metrics-rich result."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario '{scenario}', choose from {list(SCENARIOS)}")
    session_id = session_id or f"day19-{uuid.uuid4().hex[:8]}"
    tags = ["day19", "observability", f"scenario:{scenario}"]

    update_trace(
        name=f"fde-day19:{scenario}",
        user_id=user_id,
        session_id=session_id,
        tags=tags,
        input={"requirement": requirement, "scenario": scenario},
        metadata={"stages": ["requirement_analysis", "knowledge_retrieval", "solution_design", "quality_review"]},
    )

    handler = get_callback_handler()
    config = {
        "callbacks": [handler] if handler else [],
        "metadata": {  # also picked up by the Langfuse LangChain handler
            "langfuse_session_id": session_id,
            "langfuse_user_id": user_id,
            "langfuse_tags": tags,
        },
    }

    started = time.perf_counter()
    final: dict = {}
    status, error = "success", None
    try:
        final = _graph().invoke(
            {"requirement": requirement, "scenario": SCENARIOS[scenario], "timings": {}, "usage": {}, "errors": []},
            config=config,
        )
        if final.get("retrieval_status") == "degraded":
            status = "degraded"
    except Exception as exc:  # LLM/network/etc. failure -> captured, not hidden
        status, error = "failed", f"{type(exc).__name__}: {exc}"
        mark_span("ERROR", error, scenario=scenario)
        logger.error("workflow failed: %s", error)

    wall = round(time.perf_counter() - started, 3)
    stats = summarize(final.get("timings", {}), final.get("usage", {}))
    errors = list(final.get("errors", []))
    if error:
        errors.append(error)

    # Steps 4-6: expose latency / cost / health as scores -> filterable in the dashboard
    score_trace("total_latency_s", wall)
    score_trace("estimated_cost_usd", stats["total_cost_usd"])
    score_trace("workflow_health", {"success": 1.0, "degraded": 0.5, "failed": 0.0}[status], comment=status)

    trace_id = current_trace_id()
    result = {
        "scenario": scenario,
        "status": status,
        "session_id": session_id,
        "trace_id": trace_id,
        "trace_url": trace_url(trace_id),
        "total_latency_s": wall,
        **stats,
        "retrieval_status": final.get("retrieval_status"),
        "errors": errors,
        "design": final.get("design"),
        "review": final.get("review"),
        "usage": final.get("usage", {}),
    }
    update_trace(output={k: result[k] for k in ("status", "total_latency_s", "total_tokens", "total_cost_usd", "errors")})
    return result


def run_scenarios(names: list[str] | None = None, requirement: str = DEFAULT_REQUIREMENT, verbose: bool = True) -> list[dict]:
    """Run several scenarios in ONE Langfuse session so they can be compared side by side."""
    init_langfuse()
    names = names or list(SCENARIOS)
    session_id = f"day19-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    results = []
    for name in names:
        if verbose:
            print(f"▶ running scenario: {name}")
        results.append(run_workflow(requirement=requirement, scenario=name, session_id=session_id))
    flush()
    return results
