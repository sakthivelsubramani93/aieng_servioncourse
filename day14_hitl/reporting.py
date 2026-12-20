"""Formatting helpers for terminal / notebook output and the final report."""
from typing import List

from day14_hitl.config import STRATEGY_NAMES


def format_recommendations(recs: List[dict]) -> str:
    lines = []
    for r in recs:
        lines.append(f"  {r['id']:<14}{r['title']:<30}{r['effort_days']:>2}d   risk: {r['risk']}")
        lines.append(f"      {r['details']}")
    total = sum(r["effort_days"] for r in recs)
    lines.append(f"  {'':<14}{'Total estimated effort':<30}{total:>2}d")
    return "\n".join(lines)


def format_approval_request(payload: dict) -> str:
    lines = [
        "=" * 72,
        f"HUMAN APPROVAL NEEDED  (version {payload['version']}, "
        f"review round {payload['review_round']}/{payload['max_review_rounds']})",
        "=" * 72,
        f"Requirements : {payload['requirements']}",
        f"Approach     : {payload['strategy']}",
    ]
    if payload.get("note"):
        lines.append(f"Note         : {payload['note']}")
    lines += ["", format_recommendations(payload["recommendations"]), "", payload["message"]]
    return "\n".join(lines)


def build_final_report(state: dict, status: str, reason: str = "") -> str:
    recs = state.get("recommendations") or []
    strategy = STRATEGY_NAMES[state.get("strategy_index", 0) % len(STRATEGY_NAMES)]
    heading = {
        "approved": f"FINAL APPROVED RECOMMENDATIONS (version {state.get('version')})",
        "rejected": "NO RECOMMENDATIONS WERE APPROVED",
        "failed": "WORKFLOW FAILED",
    }[status]
    lines = [heading, "-" * len(heading), f"Requirements : {state.get('requirements', '')}"]
    if status == "approved":
        lines.append(f"Approach     : {strategy}")
    if reason:
        lines.append(f"Reason       : {reason}")
    if recs:
        title = "" if status == "approved" else "\nLast proposal (for reference only, NOT approved):\n"
        lines += [title, format_recommendations(recs)]
    history = state.get("decision_history") or []
    if history:
        lines.append("\nHuman review history:")
        for h in history:
            extra = f" - \"{h['feedback']}\"" if h.get("feedback") else ""
            lines.append(f"  v{h['version']}: {h['action']}{extra}")
    return "\n".join(lines)


def format_event(node: str, update) -> str:
    if node == "__interrupt__":
        return "[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)"
    notes = (update or {}).get("trace") or []
    return f"[{node:<12}] " + (notes[-1] if notes else "")
