"""Skeleton of the LLD workflow. Analyst, retriever and architect are stubs (no LLM or CXone)."""
from typing import TypedDict
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from .contracts import Component, Needs, Recommendation

KB = {"voice": ("kb-voice", "Define a voice skill and a Studio script for the inbound number."),
      "chat": ("kb-chat", "Define a chat skill and a chat point of contact.")}

class State(TypedDict, total=False):
    requirement: str
    needs: dict
    recommendation: dict
    status: str

def analyze(s):
    found = [c for c in KB if c in s["requirement"].lower()]
    if not found:
        return {"status": "needs_input"}
    return {"needs": Needs(channels=found, summary=s["requirement"][:200]).model_dump()}

def design(s):
    parts = [Component(name=c, detail=KB[c][1], sources=[KB[c][0]]) for c in s["needs"]["channels"]]
    rec = Recommendation(components=parts, risks=["Confirm licensing and permissions"],
                         tests=["Place a test contact in the sandbox"])
    return {"recommendation": rec.model_dump(), "status": "awaiting_approval"}

def approval(s):
    decision = interrupt({"review": s["recommendation"]})     # pauses until a human resumes
    return {"status": "approved" if decision == "approve" else "rejected"}

def build():
    g = StateGraph(State)
    for node in (analyze, design, approval):
        g.add_node(node.__name__, node)
    g.add_edge(START, "analyze")
    g.add_conditional_edges("analyze", lambda s: END if s.get("status") else "design",
                            ["design", END])
    g.add_edge("design", "approval")
    g.add_edge("approval", END)
    return g.compile(checkpointer=MemorySaver())

if __name__ == "__main__":
    graph, cfg = build(), {"configurable": {"thread_id": "demo"}}
    graph.invoke({"requirement": "We need voice and chat support"}, cfg)
    print("paused:", graph.get_state(cfg).values["status"])
    print("after approval:", graph.invoke(Command(resume="approve"), cfg)["status"])
