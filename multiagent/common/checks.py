"""Deterministic checks applied on top of the Reviewer's judgement (identical for both frameworks).

An LLM reviewer can miss things. These checks are cheap, exact, and force a 'revise' verdict when
a must-have requirement is unaccounted for or a citation was never retrieved.
"""
from __future__ import annotations

from .schemas import ResearchNotes, ReviewIssue, ReviewReport, Specification


def cited_sources(notes: ResearchNotes) -> set[str]:
    return {s.strip().strip("[]") for f in notes.findings for s in f.sources} | \
           {s.strip().strip("[]") for r in notes.recommendations for s in r.sources}


def programmatic_checks(spec: Specification, notes: ResearchNotes, retrieved: set[str]) -> dict:
    covered = {f.requirement_id for f in notes.findings}
    for r in notes.recommendations:
        covered.update(r.addresses)
    gap_text = " ".join(notes.gaps).lower()
    uncovered = [r.id for r in spec.requirements
                 if r.priority == "must" and r.id not in covered and r.id.lower() not in gap_text]
    unknown = sorted(s for s in cited_sources(notes) if s not in retrieved)
    return {"uncovered_must": uncovered, "unknown_sources": unknown}


def enforce_review(review: ReviewReport, checks: dict) -> ReviewReport:
    """Merge the hard checks into the LLM review. Never weakens a 'revise' verdict."""
    issues = list(review.issues)
    for rid in checks["uncovered_must"]:
        issues.append(ReviewIssue(severity="blocker", requirement_id=rid,
                                  description=f"Must-have requirement {rid} is not addressed by any finding or "
                                              "recommendation and is not listed in gaps. [automatic check]"))
    for s in checks["unknown_sources"]:
        issues.append(ReviewIssue(severity="major", description=f"Cited source {s} was never retrieved. "
                                                                 "[automatic check]"))
    verdict = "revise" if (checks["uncovered_must"] or checks["unknown_sources"]) else review.verdict
    return review.model_copy(update={"verdict": verdict, "issues": issues,
                                     "score": min(review.score, 6) if verdict == "revise" else review.score})
