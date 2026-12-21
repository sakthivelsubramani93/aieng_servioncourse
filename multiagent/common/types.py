"""Result and trace types shared by both implementations."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class HandoffEvent:
    seq: int
    from_role: str
    to_role: str
    artifact: str       # e.g. Specification, ResearchNotes, ReviewReport
    summary: str


@dataclass
class RunResult:
    framework: str
    model: str
    request: str
    status: str                      # approved | needs_human_review
    revisions: int
    spec: object
    notes: object
    review: object
    events: list = field(default_factory=list)
    report_md: str = ""
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        for k in ("spec", "notes", "review"):
            d[k] = getattr(self, k).model_dump() if getattr(self, k) is not None else None
        d.pop("report_md")
        return d


def summarize_spec(spec) -> str:
    must = sum(1 for r in spec.requirements if r.priority == "must")
    return (f"{len(spec.requirements)} requirements ({must} must), {len(spec.constraints)} constraints, "
            f"{len(spec.open_questions)} open questions")


def summarize_notes(notes) -> str:
    cites = {s for f in notes.findings for s in f.sources} | {s for r in notes.recommendations for s in r.sources}
    return (f"{len(notes.findings)} findings, {len(notes.recommendations)} recommendations, "
            f"{len(cites)} distinct sources, {len(notes.gaps)} gaps")


def summarize_review(review) -> str:
    return f"verdict={review.verdict}, score={review.score}/10, {len(review.issues)} issues"
