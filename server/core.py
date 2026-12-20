"""Pure-Python core: BM25 document search + checklist lookup. READ-ONLY.

No function here opens a file in a write mode; data is only ever read.
Raises ToolInputError for bad input (the MCP layer turns it into an error result).
"""
from __future__ import annotations
import json, math, re
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
KB_DIR = DATA_DIR / "kb"
CHECKLISTS_FILE = DATA_DIR / "checklists.json"

MAX_QUERY_CHARS = 300
MAX_TOP_K = 10
MAX_REQUIREMENTS = 10
MAX_REQ_CHARS = 40
ALLOWED_EXT = {".md", ".txt"}

STOP = set("a an and are as at be by can do does for from how i in is it my of on or our the to what when where which who with within you your we".split())


class ToolInputError(ValueError):
    """Invalid or missing tool input. Message is safe to show to the model."""


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP and len(t) > 1]


def _chunk(doc: str, text: str) -> list[dict]:
    """Split on markdown headings, or blank-line paragraphs for plain text."""
    chunks, cur_title, buf = [], doc, []
    def flush():
        body = " ".join(" ".join(buf).split())
        if body:
            title = cur_title if not doc.endswith(".txt") else f"paragraph group {len(chunks) + 1}"
            chunks.append({"doc": doc, "section": title, "text": body})
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)", line)
        if m:
            flush(); buf = []; cur_title = m.group(1).strip()
        elif not line.strip() and doc.endswith(".txt") and sum(len(b) for b in buf) > 250:
            flush(); buf = []
        else:
            buf.append(line.strip())
    flush()
    return chunks


class DocIndex:
    def __init__(self, kb_dir: Path = KB_DIR, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.chunks: list[dict] = []
        for f in sorted(Path(kb_dir).iterdir()):
            if f.is_file() and f.suffix in ALLOWED_EXT:
                self.chunks += _chunk(f.name, f.read_text(encoding="utf-8"))
        self.tok = [tokenize(c["section"] + " " + c["text"]) for c in self.chunks]
        self.tf = [Counter(t) for t in self.tok]
        self.avg = sum(map(len, self.tok)) / max(1, len(self.tok))
        df = Counter(w for t in self.tok for w in set(t))
        n = len(self.tok)
        self.idf = {w: math.log(1 + (n - d + .5) / (d + .5)) for w, d in df.items()}
        self.documents = sorted({c["doc"] for c in self.chunks})

    def search(self, query: str, top_k: int = 3, doc: str | None = None) -> list[dict]:
        q = tokenize(query)
        if not q:
            raise ToolInputError("query has no searchable words (only stopwords/symbols). Use specific keywords, e.g. 'laptop disk encryption'.")
        if doc is not None and doc not in self.documents:
            raise ToolInputError(f"unknown document {doc!r}. Available: {', '.join(self.documents)}")
        out = []
        for i, c in enumerate(self.chunks):
            if doc and c["doc"] != doc:
                continue
            s, L = 0.0, len(self.tok[i])
            for w in set(q):
                f = self.tf[i].get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * L / self.avg))
            if s > 0:
                out.append((s, i))
        out.sort(key=lambda x: -x[0])
        return [{"rank": r + 1, "score": round(s, 3), **self.chunks[i]} for r, (s, i) in enumerate(out[:top_k])]


def validate_query(query) -> str:
    if query is None:
        raise ToolInputError("'query' is required.")
    if not isinstance(query, str):
        raise ToolInputError(f"'query' must be a string, got {type(query).__name__}.")
    q = query.strip()
    if not q:
        raise ToolInputError("'query' must not be empty.")
    if len(q) > MAX_QUERY_CHARS:
        raise ToolInputError(f"'query' is too long ({len(q)} chars; max {MAX_QUERY_CHARS}).")
    return q


def validate_top_k(top_k) -> int:
    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ToolInputError(f"'top_k' must be an integer, got {type(top_k).__name__}.")
    if not 1 <= top_k <= MAX_TOP_K:
        raise ToolInputError(f"'top_k' must be between 1 and {MAX_TOP_K}, got {top_k}.")
    return top_k


def validate_doc(doc):
    """Allow-list a filename only (blocks path traversal like '../../etc/passwd')."""
    if doc is None:
        return None
    if not isinstance(doc, str) or not doc.strip():
        raise ToolInputError("'document' must be a non-empty filename string if given.")
    if "/" in doc or "\\" in doc or ".." in doc:
        raise ToolInputError("'document' must be a bare filename from the knowledge base, not a path.")
    return doc.strip()


def load_checklists(path: Path = CHECKLISTS_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_checklist(scenario, requirements, data: dict | None = None) -> dict:
    data = data if data is not None else load_checklists()
    if scenario is None:
        raise ToolInputError("'scenario' is required.")
    if not isinstance(scenario, str):
        raise ToolInputError(f"'scenario' must be a string, got {type(scenario).__name__}.")
    key = scenario.strip().lower().replace(" ", "_").replace("-", "_")
    if key not in data:
        raise ToolInputError(f"unknown scenario {scenario!r}. Valid scenarios: {', '.join(sorted(data))}")
    reqs = [] if requirements is None else requirements
    if not isinstance(reqs, list):
        raise ToolInputError("'requirements' must be a list of short tags, e.g. ['remote', 'customer-data'].")
    if len(reqs) > MAX_REQUIREMENTS:
        raise ToolInputError(f"too many requirements ({len(reqs)}; max {MAX_REQUIREMENTS}).")
    norm = []
    for r in reqs:
        if not isinstance(r, str) or not r.strip():
            raise ToolInputError("each requirement must be a non-empty string.")
        if len(r) > MAX_REQ_CHARS:
            raise ToolInputError(f"requirement too long (max {MAX_REQ_CHARS} chars): {r[:20]!r}...")
        norm.append(r.strip().lower().replace(" ", "-").replace("_", "-"))
    sc = data[key]
    known = sorted({t for i in sc["items"] for t in i["tags"]})
    matched = [r for r in dict.fromkeys(norm) if r in known]
    unmatched = [r for r in dict.fromkeys(norm) if r not in known]
    items = [i for i in sc["items"] if not i["tags"] or set(i["tags"]) & set(matched)]
    return {
        "scenario": key, "title": sc["title"], "source_doc": sc["source_doc"],
        "requirements_applied": matched,
        "requirements_ignored": unmatched,
        "available_requirements": known,
        "items": [{"n": n + 1, "text": i["text"], "phase": i["phase"], "origin": i["origin"],
                   "conditional_on": i["tags"]} for n, i in enumerate(items)],
        "count": len(items),
    }
