"""ONE definition of roles and task instructions, used by both frameworks.

CrewAI reads role/goal/backstory directly and uses `context=` for handoffs.
LangGraph builds a system prompt from the same fields and passes artifacts through graph state.
"""
from __future__ import annotations

import json

ROLES = {
    "analyst": {
        "role": "Requirement Analyst",
        "goal": "Turn a messy user request into a precise, structured specification without inventing anything.",
        "backstory": ("You are a senior business analyst who has written hundreds of integration specifications. "
                      "You separate stated requirements from assumptions and always surface open questions."),
    },
    "researcher": {
        "role": "Technical Researcher",
        "goal": ("Find what the documentation says about each requirement and propose an implementation approach "
                 "that is backed by cited sources."),
        "backstory": ("You are a solutions engineer who never states a product fact without a source. You search the "
                      "docs, notice when documents conflict, and say plainly when something is not documented."),
    },
    "reviewer": {
        "role": "Solution Reviewer",
        "goal": ("Decide whether the proposed solution is complete, accurate and aligned with the requirements, "
                 "and say exactly what must be fixed."),
        "backstory": ("You are a meticulous principal engineer doing design review. You check every must-have "
                      "requirement, verify claims against cited sources, and check numbers and constraints."),
    },
}

TASKS = {
    "analyst": {
        "description": (
            "Analyse the user's request and produce a structured Specification.\n\n"
            "User request:\n{request}\n\n"
            "Rules:\n"
            "- One requirement per stated need, with ids R1, R2, ... Use category volume, region, budget, sla, "
            "feature, security, support, team or other.\n"
            "- Mark priority must / should / nice from the user's wording.\n"
            "- Put derived limits (for example the budget ceiling) in constraints and anything you had to assume "
            "in assumptions.\n"
            "- Put missing information in open_questions. Never invent requirements."),
        "expected_output": "A Specification JSON object.",
    },
    "researcher": {
        "description": (
            "Research the product documentation for the Specification and propose an implementation approach.\n\n"
            "Rules:\n"
            "- Use the search_documents tool: one search per requirement or topic. Search again with different "
            "words if a result is empty. Use the calculate tool for any arithmetic.\n"
            "- Every finding and recommendation must cite sources in the form file.md#section, copied exactly from "
            "tool results. Never cite anything you did not retrieve.\n"
            "- If documents conflict, prefer the most recently updated one and say that the older one is superseded.\n"
            "- Use exact numbers from the sources and show arithmetic in the detail text.\n"
            "- Requirements the documentation does not cover go in gaps. Do not guess.\n"
            "- Recommendations are concrete implementation steps (what to configure, which pattern to use) and list "
            "the requirement ids they address."),
        "expected_output": "A ResearchNotes JSON object.",
    },
    "reviewer": {
        "description": (
            "Review the research and recommendations against the Specification.\n\n"
            "Check:\n"
            "1. Completeness: every must-have requirement is addressed by a finding or recommendation, or is "
            "listed in gaps.\n"
            "2. Accuracy: each claim is supported by its cited source (read a source with the lookup_source tool "
            "or the evidence provided) and numbers and arithmetic are correct.\n"
            "3. Alignment: the recommendations satisfy the constraints (budget, region, SLA, volume).\n\n"
            "Verdict 'approve' only if no blocker or major issue remains. Otherwise verdict 'revise' and list each "
            "issue with its severity, the requirement id when relevant, and what must change. Score 0-10."),
        "expected_output": "A ReviewReport JSON object.",
    },
}


def system_prompt(key: str) -> str:
    r = ROLES[key]
    return f"You are the {r['role']}. {r['backstory']}\nYour goal: {r['goal']}"


def format_issues(review) -> str:
    return "\n".join(f"- [{i.severity}] {('(' + i.requirement_id + ') ') if i.requirement_id else ''}{i.description}"
                     for i in review.issues) or "- (no specific issues listed)"


def revision_block(feedback: str | None, previous_notes) -> str:
    """Text appended to the researcher's task on a revision round (identical in both frameworks)."""
    if not feedback:
        return ""
    prev = previous_notes.model_dump_json() if previous_notes is not None else "(none)"
    return ("\n\nThis is a REVISION. The reviewer rejected your previous notes with these issues:\n"
            f"{feedback}\n\nYour previous notes (fix the problems, keep what was correct):\n{prev}")


def spec_json(spec) -> str:
    return spec.model_dump_json() if spec is not None else ""
