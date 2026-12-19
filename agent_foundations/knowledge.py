"""Load markdown documents and split them into retrievable chunks with metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Chunk:
    id: str
    source: str          # file name
    title: str           # document title
    section: str         # section heading
    text: str
    updated: str         # ISO date from front matter ('' if missing)

    @property
    def cite(self) -> str:
        """Stable citation tag the model is asked to use, e.g. 03_rate_limits.md#limits-per-plan"""
        return f"{self.source}#{slugify(self.section)}"

    def indexed_text(self) -> str:
        return f"{self.title}. {self.section}. {self.text}"


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def parse_front_matter(raw: str) -> tuple[dict, str]:
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            meta = {}
            for line in parts[1].strip().splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
            return meta, parts[2].lstrip("\n")
    return {}, raw


def _split_long(text: str, max_words: int, overlap_sentences: int) -> list[str]:
    if len(text.split()) <= max_words:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    pieces, cur = [], []
    for s in sentences:
        if cur and len(" ".join(cur + [s]).split()) > max_words:
            pieces.append(" ".join(cur))
            cur = cur[-overlap_sentences:] if overlap_sentences else []
        cur.append(s)
    if cur:
        pieces.append(" ".join(cur))
    return pieces


def chunk_markdown(source: str, raw: str, max_words: int = 160, overlap_sentences: int = 1) -> list[Chunk]:
    meta, body = parse_front_matter(raw)
    title = meta.get("title") or source
    updated = meta.get("updated", "")
    chunks: list[Chunk] = []
    sections = re.split(r"^##\s+", body, flags=re.M)[1:]       # text before first '##' is just the H1
    for sec in sections:
        heading, _, text = sec.partition("\n")
        text = text.strip()
        if not text:
            continue
        for i, piece in enumerate(_split_long(text, max_words, overlap_sentences)):
            cid = f"{source}::{slugify(heading)}::{i}"
            chunks.append(Chunk(cid, source, title, heading.strip(), piece, updated))
    return chunks


def load_chunks(directory: str | Path, **kw) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(Path(directory).glob("*.md")):
        chunks.extend(chunk_markdown(path.name, path.read_text(encoding="utf-8"), **kw))
    return chunks
