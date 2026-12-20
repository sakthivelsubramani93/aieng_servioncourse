"""Validation of generated recommendations (a malformed LLM answer counts as a failure)."""
from typing import List

from day14_hitl.config import MIN_RECOMMENDATIONS

RISK_LEVELS = {"low", "medium", "high"}
REQUIRED_KEYS = ("id", "title", "details", "effort_days", "risk")


class RecommendationError(ValueError):
    """The recommendations are missing, malformed or too thin to review."""


def validate_recommendations(recs: List[dict]) -> None:
    if not isinstance(recs, list) or len(recs) < MIN_RECOMMENDATIONS:
        raise RecommendationError(f"expected at least {MIN_RECOMMENDATIONS} recommendations")
    seen = set()
    for i, rec in enumerate(recs, 1):
        if not isinstance(rec, dict):
            raise RecommendationError(f"item {i} is not an object")
        missing = [k for k in REQUIRED_KEYS if k not in rec]
        if missing:
            raise RecommendationError(f"item {i} is missing: {', '.join(missing)}")
        if not isinstance(rec["effort_days"], int) or rec["effort_days"] <= 0:
            raise RecommendationError(f"item {i} has an invalid effort_days")
        if rec["risk"] not in RISK_LEVELS:
            raise RecommendationError(f"item {i} has an invalid risk level")
        if rec["id"] in seen:
            raise RecommendationError(f"duplicate id {rec['id']}")
        seen.add(rec["id"])
