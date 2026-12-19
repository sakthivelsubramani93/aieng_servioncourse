"""
Step 2 of ingestion: split pages into chunks, each carrying the metadata a citation needs
(file, title, section heading, page number, stable chunk id) plus document metadata for filters (doc_type, department...).

Four strategies, compared in BENCHMARK_NOTES.md:

  fixed      every `size` characters, ignoring structure (the naive baseline: cuts through words and sentences)
  recursive  split on the largest natural separator that fits: blank line, then line, then sentence, then word
  heading    split by headings first (a chunk never mixes sections), then pack paragraphs (v1 default)
  semantic   split between sentences where the embedding similarity of neighbours drops (topic shift)

Every strategy labels each chunk with the heading in force at its start, and the heading is embedded with the text, so the
comparison is about WHERE the cuts fall, not about which strategy gets better metadata.
"""
import re
from dataclasses import asdict, dataclass, field

import numpy as np

from .loaders import Page, doc_id_for
from .textutil import sentences

STRATEGIES = ("fixed", "recursive", "heading", "semantic")

HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*\S)\s*$")
MIN_CHUNK_CHARS = 15


@dataclass
class Chunk:
    chunk_id: str        # e.g. doc_ab12cd34ef-003, used in citations and GET /chunks/{id}
    doc_id: str
    filename: str
    title: str
    section: str
    page: int | None
    position: int        # order of the chunk within its document
    text: str
    meta: dict = field(default_factory=dict)   # document metadata used by filters: doc_type, department, audience, updated

    @property
    def embed_text(self) -> str:
        """What gets embedded and keyword-indexed: the text plus its title and section, so 'Annual leave' context is kept."""
        head = " > ".join(x for x in (self.title, self.section) if x)
        return f"{head}\n{self.text}" if head else self.text

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Chunk":
        return cls(**d)


def _split_sections(text: str) -> list[tuple[str, str]]:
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


def _split_long(paragraph: str, size: int) -> list[str]:
    out, cur = [], ""
    for sent in re.split(r"(?<=[.!?])\s+", paragraph):
        if len(sent) > size:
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


def _tail(text: str, overlap: int) -> str:
    if overlap <= 0:
        return ""
    if len(text) <= overlap:
        return text
    t = text[-overlap:]
    i = t.find(" ")
    return t[i + 1:] if i != -1 else t


def _pack(body: str, size: int, overlap: int) -> list[str]:
    units = []
    for p in (p.strip() for p in re.split(r"\n\s*\n", body)):
        if p:
            units.extend([p] if len(p) <= size else _split_long(p, size))
    chunks, cur = [], ""
    for u in units:
        if cur and len(cur) + 2 + len(u) > size:
            chunks.append(cur)
            t = _tail(cur, overlap)
            cur = f"{t} {u}" if t else u
        else:
            cur = f"{cur}\n\n{u}" if cur else u
    if cur:
        chunks.append(cur)
    return chunks


def _title_of(filename: str, pages: list[Page]) -> str:
    for line in pages[0].text.splitlines():
        m = re.match(r"^\s{0,3}#{1,2}\s+(.*\S)\s*$", line)
        if m:
            return m.group(1).strip()
    return re.sub(r"[_-]+", " ", filename.rsplit(".", 1)[0]).strip().title()


# ---------------------------------------------------------------------------------------------------------- other strategies
def _fixed(text: str, size: int, overlap: int) -> list[str]:
    """Naive sliding window over characters. Will cut words and sentences in half: that is the point of the baseline."""
    step, out, i = max(1, size - overlap), [], 0
    while i < len(text):
        out.append(text[i:i + size])
        if i + size >= len(text):
            break
        i += step
    return [p.strip() for p in out if p.strip()]


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
# (how to split at this level, what to join the pieces with when merging them back up to `size`)
_LEVELS = [(lambda t: re.split(r"\n\s*\n", t), "\n\n"), (lambda t: t.split("\n"), "\n"),
           (lambda t: _SENTENCE_SPLIT.split(t), " "), (lambda t: t.split(" "), " ")]


