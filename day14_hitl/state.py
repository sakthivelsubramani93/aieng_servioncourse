"""Shared state for the human-approval workflow.

LangGraph rule: a node name may not equal a state key (e.g. node `approval` writes `human_decision`).
"""
import operator
from typing import Annotated, List, TypedDict


class Recommendation(TypedDict):
    id: str
    title: str
    details: str
    effort_days: int
    risk: str  # low | medium | high


class Decision(TypedDict):
    action: str    # approve | reject | changes | invalid
    feedback: str


class GraphState(TypedDict, total=False):
    # --- input ---
    requirements: str
    # --- generation ---
    strategy_index: int            # which alternative approach is being proposed
    feedback: str                  # human feedback to apply on the next generation
    recommendations: List[Recommendation]
    version: int                   # how many recommendation sets have been generated
    # --- error handling ---
    error: str
    error_retries: int
    max_error_retries: int
    # --- human review ---
    human_decision: Decision
    review_rounds: int             # number of reject / changes decisions so far
    max_review_rounds: int
    invalid_inputs: int
    # Reducers: these lists are appended to, never overwritten.
    decision_history: Annotated[List[dict], operator.add]
    trace: Annotated[List[str], operator.add]
    # --- outcome ---
    status: str                    # approved | rejected | failed
    reason: str
    final_report: str
