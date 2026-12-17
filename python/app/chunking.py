"""
Step 2 of ingestion: split text into chunks.

Why chunk? Embedding a whole document blurs everything into one vector, and a prompt can't hold it all.
Chunks of ~800 characters keep one idea each, so retrieval can return exactly the relevant passage.

Strategy (kept simple so the C# version can mirror it exactly):
  1. Split by markdown headings, so every chunk knows which section it came from.
  2. Inside a section, pack whole paragraphs up to `size` characters; very long paragraphs split by sentence.
  3. Overlap: each new chunk starts with the last ~`overlap` characters of the previous one, so a fact that
     straddles a boundary still appears intact in at least one chunk.
"""
import re
from dataclasses import dataclass

HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*\S)\s*$")
MIN_CHUNK_CHARS = 15


@dataclass
class Chunk:
    index: int
    heading: str
    text: str

    @property
    def embed_text(self) -> str:
        """Text that gets embedded: the heading is prepended so 'Remote work' context isn't lost."""
        return f"{self.heading}\n{self.text}" if self.heading else self.text


def split_sections(text: str) -> list[tuple[str, str]]:
    sections, heading, buf = [], "", []
    for line in text.splitlines():
        m = HEADING.match(line)
        if m:
            if "".join(buf).strip():
                sections.append((heading, "\n".join(buf)))
            heading, buf = m.group(2).strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        sections.append((heading, "\n".join(buf)))
    return sections


def split_long(paragraph: str, size: int) -> list[str]:
    out, cur = [], ""
    for sent in re.split(r"(?<=[.!?])\s+", paragraph):
        if len(sent) > size:                               # a single huge sentence: split on words
            if cur:
                out.append(cur)
                cur = ""
            w = ""
            for word in sent.split():
                if w and len(w) + 1 + len(word) > size:
                    out.append(w)
                    w = word
                else:
                    w = f"{w} {word}" if w else word
            cur = w
        elif cur and len(cur) + 1 + len(sent) > size:
            out.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}" if cur else sent
    if cur:
        out.append(cur)
    return out


def overlap_tail(text: str, overlap: int) -> str:
    if overlap <= 0 or len(text) <= overlap:
        return "" if overlap <= 0 else text
    tail = text[-overlap:]
    i = tail.find(" ")
    return tail[i + 1:] if i != -1 else tail               # start on a word boundary


def pack(body: str, size: int, overlap: int) -> list[str]:
    units = []
    for p in (p.strip() for p in re.split(r"\n\s*\n", body)):
        if not p:
            continue
        units.extend([p] if len(p) <= size else split_long(p, size))
    chunks, cur = [], ""
    for u in units:
        if cur and len(cur) + 2 + len(u) > size:
            chunks.append(cur)
            tail = overlap_tail(cur, overlap)
            cur = f"{tail} {u}" if tail else u
        else:
            cur = f"{cur}\n\n{u}" if cur else u
    if cur:
        chunks.append(cur)
    return chunks


def chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, body in split_sections(text):
        for piece in pack(body, size, overlap):
            if len(piece.strip()) >= MIN_CHUNK_CHARS:
                chunks.append(Chunk(len(chunks), heading, piece.strip()))
    return chunks
