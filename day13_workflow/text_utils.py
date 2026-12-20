"""Small, dependency-free text helpers (tokenising, light stemming, topic extraction)."""
import re
from typing import List

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of", "in", "on", "for",
    "with", "and", "or", "how", "what", "why", "when", "which", "who", "do", "does", "did",
    "can", "could", "should", "would", "please", "explain", "describe", "tell", "me", "about",
    "work", "works", "together", "it", "its", "this", "that", "these", "those", "as", "by",
    "at", "from", "into", "there", "here", "you", "we", "my", "your", "our", "give", "show",
    "use", "using", "used", "between", "vs", "versus", "hello", "has", "have", "not", "but",
}

# Words that appear in almost every question about this domain; they are not useful as "required topics".
GENERIC_TERMS = {"langgraph", "workflow", "workflows", "ai"}


def tokenize(text: str) -> List[str]:
    """Lower-case alphanumeric tokens."""
    return re.findall(r"[a-z0-9]+", text.lower())


def stem(word: str) -> str:
    """A tiny stemmer so that edge/edges, node/nodes and route/routing all match each other."""
    w = word.lower()
    for suffix in ("ing", "ed", "s"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            if suffix == "s" and w.endswith("ss"):
                break
            w = w[: -len(suffix)]
            break
    if w.endswith("e") and len(w) > 3:
        w = w[:-1]
    return w


def stems(text: str) -> List[str]:
    return [stem(t) for t in tokenize(text)]


def extract_topics(text: str, max_topics: int = 6) -> List[str]:
    """Pick the meaningful words of a request. These become the 'requirements' the answer must cover."""
    seen = set()
    topics: List[str] = []
    for tok in tokenize(text):
        if len(tok) < 3 or tok in STOPWORDS or tok in GENERIC_TERMS:
            continue
        s = stem(tok)
        if s in seen:
            continue
        seen.add(s)
        topics.append(tok)
        if len(topics) == max_topics:
            break
    return topics


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", text.strip())[0]
