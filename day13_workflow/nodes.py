"""Graph nodes (the work) and routing functions (the decisions)."""
from day13_workflow.config import DEFAULT_MAX_ATTEMPTS, DEFAULT_TOP_K, TOP_K_STEP
from day13_workflow.text_utils import extract_topics
from day13_workflow.validation import validate_draft


def make_nodes(llm, retriever):
    """Build the node functions. Each node takes the state and returns ONLY the keys it changes."""

    def intake_node(state):
        query = (state.get("query") or "").strip()
        topics = extract_topics(query)
        note = f"intake: topics={topics}" if topics else "intake: no usable topics found -> ask for clarification"
        return {
            "query": query,
            "topics": topics,
            "attempts": 0,
            "max_attempts": state.get("max_attempts", DEFAULT_MAX_ATTEMPTS),
            "top_k": state.get("top_k", DEFAULT_TOP_K),
            "boost_topics": [],
            "feedback": "",
            "trace": [note],
        }

    def retrieve_node(state):
        docs = retriever.search(state["topics"], state["top_k"], state.get("boost_topics"))
        boost = state.get("boost_topics") or []
        ids = [d["id"] for d in docs]
        return {"documents": docs, "trace": [f"retrieve: k={state['top_k']} boost={boost} -> {ids}"]}

    def draft_node(state):
        attempt = state["attempts"] + 1
        text = llm.generate_draft(state["query"], state["topics"], state["documents"], state.get("feedback", ""))
        return {"draft_text": text, "attempts": attempt, "trace": [f"draft: attempt {attempt}/{state['max_attempts']} written ({len(text.split())} words)"]}

    def validate_node(state):
        result = validate_draft(state["draft_text"], state["topics"], state["documents"])
        verdict = "PASS" if result["passed"] else "FAIL"
        detail = "" if result["passed"] else f" issues={result['issues']}"
        return {"validation": result, "trace": [f"validate: {verdict} score={result['score']}{detail}"]}

    def refine_node(state):
        """Prepare the next attempt: widen retrieval and focus on what was missing."""
        missing = state["validation"]["missing_topics"]
        new_k = state["top_k"] + TOP_K_STEP
        feedback = " ".join(state["validation"]["issues"])
        return {
            "boost_topics": missing,
            "top_k": new_k,
            "feedback": feedback,
            "trace": [f"refine: boost={missing}, top_k {state['top_k']} -> {new_k}"],
        }

    def finalize_node(state):
        return {"final_answer": state["draft_text"], "status": "success", "trace": ["finalize: validated answer returned"]}

    def fallback_node(state):
        issues = " ".join(state["validation"]["issues"])
        answer = (
            "I could not produce a fully verified answer after "
            f"{state['attempts']} attempt(s).\n\nBest partial draft:\n{state['draft_text']}\n\n"
            f"Unresolved issues: {issues}"
        )
        return {"final_answer": answer, "status": "fallback", "trace": ["fallback: retry limit reached, returning partial answer with caveats"]}

    def clarify_node(state):
        answer = "I could not understand what you need. Please describe your question with a bit more detail."
        return {"final_answer": answer, "status": "needs_clarification", "trace": ["clarify: asked the user for more detail"]}

    return {
        "intake": intake_node,
        "retrieve": retrieve_node,
        "draft": draft_node,
        "validate": validate_node,
        "refine": refine_node,
        "finalize": finalize_node,
        "fallback": fallback_node,
        "clarify": clarify_node,
    }


# ---------------------------------------------------------------- routing functions
# A routing function reads the state and returns a LABEL; the label is mapped to the next node.

def route_after_intake(state) -> str:
    return "retrieve" if state.get("topics") else "clarify"


def route_after_validation(state) -> str:
    if state["validation"]["passed"]:
        return "finalize"
    if state["attempts"] < state["max_attempts"]:
        return "refine"
    return "fallback"
