"""Tiny dependency-free text helpers shared by retriever, generator and metrics."""
from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was", "were", "be", "by",
    "at", "as", "it", "its", "this", "that", "these", "those", "what", "which", "who", "when", "how", "does", "do",
    "did", "can", "will", "would", "should", "many", "much", "after", "than", "then", "if", "so", "from", "has",
    "have", "had", "me", "my", "our", "we", "you", "your", "their", "there", "per", "any", "also", "please",
    "tell", "show", "give",
}


def stem(word: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            return word[: -len(suf)]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase word/number tokens (keeps decimals like 99.9 and 0.65)."""
    return re.findall(r"\d+(?:\.\d+)?|[a-z]+", text.lower())


def content_terms(text: str) -> list[str]:
    return [stem(t) for t in tokenize(text) if t not in STOPWORDS]


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()
