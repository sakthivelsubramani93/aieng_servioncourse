"""LangGraph: analyze -> retrieve (MCP) -> draft, with conditional fallbacks."""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from . import draft, intake


class State(TypedDict, total=False):
    message: str
    needs: Any
    hits: dict
    checklist: list | None
    result: dict


def unsupported(needs):
    return [f"'{name}' is not supported: needs specialist review." for name in needs.unsupported]


def build(tools):
    def analyze(s):
        needs = intake.parse(s["message"], s["needs"])
        if not needs.channels:
            return {
                "needs": needs,
                "result": {
                    "status": "needs_input",
                    "questions": ["Which channels do you need: voice, chat or email?"],
                    "warnings": unsupported(needs),
                },
            }
        return {"needs": needs}

    async def retrieve(s):
        n = s["needs"]
        try:
            hits, checklist = await tools.gather([*n.channels, *n.features, *n.integrations])
        except Exception:
            return {
                "result": {
                    "status": "unavailable",
                    "warnings": [
                        "Knowledge tools are unavailable. "
                        "Your requirements were saved; please retry."
                    ],
                }
            }
        return {"hits": hits, "checklist": checklist}

    async def write(s):
        found, gaps = draft.recommendations(s["hits"])
        if not found:
            return {"result": {"status": "unavailable", "warnings": gaps}}
        summary, warning = await draft.summarize(s["needs"], found)
        warnings = gaps + unsupported(s["needs"]) + ([warning] if warning else [])
        if s["checklist"] is None:
            warnings.append("Checklist tool unavailable.")
        return {
            "result": {
                "status": "partial" if warnings else "draft_ready",
                "recommendations": found,
                "checklist": s["checklist"] or [],
                "warnings": warnings,
                "summary": summary,
            }
        }

    g = StateGraph(State)
    g.add_node("analyze", analyze)
    g.add_node("retrieve", retrieve)
    g.add_node("draft", write)
    g.add_edge(START, "analyze")
    g.add_conditional_edges(
        "analyze", lambda s: END if "result" in s else "retrieve", ["retrieve", END]
    )
    g.add_conditional_edges("retrieve", lambda s: END if "result" in s else "draft", ["draft", END])
    g.add_edge("draft", END)
    return g.compile()
