import json
import pytest
from pydantic import ValidationError

from multiagent import scenario as sc
from multiagent.common import (OllamaClient, ResearchNotes, ReviewReport, RunContext, StructuredOutputError,
                               build_report, enforce_review, programmatic_checks, safe_calculate, structured)
from multiagent.common.mock_server import ScriptedServer
from multiagent.common.roles import ROLES, TASKS, format_issues, revision_block, system_prompt
from multiagent.common.types import HandoffEvent, RunResult


def test_scenario_objects_are_valid_and_cites_exist(retriever):
    known = {c.cite for c in retriever.chunks}
    for notes in (sc.NOTES_V1, sc.NOTES_V2):
        cites = {s for f in notes.findings for s in f.sources} | {s for r in notes.recommendations for s in r.sources}
        assert cites <= known


def test_schemas_reject_bad_data():
    with pytest.raises(ValidationError):
        ReviewReport(verdict="maybe", score=5, summary="x")
    with pytest.raises(ValidationError):
        ReviewReport(verdict="approve", score=11, summary="x")
    with pytest.raises(ValidationError):
        ResearchNotes(findings=[], recommendations=[])


def test_checks_flag_uncovered_must_and_unknown_sources():
    checks = programmatic_checks(sc.SPEC, sc.NOTES_V1, retrieved={sc.PRICING, sc.OVERAGE, sc.RESIDENCY, sc.BATCHING})
    assert checks == {"uncovered_must": ["R3"], "unknown_sources": []}
    checks = programmatic_checks(sc.SPEC, sc.NOTES_V2, retrieved={sc.PRICING})
    assert checks["uncovered_must"] == [] and sc.SIGNATURES in checks["unknown_sources"]


def test_gap_listing_counts_as_accounted_for():
    notes = sc.NOTES_V1.model_copy(update={"gaps": ["R3: webhooks not documented"]})
    assert programmatic_checks(sc.SPEC, notes, {sc.PRICING, sc.OVERAGE, sc.RESIDENCY, sc.BATCHING})["uncovered_must"] == []


def test_enforce_review_overrides_approve_but_never_weakens_revise():
    forced = enforce_review(sc.REVIEW_V1, {"uncovered_must": ["R3"], "unknown_sources": []})
    assert forced.verdict == "revise" and forced.score <= 6 and forced.issues[-1].severity == "blocker"
    clean = enforce_review(sc.REVIEW_V1, {"uncovered_must": [], "unknown_sources": []})
    assert clean.verdict == "approve"
    rev = sc.REVIEW_V1.model_copy(update={"verdict": "revise"})
    assert enforce_review(rev, {"uncovered_must": [], "unknown_sources": []}).verdict == "revise"


def test_roles_and_tasks_are_defined_once_for_three_roles():
    assert set(ROLES) == set(TASKS) == {"analyst", "researcher", "reviewer"}
    assert "{request}" in TASKS["analyst"]["description"]
    assert "Technical Researcher" in system_prompt("researcher")


def test_revision_block_contains_feedback_and_previous_notes():
    assert revision_block("", None) == ""
    text = revision_block("- [blocker] (R3) missing", sc.NOTES_V1)
    assert "REVISION" in text and "(R3) missing" in text and "findings" in text
    assert "[major]" in format_issues(ReviewReport(verdict="revise", score=3, summary="s", issues=[
        {"severity": "major", "description": "d"}]))


def test_tools():
    assert safe_calculate("29 + (50000 * 30 - 500000) / 1000 * 0.08") == "109.0"
    assert safe_calculate("2 ** 9").startswith("ERROR") and safe_calculate("__import__('os')").startswith("ERROR")


def test_run_context_tracks_retrieved_sources(retriever):
    ctx = RunContext(retriever)
    out = ctx.search("data residency regions")
    assert "07_security_compliance.md#data-residency" in out and "07_security_compliance.md#data-residency" in ctx.retrieved
    assert ctx.lookup("nope.md#x").startswith("ERROR")
    assert "Bearer" in ctx.lookup("01_getting_started.md#api-keys-and-authentication")
    assert "No relevant" in ctx.search("xylophone quantum zebra")


def test_structured_repairs_invalid_then_validates(server, client):
    server.script("not json", '{"verdict": "approve", "score": 99, "summary": "x"}', sc.REVIEW_V1.model_dump_json())
    out = structured(client, "sys", "user", ReviewReport)
    assert out.verdict == "approve" and len(server.requests) == 3
    assert "score" in json.dumps(server.requests[2][1]["messages"])       # validation error fed back


def test_structured_gives_up_after_max_attempts(server, client):
    server.script("a", "b", "c")
    with pytest.raises(StructuredOutputError):
        structured(client, "sys", "user", ReviewReport)


def test_structured_semantic_validator_triggers_retry(server, client):
    server.script(sc.REVIEW_V1.model_dump_json(), sc.REVIEW_V2.model_dump_json())
    out = structured(client, "s", "u", ReviewReport, validator=lambda r: "need minor issue" if not r.issues else None)
    assert out.issues and len(server.requests) == 2


def test_report_has_all_sections():
    r = RunResult("X", "m", "req", "approved", 1, sc.SPEC, sc.NOTES_V2, sc.REVIEW_V2,
                  [HandoffEvent(1, "A", "B", "Specification", "s")], llm_calls=3, prompt_tokens=10, completion_tokens=5)
    md = build_report(r)
    for heading in ["# Implementation recommendations", "## Requirements", "## Recommendations", "## Evidence",
                    "## Review", "## Handoff trace", "## Run metrics"]:
        assert heading in md
    assert "`10_integration_patterns.md#webhook-handler-checklist`" in md
