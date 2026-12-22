"""Agent nodes (Steps 2-3): each node = one workflow stage = one span in Langfuse.

The Langfuse LangChain callback handler turns every LangGraph node and every LLM
call into spans automatically. We additionally time each stage ourselves so the
numbers are available in code/reports and not only in the dashboard.
"""
from __future__ import annotations

import functools
import logging
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from .config import BAD_MODEL_NAME, Settings, get_llm
from .metrics import extract_usage
from .pricing import estimate_cost
from .state import WorkflowState
from .tools import retrieve_with_retry

logger = logging.getLogger("fde_obs.agents")

STAGE_ANALYSIS = "requirement_analysis"
STAGE_RETRIEVAL = "knowledge_retrieval"
STAGE_DESIGN = "solution_design"
STAGE_REVIEW = "quality_review"


def stage(name: str):
    """Decorator: measure wall-clock latency of a node and merge it into state['timings']."""

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(state: WorkflowState, config: RunnableConfig):
            start = time.perf_counter()
            try:
                update = fn(state, config) or {}
            except Exception:
                logger.error("stage %s failed after %.2fs", name, time.perf_counter() - start)
                raise
            elapsed = round(time.perf_counter() - start, 3)
            return {**update, "timings": {name: elapsed}}

        return wrapper

    return decorator


def _text(content) -> str:
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def _ask(stage_name: str, system: str, user: str, config: RunnableConfig, model_override: str | None = None):
    """One LLM call + token/cost capture (Step 5)."""
    settings = Settings.from_env()
    model = model_override or settings.model
    llm = get_llm(model_override)
    response = llm.invoke(
        [SystemMessage(content=system), HumanMessage(content=user)],
        config={**config, "run_name": f"{stage_name}_llm"},
    )
    tokens = extract_usage(response)
    usage = {
        stage_name: {
            "model": model,
            **tokens,
            "estimated_cost_usd": estimate_cost(model, tokens["input_tokens"], tokens["output_tokens"]),
        }
    }
    return _text(response.content).strip(), usage


@stage(STAGE_ANALYSIS)
def requirement_analysis(state: WorkflowState, config: RunnableConfig) -> dict:
    text, usage = _ask(
        STAGE_ANALYSIS,
        "You are a Requirements Analyst on a forward-deployed engineering team. "
        "Extract: goals, constraints, risks, success metrics. Use <=120 words, bullet points.",
        state["requirement"],
        config,
    )
    return {"analysis": text, "usage": usage}


@stage(STAGE_RETRIEVAL)
def knowledge_retrieval(state: WorkflowState, config: RunnableConfig) -> dict:
    s = Settings.from_env()
    query = f"{state['requirement']} {state.get('analysis', '')}"
    result = retrieve_with_retry(
        query,
        fail_mode=state.get("scenario", "none"),
        max_retries=s.max_retries,
        timeout_s=s.retrieval_timeout_s,
    )
    update: dict = {"context": result["docs"], "retrieval_status": result["status"]}
    if result["status"] == "degraded":
        update["errors"] = [f"{STAGE_RETRIEVAL}: {result['error']} (attempts={result['attempts']})"]
    return update


@stage(STAGE_DESIGN)
def solution_design(state: WorkflowState, config: RunnableConfig) -> dict:
    ctx = "\n".join(f"- {d['title']}: {d['text']}" for d in state.get("context", [])) or "(no context available)"
    degraded_note = (
        "NOTE: knowledge retrieval failed; state clearly which parts rely on assumptions.\n"
        if state.get("retrieval_status") == "degraded"
        else ""
    )
    override = BAD_MODEL_NAME if state.get("scenario") == "llm_error" else None  # simulated LLM failure
    text, usage = _ask(
        STAGE_DESIGN,
        "You are a Solutions Architect. Produce a concise solution design: architecture, key components, "
        "rollout plan, risks. Use <=200 words.",
        f"{degraded_note}Requirement:\n{state['requirement']}\n\nAnalysis:\n{state.get('analysis', '')}\n\nKnowledge:\n{ctx}",
        config,
        model_override=override,
    )
    return {"design": text, "usage": usage}


@stage(STAGE_REVIEW)
def quality_review(state: WorkflowState, config: RunnableConfig) -> dict:
    text, usage = _ask(
        STAGE_REVIEW,
        "You are a strict Reviewer. Give a verdict (APPROVE/REVISE) and up to 3 improvements. Use <=80 words.",
        f"Requirement:\n{state['requirement']}\n\nProposed design:\n{state.get('design', '')}",
        config,
    )
    return {"review": text, "usage": usage}
