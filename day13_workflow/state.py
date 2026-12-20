"""Shared state that flows through the graph.

IMPORTANT LangGraph rule: a node name may not be the same as a state key.
That is why the node called ``draft`` writes to the key ``draft_text``.
"""
import operator
from typing import Annotated, List, TypedDict


class Document(TypedDict):
    id: str
    title: str
    text: str
    score: float


class ValidationResult(TypedDict):
    passed: bool
    score: float
    issues: List[str]
    missing_topics: List[str]


class GraphState(TypedDict, total=False):
    # --- intake ---
    query: str                 # the user's request
    topics: List[str]          # requirements extracted from the request
    # --- retrieval controls ---
    top_k: int                 # how many documents to fetch (grows on every retry)
    boost_topics: List[str]    # topics that were missing last time -> weighted higher in retrieval
    documents: List[Document]  # retrieved knowledge
    # --- drafting / validation ---
    draft_text: str
    validation: ValidationResult
    feedback: str              # validator issues handed back to the drafter on retry
    # --- loop control ---
    attempts: int
    max_attempts: int
    # --- outputs ---
    final_answer: str
    status: str                # "success" | "fallback" | "needs_clarification"
    # Reducer: every node APPENDS to the trace instead of overwriting it.
    trace: Annotated[List[str], operator.add]
