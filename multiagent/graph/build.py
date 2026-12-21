"""The same 3-role workflow in LangGraph: an explicit state graph.

Mapping to LangGraph concepts
  State      = one TypedDict every node reads and updates (reducers merge list/dict fields)
  Node       = a plain function: state -> partial state update (each node here is one 'agent')
  Handoff    = the state itself: the next node reads what the previous node wrote
  Edges      = add_edge for fixed order, add_conditional_edges for the review loop
  Loop       = a conditional edge from the reviewer back to the researcher (built in)
"""
from __future__ import annotations

import operator
import time
from dataclasses import asdict
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from ..common import (HandoffEvent, ResearchNotes, ReviewReport, RunResult, SearchPlan, Specification,
                      build_report, enforce_review, programmatic_checks, safe_calculate, structured)
from ..common.checks import cited_sources
from ..common.llm import DEFAULT_MODEL
from ..common.roles import TASKS, format_issues, revision_block, system_prompt
from ..common.tools import format_passages, search_passages
from ..common.types import summarize_notes, summarize_review, summarize_spec


def _merge(a: dict | None, b: dict | None) -> dict:
    return {**(a or {}), **(b or {})}


class State(TypedDict, total=False):
    request: str
    spec: dict
    notes: dict
    review: dict
    feedback: str
    revision: int
    status: str
    retrieved: Annotated[list, operator.add]          # reducer: lists from different nodes are concatenated
    evidence: Annotated[dict, _merge]                 # cite -> passage text
    events: Annotated[list, operator.add]             # handoff log


def _event(frm: str, to: str, artifact: str, summary: str) -> dict:
    return asdict(HandoffEvent(0, frm, to, artifact, summary))     # seq is assigned after the run


def build_graph(client, retriever, max_revisions: int = 1):
    """`client` needs .chat(messages, schema=..., ...) -> ChatResult (OllamaClient)."""

    def analyst(state: State) -> dict:
        spec = structured(client, system_prompt("analyst"),
                          TASKS["analyst"]["description"].format(request=state["request"]), Specification)
        return {"spec": spec.model_dump(),
                "events": [_event("Requirement Analyst", "Technical Researcher", "Specification", summarize_spec(spec))]}

    def researcher(state: State) -> dict:
        spec = Specification.model_validate(state["spec"])
        prev = ResearchNotes.model_validate(state["notes"]) if state.get("notes") else None
        rb = revision_block(state.get("feedback"), prev)
        spec_block = f"\n\nSpecification (JSON):\n{spec.model_dump_json()}"

        # 1) decide what to look up (the 'tool choice' is an explicit step here, not hidden in a ReAct loop)
        plan = structured(client, system_prompt("researcher"),
                          "Decide what to look up in the product documentation for this Specification. Give short "
                          "keyword-style queries (one per requirement or topic) and any arithmetic expressions "
                          "(numbers only) you need computed." + spec_block + rb, SearchPlan)
        # 2) run the tools
        passages = {}
        for q in plan.queries:
            for c in search_passages(retriever, q):
                passages[c.cite] = c
        calcs = [f"{e} = {safe_calculate(e)}" for e in plan.calculations]
        allowed = set(state.get("retrieved", [])) | set(passages)

        def check(notes: ResearchNotes):
            bad = sorted(s for s in cited_sources(notes) if s not in allowed)
            return (f"These sources were never retrieved: {', '.join(bad)}. Cite only the passages provided."
                    if bad else None)

        # 3) synthesise notes from the evidence
        user = (TASKS["researcher"]["description"] +
                "\n\n(In this pipeline the searches and calculations were already run for you; use the results below.)"
                + spec_block + rb + "\n\nPassages retrieved:\n" + format_passages(list(passages.values())) +
                "\n\nCalculation results:\n" + ("\n".join(calcs) or "(none)"))
        notes = structured(client, system_prompt("researcher"), user, ResearchNotes, validator=check)
        return {"notes": notes.model_dump(), "retrieved": list(passages),
                "evidence": {c.cite: f"[{c.cite}] (updated {c.updated})\n{c.text}" for c in passages.values()},
                "events": [_event("Technical Researcher", "Solution Reviewer", "ResearchNotes", summarize_notes(notes))]}

    def reviewer(state: State) -> dict:
        spec = Specification.model_validate(state["spec"])
        notes = ResearchNotes.model_validate(state["notes"])
        evidence = "\n\n".join(state["evidence"][c] for c in sorted(cited_sources(notes)) if c in state["evidence"])
        user = (TASKS["reviewer"]["description"] +
                "\n\n(The cited source passages are provided below; no lookup tool is needed.)"
                f"\n\nSpecification (JSON):\n{spec.model_dump_json()}"
                f"\n\nResearch notes (JSON):\n{notes.model_dump_json()}"
                f"\n\nCited source passages:\n{evidence or '(none)'}")
        review = enforce_review(structured(client, system_prompt("reviewer"), user, ReviewReport),
                                programmatic_checks(spec, notes, set(state.get("retrieved", []))))
        revision = state.get("revision", 0)
        retry = review.verdict == "revise" and revision < max_revisions
        to = "Technical Researcher" if retry else "Final report"
        art = "ReviewReport (revise)" if retry else "ReviewReport"
        return {"review": review.model_dump(), "feedback": format_issues(review) if retry else "",
                "revision": revision + (1 if retry else 0),
                "events": [_event("Solution Reviewer", to, art, summarize_review(review))]}

    def route(state: State) -> str:
        review = ReviewReport.model_validate(state["review"])
        return "researcher" if (review.verdict == "revise" and state["revision"] <= max_revisions
                                and state.get("feedback")) else "finalize"

    def finalize(state: State) -> dict:
        approved = ReviewReport.model_validate(state["review"]).verdict == "approve"
        return {"status": "approved" if approved else "needs_human_review"}

    g = StateGraph(State)
    g.add_node("analyst", analyst)
    g.add_node("researcher", researcher)
    g.add_node("reviewer", reviewer)
    g.add_node("finalize", finalize)
    g.add_edge(START, "analyst")
    g.add_edge("analyst", "researcher")
    g.add_edge("researcher", "reviewer")
    g.add_conditional_edges("reviewer", route, {"researcher": "researcher", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()


def graph_mermaid(max_revisions: int = 1) -> str:
    """Mermaid source of the real compiled graph (no LLM needed)."""
    return build_graph(client=None, retriever=None, max_revisions=max_revisions).get_graph().draw_mermaid()


def run_langgraph(request: str, *, retriever, client, max_revisions: int = 1) -> RunResult:
    graph = build_graph(client, retriever, max_revisions)
    before = dict(client.usage)
    t0 = time.perf_counter()
    final = graph.invoke({"request": request, "revision": 0, "retrieved": [], "evidence": {}, "events": []})
    events = [HandoffEvent(i, **{k: v for k, v in e.items() if k != "seq"}) for i, e in enumerate(final["events"], 1)]
    result = RunResult("LangGraph", getattr(client, "model", DEFAULT_MODEL), request, final["status"],
                       final["revision"], Specification.model_validate(final["spec"]),
                       ResearchNotes.model_validate(final["notes"]), ReviewReport.model_validate(final["review"]),
                       events, llm_calls=client.usage["calls"] - before["calls"],
                       prompt_tokens=client.usage["prompt_tokens"] - before["prompt_tokens"],
                       completion_tokens=client.usage["completion_tokens"] - before["completion_tokens"],
                       latency_s=time.perf_counter() - t0)
    result.report_md = build_report(result)
    return result
