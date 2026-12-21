"""LangGraph supervisor workflow.

START -> supervisor -> {analyze | retrieve | design | review | clarify | finalize}  (each worker returns to supervisor)
The supervisor is a pure routing function over shared state: it never does domain work.
"""
from __future__ import annotations
import operator, time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
from typing import Annotated, Any, Callable, TypedDict
from langgraph.graph import StateGraph, START, END
from . import agents
from .config import Limits


class State(TypedDict, total=False):
    request: str
    limits: Limits
    deadline: float                                   # absolute monotonic time
    spec: dict
    evidence: list
    design: dict
    review: dict
    refine_targets: list                              # objective ids the supervisor wants re-retrieved
    degraded: bool
    status: str                                       # running|complete|complete_degraded|needs_clarification|terminated
    reason: str
    final: dict
    step: int
    attempts: dict                                    # node -> completed-run count (overwritten dict)
    next: str
    trace: Annotated[list, operator.add]              # append-only audit trail
    errors: Annotated[list, operator.add]


# ---------- guarded execution: timeout + retry + error capture ----------
_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="agent")

def guarded(name: str, fn: Callable[[dict], dict], fallback: Callable[[dict], dict] | None = None):
    """Wrap a worker: per-node timeout, bounded retries with backoff, optional fallback.
    NOTE: Python cannot kill a running thread; a timed-out call is abandoned (its result is discarded)."""
    def node(state: State) -> dict:
        lim: Limits = state["limits"]
        att = dict(state.get("attempts", {}))
        errs, trace = [], []
        for i in range(lim.retries + 1):
            left = state["deadline"] - time.monotonic()
            if left <= 0:
                errs.append({"node": name, "type": "TotalTimeout", "msg": "run deadline reached"})
                break
            try:
                upd = _POOL.submit(fn, state).result(timeout=min(lim.node_timeout_s, left))
                att[name] = att.get(name, 0) + 1
                trace.append(f"{name}: ok (try {i+1})")
                return {**upd, "attempts": att, "errors": errs, "trace": trace}
            except FutTimeout:
                errs.append({"node": name, "type": "Timeout", "msg": f"> {min(lim.node_timeout_s, left):.2f}s (try {i+1})"})
            except Exception as e:
                errs.append({"node": name, "type": type(e).__name__, "msg": str(e)[:160] + f" (try {i+1})"})
            time.sleep(lim.backoff_s * (2 ** i))
        att[name] = att.get(name, 0) + 1
        if fallback:
            trace.append(f"{name}: FAILED -> fallback")
            return {**fallback(state), "attempts": att, "errors": errs, "trace": trace}
        trace.append(f"{name}: FAILED, no fallback")
        return {"attempts": att, "errors": errs, "trace": trace, "status": "failed", "reason": f"{name} failed after {lim.retries+1} tries"}
    return node


# ---------- supervisor: routing logic ----------
def supervisor(state: State) -> dict:
    lim: Limits = state["limits"]
    step = state.get("step", 0) + 1
    att = state.get("attempts", {})
    nxt, why = None, ""
    if state.get("status") == "failed":
        nxt, why = "finalize", f"hard failure: {state.get('reason')}"
    elif step > lim.max_steps:
        nxt, why = "finalize", f"step budget {lim.max_steps} exhausted"
    elif time.monotonic() >= state["deadline"]:
        nxt, why = "finalize", "total timeout reached"
    elif "spec" not in state:
        nxt, why = "analyze", "no specification yet"
    elif not state["spec"]["needs_retrieval"]:
        nxt, why = "clarify", "no known business domain in request: ask user instead of guessing"
    elif state.get("evidence") is None:
        nxt, why = "retrieve", "no evidence yet"
    elif not state.get("design"):
        nxt, why = "design", "evidence available, no design yet"
    elif not state.get("review"):
        nxt, why = "review", "design needs checking"
    elif not state["review"]["ok"]:
        rev = state["review"]
        if att.get("retrieve", 0) <= lim.max_retrieval_rounds and not state.get("degraded") and rev["uncovered"]:
            nxt, why = "retrieve", f"objectives {rev['uncovered']} ungrounded: refine retrieval (round {att.get('retrieve', 0)}/{lim.max_retrieval_rounds})"
        else:
            nxt, why = "finalize", "review still failing and loop budget spent / degraded: ship with gaps flagged"
    else:
        nxt, why = "finalize", "review passed"
    upd = {"next": nxt, "step": step, "trace": [f"supervisor[{step}] -> {nxt}: {why}"]}
    if nxt == "retrieve" and state.get("design"):
        upd.update(design=None, review=None, refine_targets=list((state.get('review') or {}).get('uncovered', [])))     # refine loop: previous design/review are stale
    return upd


