"""Nodes (the work) and routing functions (the decisions) for the human-approval workflow."""
from langgraph.types import interrupt

from day14_hitl.config import (
    DEFAULT_MAX_ERROR_RETRIES, DEFAULT_MAX_REVIEW_ROUNDS, MAX_INVALID_INPUTS, STRATEGY_NAMES,
)
from day14_hitl.decisions import parse_decision
from day14_hitl.recommendations import validate_recommendations
from day14_hitl.reporting import build_final_report


def make_nodes(llm):
    def intake_node(state):
        req = (state.get("requirements") or "").strip()
        update = {
            "requirements": req,
            "strategy_index": 0, "feedback": "", "version": 0,
            "error": "", "error_retries": 0, "review_rounds": 0, "invalid_inputs": 0,
            "max_error_retries": state.get("max_error_retries", DEFAULT_MAX_ERROR_RETRIES),
            "max_review_rounds": state.get("max_review_rounds", DEFAULT_MAX_REVIEW_ROUNDS),
        }
        if not req:
            update["reason"] = "No requirements were provided."
            update["trace"] = ["intake: empty requirements -> fail"]
        else:
            update["trace"] = [f"intake: requirements accepted ({len(req.split())} words)"]
        return update

    def generate_node(state):
        """Ask the LLM for recommendations. ANY failure becomes state['error'] instead of crashing the graph."""
        try:
            recs = llm.generate_recommendations(
                state["requirements"], state["strategy_index"], state.get("feedback", ""), state.get("recommendations", []),
            )
            validate_recommendations(recs)
        except Exception as exc:  # deliberately broad: the router decides what to do next
            msg = f"{type(exc).__name__}: {exc}"
            return {"error": msg, "trace": [f"generate: FAILED ({msg})"]}
        version = state.get("version", 0) + 1
        approach = STRATEGY_NAMES[state["strategy_index"] % len(STRATEGY_NAMES)]
        return {
            "recommendations": recs, "version": version, "error": "", "error_retries": 0,
            "trace": [f"generate: v{version} created ({len(recs)} items, approach: {approach})"],
        }

    def handle_error_node(state):
        retries = state.get("error_retries", 0) + 1
        limit = state["max_error_retries"]
        note = f"retrying (retry {retries}/{limit})" if retries <= limit else "retries exhausted"
        return {"error_retries": retries, "trace": [f"handle_error: {note}"]}

    def approval_node(state):
        """THE human checkpoint. interrupt() pauses the graph and hands `payload` to the caller.

        When the caller resumes with Command(resume=value), this node RE-RUNS from the top and
        interrupt() returns `value`. So: no side effects before interrupt().
        """
        previous = state.get("human_decision") or {}
        payload = {
            "type": "approval_request",
            "version": state.get("version", 0),
            "review_round": state.get("review_rounds", 0) + 1,
            "max_review_rounds": state["max_review_rounds"],
            "requirements": state["requirements"],
            "strategy": STRATEGY_NAMES[state["strategy_index"] % len(STRATEGY_NAMES)],
            "recommendations": state["recommendations"],
            "options": ["approve", "reject", "changes"],
            "message": "Reply with: approve | reject | changes (changes needs feedback text).",
            "note": previous.get("feedback", "") if previous.get("action") == "invalid" else "",
        }
        raw = interrupt(payload)  # <-- execution stops here until someone resumes the thread

        decision, problem = parse_decision(raw)
        if decision is None:
            return {
                "human_decision": {"action": "invalid", "feedback": problem},
                "invalid_inputs": state.get("invalid_inputs", 0) + 1,
                "trace": [f"approval: invalid reply ignored ({problem})"],
            }
        counts_as_round = decision["action"] in ("reject", "changes")
        fb = f' - "{decision["feedback"]}"' if decision["feedback"] else ""
        return {
            "human_decision": decision,
            "invalid_inputs": 0,
            "review_rounds": state.get("review_rounds", 0) + (1 if counts_as_round else 0),
            "decision_history": [{"version": state.get("version", 0), **decision}],
            "trace": [f"approval: human chose {decision['action'].upper()}{fb}"],
        }

    def revise_node(state):
        """Prepare the next generation from the human's feedback."""
        d = state["human_decision"]
        if d["action"] == "changes":
            return {"feedback": d["feedback"], "error_retries": 0,
                    "trace": [f'revise: regenerating with the reviewer\'s changes: "{d["feedback"]}"']}
        new_index = state["strategy_index"] + 1
        approach = STRATEGY_NAMES[new_index % len(STRATEGY_NAMES)]
        return {"strategy_index": new_index, "feedback": d["feedback"], "error_retries": 0,
                "trace": [f"revise: proposal rejected -> trying a different approach: {approach}"]}

    def finalize_node(state):
        return {"status": "approved", "final_report": build_final_report(state, "approved"),
                "trace": ["finalize: approved recommendations released"]}

    def close_node(state):
        if state.get("invalid_inputs", 0) >= MAX_INVALID_INPUTS:
            reason = f"{MAX_INVALID_INPUTS} unusable replies in a row; review aborted."
        else:
            reason = f"Review limit reached ({state['max_review_rounds']} rounds) without approval."
        return {"status": "rejected", "reason": reason, "final_report": build_final_report(state, "rejected", reason),
                "trace": [f"close: {reason}"]}

    def fail_node(state):
        reason = state.get("reason") or (
            f"Could not generate recommendations after {state.get('max_error_retries', 0) + 1} attempts. "
            f"Last error: {state.get('error', 'unknown')}"
        )
        return {"status": "failed", "reason": reason, "final_report": build_final_report(state, "failed", reason),
                "trace": [f"fail: {reason}"]}

    return {
        "intake": intake_node, "generate": generate_node, "handle_error": handle_error_node,
        "approval": approval_node, "revise": revise_node,
        "finalize": finalize_node, "close": close_node, "fail": fail_node,
    }


# ------------------------------------------------------------------ routing functions (pure: state -> label)

def route_after_intake(state) -> str:
    return "generate" if state.get("requirements") else "fail"


def route_after_generate(state) -> str:
    return "handle_error" if state.get("error") else "approval"


def route_after_error(state) -> str:
    return "generate" if state["error_retries"] <= state["max_error_retries"] else "fail"


def route_after_approval(state) -> str:
    action = state["human_decision"]["action"]
    if action == "approve":
        return "finalize"
    if action == "invalid":
        return "approval" if state.get("invalid_inputs", 0) < MAX_INVALID_INPUTS else "close"
    # reject / changes
    return "close" if state["review_rounds"] >= state["max_review_rounds"] else "revise"
