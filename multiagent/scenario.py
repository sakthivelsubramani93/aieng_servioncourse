"""A scripted scenario used by the offline demo and the tests.

The model replies below are WRITTEN BY THE REPO AUTHOR (not produced by an LLM). Everything else that runs
around them is real: the framework, tools, retrieval, validation, guardrails, checks and handoffs.

Story: the Researcher's first notes forget the webhook requirement (R3). The scripted Reviewer approves them
anyway (an LLM can miss things), the automatic coverage check overrides that to 'revise', the Researcher
fixes it in round 2, and the Reviewer approves.
"""
from __future__ import annotations

from .common.mock_server import ToolCall
from .common.schemas import (Finding, Recommendation, Requirement, ResearchNotes, ReviewIssue, ReviewReport,
                             SearchPlan, Specification)

SAMPLE_REQUEST = ("We're building an order-sync integration that will make about 50,000 API calls per day. Our data "
                  "must stay in the EU, we need webhooks, and our budget is $150 per month for 1 developer. "
                  "What should we implement on Zentrix Cloud?")

PRICING = "02_pricing_plans.md#plan-overview"
OVERAGE = "02_pricing_plans.md#overage-and-upgrades"
RESIDENCY = "07_security_compliance.md#data-residency"
BATCHING = "10_integration_patterns.md#batching-and-client-side-throttling"
SIGNATURES = "06_webhooks.md#verifying-signatures"
CHANGELOG = "04_changelog.md#2026-09-15-rate-limit-and-webhook-updates"
HANDLER = "10_integration_patterns.md#webhook-handler-checklist"

CALC = "29 + (50000 * 30 - 500000) / 1000 * 0.08"

SPEC = Specification(
    project_title="Order-sync integration with Zentrix Cloud",
    summary="Integrate at about 50,000 API calls per day with EU data residency and webhooks within $150 per month for one developer.",
    requirements=[
        Requirement(id="R1", category="volume", description="About 50,000 API requests per day", value="50000", priority="must"),
        Requirement(id="R2", category="region", description="Data must stay in the EU", value="eu-west", priority="must"),
        Requirement(id="R3", category="feature", description="Webhook support", priority="must"),
        Requirement(id="R4", category="budget", description="Budget of $150 per month", value="150", priority="must"),
        Requirement(id="R5", category="team", description="1 developer", value="1", priority="should"),
    ],
    constraints=["Total monthly cost must not exceed $150"],
    assumptions=["A month has 30 days", "EU means the eu-west region"],
    open_questions=["Peak requests per minute are not stated"])

_F_R1 = Finding(requirement_id="R1", sources=[PRICING, OVERAGE],
                finding="Pro includes 500,000 requests per month. 50,000 per day is about 1,500,000 per month, so about 1,000,000 are billed as overage at $0.08 per 1,000.")
_F_R2 = Finding(requirement_id="R2", sources=[RESIDENCY], finding="eu-west is an available storage region and data stays in the chosen region.")
_F_R4 = Finding(requirement_id="R4", sources=[PRICING, OVERAGE],
                finding="Pro is $29 per user per month. 29 + (1,000,000 / 1,000 x 0.08) = $109 per month, within the $150 budget.")
_F_R3 = Finding(requirement_id="R3", sources=[SIGNATURES, CHANGELOG],
                finding="Webhooks are supported and signed with X-Zentrix-Signature (HMAC-SHA256). Retries were raised from 5 to 8 attempts on 2026-09-15; the older webhook page is superseded.")
_REC_PLAN = Recommendation(title="Choose Pro in the eu-west region", addresses=["R1", "R2", "R4", "R5"], sources=[PRICING, RESIDENCY],
                           detail="Create the project in eu-west on the Pro plan (1 seat). Expected cost is about $109 per month including overage.")
_REC_BATCH = Recommendation(title="Batch calls through the bulk endpoint", addresses=["R1", "R4"], sources=[BATCHING],
                            detail="The bulk endpoint takes up to 100 items per request and counts as one request, which can remove most of the overage cost.")
_REC_HOOK = Recommendation(title="Build an idempotent, signed webhook handler", addresses=["R3"], sources=[HANDLER, SIGNATURES],
                           detail="Verify X-Zentrix-Signature, answer 2xx within 10 seconds, process from a queue and de-duplicate by event id.")

NOTES_V1 = ResearchNotes(findings=[_F_R1, _F_R2, _F_R4], recommendations=[_REC_PLAN, _REC_BATCH], gaps=[])
NOTES_V2 = ResearchNotes(findings=[_F_R1, _F_R2, _F_R3, _F_R4], recommendations=[_REC_PLAN, _REC_BATCH, _REC_HOOK], gaps=[])

REVIEW_V1 = ReviewReport(verdict="approve", score=9, summary="Cost and region check out.", issues=[])
REVIEW_V2 = ReviewReport(verdict="approve", score=9, issues=[
    ReviewIssue(severity="minor", description="Peak requests per minute is still unknown; confirm it stays under the Pro rate limit.")],
    summary="All must-have requirements are covered with retrieved sources; arithmetic is correct.")

PLAN_V1 = SearchPlan(queries=["Pro plan price included requests seats", "data residency regions", "bulk endpoint batching quota"],
                     calculations=[CALC])
PLAN_V2 = SearchPlan(queries=["webhook delivery signature retry attempts", "webhook handler checklist idempotent"], calculations=[])


def _j(m) -> str:
    return m.model_dump_json()


def crewai_script() -> list:
    """Replies in the order CrewAI will ask for them (OpenAI-compatible wire format)."""
    return [
        _j(SPEC),                                                                   # analyst
        ToolCall("search_documents", {"query": "Pro plan price included requests seats"}),   # researcher round 1
        ToolCall("search_documents", {"query": "data residency regions"}),
        ToolCall("search_documents", {"query": "bulk endpoint batching quota"}),
        ToolCall("calculate", {"expression": CALC}),
        _j(NOTES_V1),
        _j(REVIEW_V1),                                                              # reviewer round 1
        ToolCall("search_documents", {"query": "webhook delivery signature retry attempts"}),   # researcher round 2
        ToolCall("search_documents", {"query": "webhook handler checklist idempotent"}),
        _j(NOTES_V2),
        _j(REVIEW_V2),                                                              # reviewer round 2
    ]


def langgraph_script() -> list:
    """Replies in the order the LangGraph nodes ask for them (Ollama /api/chat wire format)."""
    return [_j(SPEC), _j(PLAN_V1), _j(NOTES_V1), _j(REVIEW_V1), _j(PLAN_V2), _j(NOTES_V2), _j(REVIEW_V2)]