def route(state: State) -> str:
    return state["next"]


def clarify(state: State) -> dict:
    return {"status": "needs_clarification", "reason": "; ".join(state["spec"]["open_questions"]),
            "final": {"status": "needs_clarification", "questions": state["spec"]["open_questions"], "spec": state["spec"]}}


def finalize(state: State) -> dict:
    if state.get("status") == "needs_clarification":
        return {}
    d, rev, ev = state.get("design"), state.get("review", {}), state.get("evidence", [])
    gaps = []
    if not d:
        gaps.append("no design produced")
    if state.get("degraded"):
        gaps.append("retrieval unavailable: recommendations are ungrounded")
    if d and not rev:
        gaps.append("design was not reviewed (budget or timeout)")
    if rev and not rev.get("ok", True):
        gaps.append(f"objectives without supporting documents: {rev.get('uncovered')}")
    if state.get("status") == "failed" or not d:
        status = "terminated"
    elif state.get("degraded"):
        status = "complete_degraded"
    elif gaps:
        status = "complete_with_gaps"
    else:
        status = "complete"
    reason = state.get("reason") if status == "terminated" and state.get("reason") else "; ".join(gaps) or "all objectives grounded"
    if status == "terminated" and not state.get("reason"):
        reason = state.get("next_reason") or reason
    used = {r for x in (d or {}).get("recommendations", []) for r in x["references"]}
    return {"status": status, "reason": reason, "final": {
        "status": status, "reason": reason, "summary": state.get("spec", {}).get("summary"),
        "objectives": state.get("spec", {}).get("objectives", []),
        "recommendations": (d or {}).get("recommendations", []), "risks": (d or {}).get("risks", []),
        "references": [{"id": e["id"], "doc": e["doc"], "section": e["section"], "score": e["score"]} for e in ev if e["id"] in used],
        "gaps": gaps, "steps_used": state.get("step", 0), "attempts": state.get("attempts", {}),
        "errors": state.get("errors", [])}}


def build_graph(workers: dict[str, Callable] | None = None):
    """workers lets tests/users inject replacements (e.g. a failing retriever, or LLM-backed agents)."""
    w = {"analyze": agents.analyze_requirements, "retrieve": agents.retrieve_knowledge,
         "design": agents.design_solution, "review": agents.review_design}
    w.update(workers or {})
    g = StateGraph(State)
    g.add_node("supervisor", supervisor)
    g.add_node("analyze", guarded("analyze", w["analyze"]))
    g.add_node("retrieve", guarded("retrieve", w["retrieve"], fallback=agents.fallback_retrieve))
    g.add_node("design", guarded("design", w["design"]))
    g.add_node("review", guarded("review", w["review"]))
    g.add_node("clarify", clarify)
    g.add_node("finalize", finalize)
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", route, {k: k for k in ["analyze", "retrieve", "design", "review", "clarify", "finalize"]})
    for n in ["analyze", "retrieve", "design", "review"]:
        g.add_edge(n, "supervisor")
    g.add_edge("clarify", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


def run(request: str, limits: Limits | None = None, workers: dict | None = None) -> State:
    lim = limits or Limits()
    app = build_graph(workers)
    init: State = {"request": request, "limits": lim, "deadline": time.monotonic() + lim.total_timeout_s,
                   "step": 0, "attempts": {}, "trace": [], "errors": [], "status": "running"}
    return app.invoke(init, {"recursion_limit": 60})
