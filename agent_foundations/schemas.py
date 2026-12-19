"""Pydantic contracts: parsed requirements, the plan, and the agent's per-step action."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class Requirement(BaseModel):
    id: str
    category: Literal["volume", "region", "budget", "sla", "feature", "security", "support", "team", "other"]
    description: str
    value: Optional[str] = None
    priority: Literal["must", "should", "nice"] = "should"


class ParsedRequirements(BaseModel):
    summary: str = Field(max_length=300)
    requirements: list[Requirement] = Field(min_length=1)
    open_questions: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    steps: list[str] = Field(min_length=1, max_length=6)


class AgentStep(BaseModel):
    """One turn of the agent loop: think, then pick exactly one action."""
    thought: str = Field(max_length=600)
    action: str
    args: dict[str, Any] = Field(default_factory=dict)
