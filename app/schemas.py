"""The UI/API contract."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RequirementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class Needs(BaseModel):
    channels: list[str] = []
    features: list[str] = []
    integrations: list[str] = []
    unsupported: list[str] = []
    agents: int | None = None


class Recommendation(BaseModel):
    area: str
    text: str
    sources: list[str]


class AssistantResponse(BaseModel):
    session_id: str
    request_id: str
    status: Literal["needs_input", "draft_ready", "partial", "unavailable"]
    needs: Needs
    questions: list[str] = []
    recommendations: list[Recommendation] = []
    checklist: list[str] = []
    warnings: list[str] = []
    summary: str = ""
