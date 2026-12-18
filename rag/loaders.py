"""Step 1 of ingestion: bytes -> clean text, kept per PAGE for PDFs so citations can say "page 2"."""
import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import PurePath

SUPPORTED = {".txt", ".md", ".markdown", ".pdf", ".docx"}


class UnsupportedFileType(ValueError):
    pass


@dataclass
class Page:
    number: int | None        # 1-based for PDFs, None for formats without pages
    text: str


def doc_id_for(filename: str) -> str:
    """Stable per filename: re-ingesting 'policy.md' replaces the old version instead of duplicating it."""
    return "doc_" + hashlib.sha1(filename.strip().lower().encode()).hexdigest()[:10]


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)            # re-join words hyphenated across line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _mark_pdf_headings(text: str) -> str:
    """PDFs carry no heading markup. Heuristic: a short line without end punctuation that starts with a capital and is
    followed by more text is probably a heading, so we turn it into '## line' for the chunker. Imperfect by nature."""
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        is_heading = (2 < len(ln) <= 60 and ln[0].isupper() and not ln.rstrip().endswith((".", ",", ";", ":", "?", "!"))
                      and i + 1 < len(lines) and lines[i + 1].strip())
        out.append(f"## {ln}" if is_heading else ln)
    return _reflow("\n".join(out))


def _reflow(text: str) -> str:
    """PDF text comes with a hard line break at the end of every visual line, which cuts sentences in half.
    Join the lines of each paragraph back together; headings ('## ...') stay on their own line."""
    blocks, para = [], []
    for ln in text.split("\n"):
        if ln.startswith("## "):
            if para:
                blocks.append(" ".join(para))
                para = []
            blocks.append(ln)
        elif not ln.strip():
            if para:
                blocks.append(" ".join(para))
                para = []
        else:
            para.append(ln.strip())
    if para:
        blocks.append(" ".join(para))
    return "\n\n".join(blocks)


def load_pages(filename: str, data: bytes) -> list[Page]:
    ext = PurePath(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise UnsupportedFileType(f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED))}")
    if ext == ".pdf":
        from pypdf import PdfReader
        pages = []
        for n, p in enumerate(PdfReader(io.BytesIO(data)).pages, 1):
            t = clean_text(p.extract_text() or "")
            if t:
                pages.append(Page(n, _mark_pdf_headings(t)))
        if not pages:
            raise ValueError("No extractable text in this PDF (is it a scan? it would need OCR).")
        return pages
    if ext == ".docx":
        from docx import Document
        lines = []
        for p in Document(io.BytesIO(data)).paragraphs:
            heading = p.style is not None and p.style.name.lower().startswith(("heading", "title"))
            lines.append(f"## {p.text}" if heading and p.text.strip() else p.text)
        text = clean_text("\n\n".join(lines))
    else:
        text = clean_text(data.decode("utf-8", errors="replace"))
    if not text:
        raise ValueError("The document is empty.")
    return [Page(None, text)]
