"""The 3-role workflow in CrewAI: role-based agents, tasks, `context=` handoffs, tools, a guardrail.

Mapping to CrewAI concepts
  Agent      = role + goal + backstory (+ tools, + llm)
  Task       = description + expected_output + agent (+ context, output_pydantic, guardrail, callback)
  Handoff    = Task(context=[earlier tasks]): CrewAI injects their outputs into the next task's prompt
  Process    = sequential (tasks run in the order given)
  Loop       = NOT built into a sequential crew, so run_crewai() re-runs a shorter crew (glue code)
"""
from __future__ import annotations

import os
import time
import warnings

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")     # no anonymous telemetry from this project
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

# Closures as callbacks/guardrails cannot be checkpointed; we do not use checkpointing, so silence the notice.
warnings.filterwarnings("ignore", message="A function callback cannot be saved in a checkpoint")

from crewai import LLM, Agent, Crew, Process, Task, TaskOutput          # noqa: E402
from crewai.tools import tool                                          # noqa: E402

from ..common import (HandoffEvent, ResearchNotes, ReviewReport, RunContext, RunResult, Specification,  # noqa: E402
                      build_report, enforce_review, programmatic_checks, safe_calculate)
from ..common.checks import cited_sources                                  # noqa: E402
from ..common.json_utils import extract_json                              # noqa: E402
from ..common.llm import DEFAULT_MODEL, default_host                      # noqa: E402
from ..common.roles import ROLES, TASKS, format_issues, revision_block, spec_json   # noqa: E402
from ..common.types import summarize_notes, summarize_review, summarize_spec       # noqa: E402


class CrewOutputError(RuntimeError):
    pass


def make_llm(model: str | None = None, host: str | None = None) -> LLM:
    """CrewAI's own LLM class pointed at a local Ollama server (OpenAI-compatible endpoint)."""
    # context_window_size: CrewAI cannot know a local model's window. Also start Ollama with
    # OLLAMA_CONTEXT_LENGTH=8192 (or more); long role + task + tool prompts overflow Ollama's small default.
    return LLM(model=f"ollama/{model or DEFAULT_MODEL}", base_url=host or default_host(), temperature=0.0,
               context_window_size=int(os.getenv("NUM_CTX", "8192")))


def make_tools(ctx: RunContext):
    @tool("search_documents")
    def search_documents(query: str) -> str:
        """Search the product documentation. Returns passages tagged with [file.md#section] citations.
        Args: query: what to look for, one topic per search."""
        return ctx.search(query)

    @tool("calculate")
    def calculate(expression: str) -> str:
        """Evaluate basic arithmetic (+ - * / %). Args: expression: for example 29 + 80."""
        return safe_calculate(expression)

    @tool("lookup_source")
    def lookup_source(source: str) -> str:
        """Read the exact passage behind a citation. Args: source: a tag like 02_pricing_plans.md#plan-overview."""
        return ctx.lookup(source)

    return search_documents, calculate, lookup_source


