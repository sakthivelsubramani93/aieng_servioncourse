"""Build the graph with a checkpointer and drive it through pause / resume cycles."""
import uuid
from dataclasses import dataclass, field
from typing import Callable, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from day14_hitl.config import DEFAULT_MAX_ERROR_RETRIES, DEFAULT_MAX_REVIEW_ROUNDS
from day14_hitl.llm import get_llm
from day14_hitl.nodes import (
    make_nodes, route_after_approval, route_after_error, route_after_generate, route_after_intake,
)
from day14_hitl.state import GraphState

STATIC_MERMAID = """flowchart TD
    START([START]) --> intake
    intake -->|requirements ok| generate
    intake -->|empty| fail
    generate -->|ok| approval
    generate -->|error| handle_error
    handle_error -->|retries left| generate
    handle_error -->|exhausted| fail
    approval -->|approve| finalize
    approval -->|reject or changes| revise
    approval -->|invalid reply| approval
    approval -->|round limit or too many invalid| close
    revise --> generate
    finalize --> END([END])
    close --> END
    fail --> END
"""


def build_graph(llm=None, checkpointer=None):
    """Compile the workflow. A checkpointer is REQUIRED for interrupt()/resume to work."""
    nodes = make_nodes(llm or get_llm())
    graph = StateGraph(GraphState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)

    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", route_after_intake, {"generate": "generate", "fail": "fail"})
    graph.add_conditional_edges("generate", route_after_generate, {"approval": "approval", "handle_error": "handle_error"})
    graph.add_conditional_edges("handle_error", route_after_error, {"generate": "generate", "fail": "fail"})
    graph.add_conditional_edges(
        "approval", route_after_approval,
        {"finalize": "finalize", "revise": "revise", "approval": "approval", "close": "close"},
    )
    graph.add_edge("revise", "generate")
    for terminal in ("finalize", "close", "fail"):
        graph.add_edge(terminal, END)

    return graph.compile(checkpointer=checkpointer if checkpointer is not None else MemorySaver())


def new_config(thread_id: Optional[str] = None) -> dict:
    """A thread_id identifies one conversation/run; its checkpoints are what make resuming possible."""
    return {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}, "recursion_limit": 60}


@dataclass
class RunResult:
    paused: bool
    state: dict
    payload: Optional[dict] = None          # the approval request, when paused
    next_nodes: tuple = ()                  # nodes waiting to run, e.g. ('approval',)
    events: list = field(default_factory=list)


def _pending_payload(snapshot) -> Optional[dict]:
    for task in getattr(snapshot, "tasks", ()) or ():
        for item in getattr(task, "interrupts", ()) or ():
            return item.value
    return None


def run_until_pause(app, graph_input, config: dict, on_event: Optional[Callable] = None) -> RunResult:
    """Run (or resume) until the graph finishes or pauses at an interrupt."""
    events = []
    for update in app.stream(graph_input, config, stream_mode="updates"):
        for node, payload in update.items():
            events.append((node, payload))
            if on_event:
                on_event(node, payload)
    snapshot = app.get_state(config)
    if snapshot.next:  # something is still waiting -> we are paused at an interrupt
        return RunResult(True, dict(snapshot.values), _pending_payload(snapshot), tuple(snapshot.next), events)
    return RunResult(False, dict(snapshot.values), None, (), events)


def start(app, requirements: str, config: dict, max_error_retries: int = DEFAULT_MAX_ERROR_RETRIES,
          max_review_rounds: int = DEFAULT_MAX_REVIEW_ROUNDS, on_event=None) -> RunResult:
    graph_input = {"requirements": requirements, "max_error_retries": max_error_retries,
                   "max_review_rounds": max_review_rounds, "trace": [], "decision_history": []}
    return run_until_pause(app, graph_input, config, on_event)


def resume(app, decision, config: dict, on_event=None) -> RunResult:
    """Continue a paused thread. `decision` becomes the return value of interrupt()."""
    return run_until_pause(app, Command(resume=decision), config, on_event)


def drive(app, requirements: str, reviewer: Callable[[dict], object], config: Optional[dict] = None,
          on_event=None, max_pauses: int = 20, **options) -> RunResult:
    """start() then keep asking `reviewer(payload)` for a decision and resume() until the run is done."""
    config = config or new_config()
    result = start(app, requirements, config, on_event=on_event, **options)
    pauses = 0
    while result.paused:
        pauses += 1
        if pauses > max_pauses:
            raise RuntimeError("Too many pauses - is the reviewer ever approving?")
        result = resume(app, reviewer(result.payload), config, on_event)
    return result


def get_mermaid(app=None) -> str:
    try:
        return (app or build_graph()).get_graph().draw_mermaid()
    except Exception:
        return STATIC_MERMAID
