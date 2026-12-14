"""Example output schemas (Pydantic). Constraints here ARE the validation rules."""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class SupportTicket(BaseModel):
    customer_name: str
    category: Literal["billing", "technical", "account", "other"]
    priority: Priority
    issue_summary: str = Field(max_length=200)
    needs_human: bool


class SentimentResult(BaseModel):
    label: Literal["positive", "negative", "mixed", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    key_phrases: list[str] = Field(max_length=5)


class ActionItem(BaseModel):
    owner: str
    task: str
    due: Optional[str] = None


class MeetingNotes(BaseModel):
    summary: str = Field(max_length=300)
    action_items: list[ActionItem]
