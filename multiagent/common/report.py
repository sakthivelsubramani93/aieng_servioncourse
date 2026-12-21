"""Consolidated output: one Markdown report built deterministically from the three agent outputs."""
from __future__ import annotations

from .types import RunResult


def _cites(sources) -> str:
    return ", ".join(f"`{s}`" for s in sources)


def build_report(r: RunResult) -> str:
    spec, notes, review = r.spec, r.notes, r.review
    out = [f"# Implementation recommendations: {spec.project_title}", "",
           f"*Framework: **{r.framework}** | model: `{r.model}` | status: **{r.status}** | "
           f"revision rounds: {r.revisions}*", "", "## Summary", spec.summary, "",
           "## Requirements", "", "| ID | Category | Requirement | Priority |", "|---|---|---|---|"]
    out += [f"| {q.id} | {q.category} | {q.description} | {q.priority} |" for q in spec.requirements]
    if spec.constraints:
        out += ["", "**Constraints:** " + "; ".join(spec.constraints)]
    if spec.assumptions:
        out += ["", "**Assumptions:** " + "; ".join(spec.assumptions)]
    out += ["", "## Recommendations", ""]
    for i, rec in enumerate(notes.recommendations, 1):
        addr = f" (addresses {', '.join(rec.addresses)})" if rec.addresses else ""
        out += [f"{i}. **{rec.title}**{addr}  ", f"   {rec.detail}  ", f"   Sources: {_cites(rec.sources)}"]
    out += ["", "## Evidence", "", "| Requirement | Finding | Sources |", "|---|---|---|"]
    out += [f"| {f.requirement_id} | {f.finding} | {_cites(f.sources)} |" for f in notes.findings]
    if notes.gaps or spec.open_questions:
        out += ["", "## Gaps and open questions"]
        out += [f"- Not documented: {g}" for g in notes.gaps] + [f"- Open question: {q}" for q in spec.open_questions]
    out += ["", "## Review", "", f"**Verdict: {review.verdict}** (score {review.score}/10). {review.summary}"]
    if review.issues:
        out += [""] + [f"- [{i.severity}]{(' ' + i.requirement_id) if i.requirement_id else ''}: {i.description}"
                       for i in review.issues]
    out += ["", "## Handoff trace", "", "| # | From | To | Artifact | Summary |", "|---|---|---|---|---|"]
    out += [f"| {e.seq} | {e.from_role} | {e.to_role} | {e.artifact} | {e.summary} |" for e in r.events]
    out += ["", "## Run metrics", "",
            f"LLM calls: {r.llm_calls} | tokens in/out: {r.prompt_tokens}/{r.completion_tokens} | "
            f"time: {r.latency_s:.1f}s"]
    for w in r.warnings:
        out.append(f"\n> Warning: {w}")
    return "\n".join(out) + "\n"
