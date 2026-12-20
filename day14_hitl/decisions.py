"""Parsing and validating the human's reply (never trust human input blindly either)."""
from typing import Optional, Tuple

APPROVE = {"approve", "approved", "yes", "y", "ok", "accept", "a"}
REJECT = {"reject", "rejected", "no", "n", "deny", "r"}
CHANGES = {"changes", "change", "request_changes", "request changes", "revise", "edit", "c"}


def parse_decision(raw) -> Tuple[Optional[dict], str]:
    """Return (decision, problem). Exactly one of them is meaningful.

    Accepts a plain string ("approve") or a dict ({"action": "changes", "feedback": "..."}).
    """
    if isinstance(raw, dict):
        action_raw = str(raw.get("action", ""))
        feedback = str(raw.get("feedback") or "")
    elif isinstance(raw, str):
        action_raw, feedback = raw, ""
    else:
        return None, f"Unsupported reply type: {type(raw).__name__}. Use approve, reject or changes."

    action_key = action_raw.strip().lower()
    if action_key in APPROVE:
        action = "approve"
    elif action_key in REJECT:
        action = "reject"
    elif action_key in CHANGES:
        action = "changes"
    else:
        return None, f"Unknown action {action_raw!r}. Use approve, reject or changes."

    if action == "changes" and not feedback.strip():
        return None, "Requesting changes requires feedback text describing what to change."
    return {"action": action, "feedback": feedback.strip()}, ""
