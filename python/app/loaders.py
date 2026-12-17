"""Step 1 of ingestion: turn an uploaded file into clean plain text."""
import io
import re
from pathlib import PurePath

SUPPORTED = {".txt", ".md", ".markdown", ".csv", ".pdf", ".docx"}


class UnsupportedFileType(ValueError):
    pass


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)          # re-join words hyphenated across PDF line breaks
    text = re.sub(r"[ \t]+", " ", text)                    # collapse runs of spaces/tabs
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)                 # at most one blank line in a row
    return text.strip()


def load_text(filename: str, data: bytes) -> str:
    ext = PurePath(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise UnsupportedFileType(f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED))}")
    if ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    elif ext == ".docx":
        from docx import Document
        doc = Document(io.BytesIO(data))
        lines = []
        for p in doc.paragraphs:
            if p.style is not None and p.style.name.lower().startswith("heading"):
                lines.append(f"## {p.text}")               # keep Word headings so the chunker can use them
            else:
                lines.append(p.text)
        text = "\n\n".join(lines)
    else:
        text = data.decode("utf-8", errors="replace")
    return clean_text(text)
