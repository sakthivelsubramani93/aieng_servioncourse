"""Knowledge-base loading + sentence-aware chunking."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import DATA_DIR
from .text import split_sentences


@dataclass
class Chunk:
    doc_id: str
    chunk_id: str
    title: str
    text: str
    score: float = 0.0
    meta: dict = field(default_factory=dict)


def load_kb(path: str | Path | None = None) -> list[dict]:
    return json.loads(Path(path or DATA_DIR / "kb.json").read_text())


def load_golden(path: str | Path | None = None) -> list[dict]:
    return json.loads(Path(path or DATA_DIR / "golden_dataset.json").read_text())


def chunk_docs(docs: list[dict], chunk_words: int = 60, overlap_sentences: int = 1) -> list[Chunk]:
    """Group consecutive sentences until `chunk_words` is reached; carry `overlap_sentences` into the next chunk."""
    chunks: list[Chunk] = []
    for doc in docs:
        sents = split_sentences(doc["text"])
        cur: list[str] = []
        n = 0

        def flush():
            nonlocal cur
            if cur:
                chunks.append(Chunk(doc["id"], f"{doc['id']}#{len([c for c in chunks if c.doc_id == doc['id']])}", doc["title"], " ".join(cur)))

        for s in sents:
            w = len(s.split())
            if cur and sum(len(x.split()) for x in cur) + w > chunk_words:
                flush()
                cur = cur[-overlap_sentences:] if overlap_sentences > 0 else []
            cur.append(s)
        flush()
    return chunks
