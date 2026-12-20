"""Stand-ins for the human: a scripted reviewer (demos/tests) and a console reviewer (interactive)."""
from typing import Callable, List, Optional

from day14_hitl.reporting import format_approval_request


class ScriptedReviewer:
    """Returns pre-defined decisions in order - lets us demo human intervention without a human."""

    def __init__(self, decisions: List, log: Optional[Callable[[str], None]] = None):
        self.decisions = list(decisions)
        self.log = log or print

    def __call__(self, payload: dict):
        if not self.decisions:
            raise RuntimeError("ScriptedReviewer ran out of decisions")
        decision = self.decisions.pop(0)
        if isinstance(decision, dict):
            shown = f"{decision.get('action')} - \"{decision.get('feedback', '')}\""
        else:
            shown = repr(decision)
        self.log(f"[human      ] reviewing v{payload['version']} -> {shown}")
        return decision


class ConsoleReviewer:
    """Asks a real person in the terminal / notebook."""

    def __call__(self, payload: dict):
        print(format_approval_request(payload))
        answer = input("\nYour decision [approve / reject / changes]: ").strip()
        if answer.lower() in ("changes", "change", "c", "revise"):
            feedback = input("What should change? ").strip()
            return {"action": "changes", "feedback": feedback}
        if answer.lower() in ("reject", "r", "no", "n"):
            feedback = input("Reason (optional): ").strip()
            return {"action": "reject", "feedback": feedback}
        return answer
