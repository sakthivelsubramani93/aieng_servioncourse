"""The contracts between agents. Both frameworks use these exact models, so the handoffs are identical."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Priority = Literal["must", "should", "nice"]


class Requirement(BaseModel):
    id: str = Field(description="R1, R2, ...")
    category: Literal["volume", "region", "budget", "sla", "feature", "security", "support", "team", "other"]
    description: str
    value: Optional[str] = None
    priority: Priority = "should"


class Specification(BaseModel):
    """Agent 1 output (Requirement Analyst)."""
    project_title: str = Field(max_length=120)
    summary: str = Field(max_length=300)
    requirements: list[Requirement] = Field(min_length=1)
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    requirement_id: str
    finding: str
    sources: list[str] = Field(min_length=1, description="file.md#section tags copied from search results")


class Recommendation(BaseModel):
    title: str = Field(max_length=120)
    detail: str
    addresses: list[str] = Field(default_factory=list, description="requirement ids this step satisfies")
    sources: list[str] = Field(min_length=1)


class ResearchNotes(BaseModel):
    """Agent 2 output (Technical Researcher)."""
    findings: list[Finding] = Field(min_length=1)
    recommendations: list[Recommendation] = Field(min_length=1)
    gaps: list[str] = Field(default_factory=list, description="requirements the documentation does not cover")


class ReviewIssue(BaseModel):
    severity: Literal["blocker", "major", "minor"]
    requirement_id: Optional[str] = None
    description: str


class ReviewReport(BaseModel):
    """Agent 3 output (Solution Reviewer)."""
    verdict: Literal["approve", "revise"]
    score: int = Field(ge=0, le=10)
    summary: str = Field(max_length=400)
    issues: list[ReviewIssue] = Field(default_factory=list)


class SearchPlan(BaseModel):
    """Used by the LangGraph researcher node to decide what to retrieve before synthesising."""
    queries: list[str] = Field(min_length=1, max_length=6)
    calculations: list[str] = Field(default_factory=list, max_length=4)
