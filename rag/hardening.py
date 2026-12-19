"""
Production hardening helpers: query expansion (a fallback when nothing relevant is found), 'closest topics' for no-answer
replies, and the no-answer reason codes with their user-facing messages.

No-answer is a FEATURE, not an error: every refusal carries a machine-readable reason so a UI can react (suggest a rephrase,
widen a filter, escalate to a human) and so evaluation can count each failure type separately.
"""
import json
import re
from pathlib import Path

from .prompts import REFUSAL

REASONS = {
    "EMPTY_QUESTION": "Please ask a complete question.",
    "FILTER_EXCLUDED_ALL": "No documents match the selected filters.",
    "NOT_IN_SELECTED_SCOPE": REFUSAL + " It is not covered by the selected documents, but related content exists outside them.",
    "NO_RELEVANT_CONTEXT": REFUSAL + " Try rephrasing with terms the documents use, or ask about one of the closest topics.",
    "MODEL_DECLINED": REFUSAL + " I found related passages, but they do not contain the answer.",
}


def load_glossary(kb_dir: str) -> dict[str, list[str]]:
    try:
        raw = json.loads((Path(kb_dir) / "glossary.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return {k.lower(): [str(t) for t in v] for k, v in raw.items() if not k.startswith("_") and isinstance(v, list)}


def expand_query(question: str, glossary: dict[str, list[str]]) -> str:
    """Append the document vocabulary for every glossary phrase found in the question. The model still sees the ORIGINAL
    question; only the search query is widened. Returns the question unchanged when nothing matches."""
    q = question.lower()
    extra: list[str] = []
    for phrase, terms in glossary.items():
        if re.search(rf"\b{re.escape(phrase)}\b", q):
            extra += [t for t in terms if t.lower() not in q and t not in extra]
    return f"{question} {' '.join(extra)}" if extra else question


def closest_topics(hits, limit: int = 3) -> list[dict]:
    """What the knowledge base DOES cover near the question (file and section), for a refusal. Not an answer."""
    seen, out = set(), []
    for h in hits:
        c = h.chunk
        key = (c.filename, c.section)
        if key in seen:
            continue
        seen.add(key)
        out.append({"file": c.filename, "section": c.section, "page": c.page, "title": c.title,
                    "doc_type": c.meta.get("doc_type"), "score": round(h.vector_score, 3), "chunk_id": c.chunk_id})
        if len(out) == limit:
            break
    return out
