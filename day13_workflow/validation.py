"""Rule-based validator: relevance, completeness, grounding (citations) and length."""
import re
from typing import List

from day13_workflow.config import MIN_COVERAGE, MIN_DOC_SCORE, MIN_WORDS
from day13_workflow.state import Document, ValidationResult
from day13_workflow.text_utils import stem, stems, tokenize

CITATION_RE = re.compile(r"\[(kb-[a-z0-9\-]+)\]")


def validate_draft(
    draft: str,
    topics: List[str],
    documents: List[Document],
    min_coverage: float = MIN_COVERAGE,
    min_words: int = MIN_WORDS,
    min_doc_score: float = MIN_DOC_SCORE,
) -> ValidationResult:
    issues: List[str] = []
    checks = {"relevance": True, "completeness": True, "grounding": True, "length": True}

    # 1) Relevance - did retrieval find something that actually matches the request?
    if not documents:
        issues.append("Relevance: no relevant documents were retrieved.")
        checks["relevance"] = False
    elif max(d["score"] for d in documents) < min_doc_score:
        issues.append("Relevance: retrieved documents match the request only weakly.")
        checks["relevance"] = False

    # 2) Completeness - does the draft mention every required topic?
    draft_stems = set(stems(draft))
    missing = [t for t in topics if stem(t) not in draft_stems]
    coverage = 1.0 - (len(missing) / len(topics)) if topics else 1.0
    if coverage < min_coverage - 1e-9:
        issues.append(f"Completeness: draft does not cover: {', '.join(missing)}.")
        checks["completeness"] = False

    # 3) Grounding - claims must cite sources that were really retrieved
    cited = set(CITATION_RE.findall(draft))
    known = {d["id"] for d in documents}
    if not cited:
        issues.append("Grounding: draft contains no source citations.")
        checks["grounding"] = False
    else:
        unknown = sorted(cited - known)
        if unknown:
            issues.append(f"Grounding: draft cites unknown sources: {', '.join(unknown)}.")
            checks["grounding"] = False
    bullets = [line for line in draft.splitlines() if line.strip().startswith("-")]
    uncited = [b for b in bullets if not CITATION_RE.search(b)]
    if uncited:
        issues.append(f"Grounding: {len(uncited)} statement(s) have no citation.")
        checks["grounding"] = False

    # 4) Length
    if len(tokenize(draft)) < min_words:
        issues.append(f"Length: draft is shorter than {min_words} words.")
        checks["length"] = False

    weights = {"relevance": 0.2, "completeness": 0.4, "grounding": 0.3, "length": 0.1}
    score = round(sum(w for name, w in weights.items() if checks[name]), 2)
    return ValidationResult(passed=not issues, score=score, issues=issues, missing_topics=missing)
