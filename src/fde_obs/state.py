"""Shared LangGraph state. Reducers let parallel/sequential nodes merge telemetry safely."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from .metrics import merge_dicts


class WorkflowState(TypedDict, total=False):
    requirement: str
    scenario: str  # none | tool_error | timeout | flaky | llm_error
    analysis: str
    context: list
    retrieval_status: str  # ok | degraded
    design: str
    review: str
    timings: Annotated[dict, merge_dicts]  # stage -> seconds
    usage: Annotated[dict, merge_dicts]  # stage -> tokens / cost
    errors: Annotated[list, operator.add]