def build_crew(llm, ctx: RunContext, events: list, *, spec=None, verbose: bool = False):
    """Returns (crew, tasks_by_key). If `spec` is given (revision round) the analyst is skipped."""
    search, calc, lookup = make_tools(ctx)

    def agent(key, tools=None):
        r = ROLES[key]
        return Agent(role=r["role"], goal=r["goal"], backstory=r["backstory"], llm=llm, tools=tools or [],
                     allow_delegation=False, max_iter=8, verbose=verbose)

    analyst, researcher, reviewer = agent("analyst"), agent("researcher", [search, calc]), agent("reviewer", [lookup])

    def emit(frm, to, artifact, summarize):
        def cb(out: TaskOutput):
            events.append(HandoffEvent(len(events) + 1, frm, to, artifact,
                                       summarize(out.pydantic) if out.pydantic is not None else "(unparsed output)"))
        return cb

    def researcher_guardrail(out: TaskOutput):
        """Runs on the RAW text (the parsed object is not available yet). A failure makes CrewAI retry the task."""
        try:
            notes = ResearchNotes.model_validate(extract_json(out.raw))
        except Exception as e:
            return False, f"Output must be one valid ResearchNotes JSON object. Problem: {str(e)[:300]}"
        bad = sorted(s for s in cited_sources(notes) if s not in ctx.retrieved)
        if bad:
            return False, ("These sources were never retrieved: " + ", ".join(bad) +
                           ". Cite only sources returned by search_documents, or search for them first.")
        return True, out

    tasks: dict[str, Task] = {}
    spec_text = "\n\nSpecification (JSON):\n{spec_json}"
    if spec is None:
        tasks["analyst"] = Task(
            description=TASKS["analyst"]["description"], expected_output=TASKS["analyst"]["expected_output"],
            agent=analyst, output_pydantic=Specification,
            callback=emit("Requirement Analyst", "Technical Researcher", "Specification", summarize_spec))
    research_ctx = [tasks["analyst"]] if "analyst" in tasks else []
    tasks["researcher"] = Task(
        description=TASKS["researcher"]["description"] + ("" if research_ctx else spec_text) + "{revision_block}",
        expected_output=TASKS["researcher"]["expected_output"], agent=researcher, context=research_ctx,
        output_pydantic=ResearchNotes, guardrail=researcher_guardrail, guardrail_max_retries=2,
        callback=emit("Technical Researcher", "Solution Reviewer", "ResearchNotes", summarize_notes))
    tasks["reviewer"] = Task(
        description=TASKS["reviewer"]["description"] + ("" if research_ctx else spec_text),
        expected_output=TASKS["reviewer"]["expected_output"], agent=reviewer,
        context=research_ctx + [tasks["researcher"]], output_pydantic=ReviewReport)
    order = [t for t in (tasks.get("analyst"), tasks["researcher"], tasks["reviewer"]) if t is not None]
    crew = Crew(agents=[a for a in (analyst if spec is None else None, researcher, reviewer) if a is not None],
                tasks=order, process=Process.sequential, verbose=verbose)
    return crew, tasks


def _parsed(task: Task, cls):
    out = task.output
    if out is not None and out.pydantic is not None:
        return out.pydantic
    try:
        return cls.model_validate(extract_json(out.raw if out else ""))
    except Exception as e:
        raise CrewOutputError(f"{cls.__name__} could not be parsed from the {task.agent.role}'s output: {e}") from e


def run_crewai(request: str, *, retriever, llm=None, model: str | None = None, host: str | None = None,
               max_revisions: int = 1, verbose: bool = False) -> RunResult:
    model = model or DEFAULT_MODEL
    llm = llm or make_llm(model, host)
    ctx, events = RunContext(retriever), []
    spec = notes = review = None
    feedback, revision = "", 0
    usage_before = llm.get_token_usage_summary()      # LLM-level counter; crew.kickoff().token_usage double-counts
    t0 = time.perf_counter()                          # when several agents share one LLM object

    while True:
        crew, tasks = build_crew(llm, ctx, events, spec=spec, verbose=verbose)
        crew.kickoff(inputs={"request": request, "spec_json": spec_json(spec),
                                   "revision_block": revision_block(feedback, notes)})
        if spec is None:
            spec = _parsed(tasks["analyst"], Specification)
        notes = _parsed(tasks["researcher"], ResearchNotes)
        review = enforce_review(_parsed(tasks["reviewer"], ReviewReport),
                                programmatic_checks(spec, notes, ctx.retrieved))
        if review.verdict == "approve" or revision >= max_revisions:
            events.append(HandoffEvent(len(events) + 1, "Solution Reviewer", "Final report", "ReviewReport",
                                       summarize_review(review)))
            break
        revision += 1
        feedback = format_issues(review)
        events.append(HandoffEvent(len(events) + 1, "Solution Reviewer", "Technical Researcher",
                                   "ReviewReport (revise)", summarize_review(review)))

    u = llm.get_token_usage_summary()
    result = RunResult("CrewAI", model, request, "approved" if review.verdict == "approve" else "needs_human_review",
                       revision, spec, notes, review, events,
                       llm_calls=u.successful_requests - usage_before.successful_requests,
                       prompt_tokens=u.prompt_tokens - usage_before.prompt_tokens,
                       completion_tokens=u.completion_tokens - usage_before.completion_tokens,
                       latency_s=time.perf_counter() - t0)
    result.report_md = build_report(result)
    return result
