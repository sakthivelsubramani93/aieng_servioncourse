"""Small text helpers shared by chunking, keyword search, the grounding checker and the offline generator."""
import re

STOPWORDS = set("""a an the is are was were be been being to of in on for and or if it its this that these those i you we they my
your our their can could do does did how what when where which who whom will would should shall may might about with from at by as
not no me us there so than then also any have has had why get got please help tell give""".split())


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def content_tokens(text: str) -> list[str]:
    """Lower-cased, stopword-free, lightly stemmed tokens. Numbers are kept (they matter in policy questions)."""
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?!\[\d)|\n+")


def sentences(text: str) -> list[str]:
    """Split into sentences or lines. A citation like [1] after a full stop stays attached to its sentence."""
    return [s.strip() for s in _SENT_SPLIT.split(text) if s and s.strip()]


def estimate_tokens(text: str) -> int:
    """Rough LLM token count (about 4 characters per token). Good enough for budgeting, not for billing."""
    return max(1, len(text) // 4)