def _recursive(text: str, size: int, overlap: int, level: int = 0) -> list[str]:
    """Try the biggest natural boundary first (paragraph), and only go down to sentences/words for pieces that are still too big.
    Neighbouring small pieces are merged back together up to `size`, with `overlap` characters repeated between chunks."""
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    if level >= len(_LEVELS):
        return _fixed(text, size, overlap)
    split, joiner = _LEVELS[level]
    parts = [p.strip() for p in split(text) if p.strip()]
    if len(parts) <= 1:
        return _recursive(text, size, overlap, level + 1)
    pieces: list[str] = []
    for p in parts:
        pieces.extend(_recursive(p, size, overlap, level + 1) if len(p) > size else [p])
    chunks, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(joiner) + len(p) > size:
            chunks.append(cur)
            t = _tail(cur, overlap)
            cur = f"{t}{joiner}{p}" if t and len(t) + len(joiner) + len(p) <= size else p
        else:
            cur = f"{cur}{joiner}{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def _semantic(text: str, embedder, size: int, break_percentile: float = 25.0, min_chars: int = 120) -> list[str]:
    """Embed each sentence and cut where the similarity between neighbouring sentences is lowest (the weakest
    `break_percentile`% of links in this document), never leaving a chunk smaller than `min_chars`, never above `size`.
    No overlap: the cuts already sit at topic boundaries. Quality depends entirely on the embedder."""
    if embedder is None:
        raise ValueError("semantic chunking needs an embedder")
    sents = sentences(text)
    if len(sents) <= 1:
        return [text.strip()] if text.strip() else []
    vecs = embedder.encode(sents)
    sims = np.einsum("ij,ij->i", vecs[:-1], vecs[1:])
    threshold = float(np.percentile(sims, break_percentile))
    typical = float(np.median(sims))                           # a cut must also be weaker than the typical link, so ties do not all become cuts
    chunks, cur = [], [sents[0]]
    for i, s in enumerate(sents[1:]):
        length = len(" ".join(cur))
        if length + 1 + len(s) > size or (sims[i] <= threshold and sims[i] < typical and length >= min_chars):
            chunks.append(" ".join(cur))
            cur = []
        cur.append(s)
    chunks.append(" ".join(cur))
    return chunks


def _label(pieces: list[str], title: str) -> list[tuple[str, str]]:
    """Section label for strategies that do not split by heading: the heading in force at the START of the chunk."""
    current, out = "", []
    for piece in pieces:
        lines = [ln for ln in piece.splitlines() if ln.strip()]
        heads = [m.group(2).strip() for ln in lines if (m := HEADING.match(ln))]
        starts_with_heading = bool(lines) and bool(HEADING.match(lines[0]))
        section = heads[0] if starts_with_heading else current
        if heads:
            current = heads[-1]
        out.append(("" if section == title else section, piece))
    return out


def chunk_document(filename: str, pages: list[Page], size: int = 700, overlap: int = 80, strategy: str = "heading",
                   embedder=None, meta: dict | None = None) -> list[Chunk]:
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown chunking strategy '{strategy}'. Choose one of: {', '.join(STRATEGIES)}")
    doc_id, title, meta = doc_id_for(filename), _title_of(filename, pages), dict(meta or {})
    chunks: list[Chunk] = []

    def add(heading: str, page: Page, piece: str) -> None:
        if len(piece.strip()) >= MIN_CHUNK_CHARS:
            n = len(chunks)
            chunks.append(Chunk(f"{doc_id}-{n:03d}", doc_id, filename, title, heading, page.number, n, piece.strip(), meta))

    for page in pages:
        if strategy == "heading":
            for heading, body in _split_sections(page.text):
                if heading == title and not chunks:        # the H1 itself is the title, not a section
                    heading = ""
                for piece in _pack(body, size, overlap):
                    add(heading, page, piece)
        else:
            pieces = (_fixed(page.text, size, overlap) if strategy == "fixed" else
                      _recursive(page.text, size, overlap) if strategy == "recursive" else
                      _semantic(page.text, embedder, size))
            for heading, piece in _label(pieces, title):
                add(heading, page, piece)
    return chunks
