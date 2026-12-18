"""
Step 2 of ingestion: split pages into chunks, each carrying the metadata a citation needs
(file, title, section heading, page number, stable chunk id).

Strategy: split by headings so a chunk never mixes topics; inside a section pack whole paragraphs up to `size`
characters (long paragraphs split by sentence); repeat the last ~`overlap` characters of a chunk at the start of the next.
"""
import re
from dataclasses import asdict, dataclass

from .loaders import Page, doc_id_for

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


def chunk_document(filename: str, pages: list[Page], size: int = 700, overlap: int = 80) -> list[Chunk]:
    doc_id, title = doc_id_for(filename), _title_of(filename, pages)
    chunks: list[Chunk] = []
    for page in pages:
        for heading, body in _split_sections(page.text):
            if heading == title and not chunks:        # the H1 itself is the title, not a section
                heading = ""
            for piece in _pack(body, size, overlap):
                if len(piece.strip()) >= MIN_CHUNK_CHARS:
                    n = len(chunks)
                    chunks.append(Chunk(f"{doc_id}-{n:03d}", doc_id, filename, title, heading, page.number, n, piece.strip()))
    return chunks
