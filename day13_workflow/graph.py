"""Assemble the StateGraph and provide helpers to run it."""
from langgraph.graph import END, START, StateGraph

from day13_workflow.config import DEFAULT_MAX_ATTEMPTS, DEFAULT_TOP_K
from day13_workflow.llm import get_llm
from day13_workflow.nodes import make_nodes, route_after_intake, route_after_validation
from day13_workflow.retriever import KeywordRetriever
from day13_workflow.state import GraphState

STATIC_MERMAID = """flowchart TD
    START([START]) --> intake
    intake -->|topics found| retrieve
    intake -->|no topics| clarify
    retrieve --> draft
    draft --> validate
    validate -->|passed| finalize
    validate -->|failed and attempts left| refine
    validate -->|failed and no attempts left| fallback
    refine --> retrieve
    finalize --> END([END])
    fallback --> END
    clarify --> END
"""


def build_graph(llm=None, retriever=None):
    """Create and compile the workflow."""
    nodes = make_nodes(llm or get_llm(), retriever or KeywordRetriever())

    graph = StateGraph(GraphState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)

    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", route_after_intake, {"retrieve": "retrieve", "clarify": "clarify"})
    graph.add_edge("retrieve", "draft")
    graph.add_edge("draft", "validate")
    graph.add_conditional_edges(
        "validate",
        route_after_validation,
        {"finalize": "finalize", "refine": "refine", "fallback": "fallback"},
    )
    graph.add_edge("refine", "retrieve")  # the retry loop
    for terminal in ("finalize", "fallback", "clarify"):
        graph.add_edge(terminal, END)

    return graph.compile()


def initial_state(query: str, max_attempts: int = DEFAULT_MAX_ATTEMPTS, top_k: int = DEFAULT_TOP_K) -> dict:
    return {"query": query, "max_attempts": max_attempts, "top_k": top_k, "trace": []}


def run_workflow(query: str, app=None, max_attempts: int = DEFAULT_MAX_ATTEMPTS, top_k: int = DEFAULT_TOP_K) -> dict:
    """Run to completion and return the final state."""
    app = app or build_graph()
    return app.invoke(initial_state(query, max_attempts, top_k), config={"recursion_limit": 50})


def stream_workflow(query: str, app=None, max_attempts: int = DEFAULT_MAX_ATTEMPTS, top_k: int = DEFAULT_TOP_K):
    """Yield {node_name: state_update} after every node - handy to watch the routing live."""
    app = app or build_graph()
    yield from app.stream(initial_state(query, max_attempts, top_k), config={"recursion_limit": 50}, stream_mode="updates")


def get_mermaid(app=None) -> str:
    """Mermaid source of the compiled graph (falls back to the static diagram)."""
    try:
        return (app or build_graph()).get_graph().draw_mermaid()
    except Exception:
        return STATIC_MERMAID
