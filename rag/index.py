"""
The knowledge index: chunks + their embeddings (FAISS) + a keyword index (BM25), saved to disk.

At this size exact search is instant. When the collection grows, swap the vector part for Qdrant (Day 7) or a FAISS
HNSW/IVF index (Day 8): the retriever only needs "give me the top-N chunk positions and their cosine scores".
"""
import hashlib
import json
from pathlib import Path

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from .chunking import Chunk, chunk_document
from .loaders import SUPPORTED, doc_id_for, load_pages
from .textutil import content_tokens


# Bump this whenever loaders.py or chunking.py change how documents become chunks, so saved indexes are rebuilt.
INGESTION_VERSION = 3


METADATA_FILE = "metadata.json"
FILTER_FIELDS = ("doc_type", "department", "audience")        # equality / "one of" filters
DATE_FIELDS = {"updated_after": ">=", "updated_before": "<="}  # ISO dates compared on the metadata field "updated"


def load_metadata(kb_dir: str) -> dict:
    """kb/metadata.json: {filename: {doc_type, department, audience, updated}}. Optional; missing file = no metadata."""
    try:
        return json.loads((Path(kb_dir) / METADATA_FILE).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def fingerprint(kb_dir: str, embedder_name: str, chunk_size: int, overlap: int, strategy: str = "heading") -> str:
    """Changes whenever a knowledge-base file or its metadata, the embedding model, the chunking settings/strategy or the ingestion code change."""
    h = hashlib.sha256(f"{INGESTION_VERSION}|{embedder_name}|{chunk_size}|{overlap}|{strategy}".encode())
    meta_file = Path(kb_dir) / METADATA_FILE
    if meta_file.exists():
        h.update(meta_file.read_bytes())
    for p in sorted(Path(kb_dir).glob("*")):
        if p.suffix.lower() in SUPPORTED:
            h.update(p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


class KnowledgeIndex:
    def __init__(self, embedder, chunk_size: int = 700, overlap: int = 80, strategy: str = "heading", metadata: dict | None = None):
        self.embedder, self.chunk_size, self.overlap, self.strategy = embedder, chunk_size, overlap, strategy
        self.metadata = metadata or {}
        self.chunks: list[Chunk] = []
        self.vectors = np.zeros((0, embedder.dim), dtype="float32")
        self._faiss = None
        self._bm25 = None
        self._idf: dict[str, float] = {}
        self._tokens: list[set[str]] = []

    # ---- building ---------------------------------------------------------------------------------------------
    def add_document(self, filename: str, data: bytes, meta: dict | None = None) -> list[Chunk]:
        """Add (or replace) one document. `meta` (doc_type, department, audience, updated) is stored for filters. Returns its chunks."""
        if meta:
            self.metadata[filename] = {**self.metadata.get(filename, {}), **meta}
        new = chunk_document(filename, load_pages(filename, data), self.chunk_size, self.overlap, self.strategy,
                             self.embedder, self.metadata.get(filename))
        if not new:
            raise ValueError("The document produced no chunks.")
        doc_id = new[0].doc_id
        keep = [i for i, c in enumerate(self.chunks) if c.doc_id != doc_id]
        self.chunks = [self.chunks[i] for i in keep] + new
        old_vecs = self.vectors[keep] if keep else np.zeros((0, self.embedder.dim), "float32")
        self.vectors = np.vstack([old_vecs, self.embedder.encode([c.embed_text for c in new])])
        self._rebuild()
        return new

    def remove_document(self, doc_id: str) -> int:
        keep = [i for i, c in enumerate(self.chunks) if c.doc_id != doc_id]
        removed = len(self.chunks) - len(keep)
        self.chunks = [self.chunks[i] for i in keep]
        self.vectors = self.vectors[keep] if keep else np.zeros((0, self.embedder.dim), "float32")
        self._rebuild()
        return removed

    @classmethod
    def build_from_dir(cls, kb_dir: str, embedder, chunk_size: int = 700, overlap: int = 80, strategy: str = "heading") -> "KnowledgeIndex":
        idx = cls(embedder, chunk_size, overlap, strategy, load_metadata(kb_dir))
        files = [p for p in sorted(Path(kb_dir).glob("*")) if p.suffix.lower() in SUPPORTED]
        if not files:
            raise FileNotFoundError(f"No supported documents ({', '.join(sorted(SUPPORTED))}) found in {kb_dir}")
        all_chunks = []
        for p in files:
            all_chunks += chunk_document(p.name, load_pages(p.name, p.read_bytes()), chunk_size, overlap, strategy,
                                         embedder, idx.metadata.get(p.name))
        idx.chunks = all_chunks
        idx.vectors = embedder.encode([c.embed_text for c in all_chunks])      # one batched call for everything
        idx._rebuild()
        return idx

    def _rebuild(self) -> None:
        self._faiss = faiss.IndexFlatIP(self.embedder.dim)
        if len(self.chunks):
            self._faiss.add(np.ascontiguousarray(self.vectors, dtype="float32"))
        toks = [content_tokens(c.embed_text) for c in self.chunks]
        self._tokens = [set(t) for t in toks]
        self._bm25 = BM25Okapi(toks) if toks else None
        self._idf = dict(self._bm25.idf) if self._bm25 else {}

    # ---- queries ----------------------------------------------------------------------------------------------
    def vector_search(self, qvec: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
        scores, ids = self._faiss.search(np.ascontiguousarray(qvec[None, :], dtype="float32"), min(n, len(self.chunks)))
        return ids[0], scores[0]

    def keyword_scores(self, query: str) -> np.ndarray:
        q = content_tokens(query)
        return np.array(self._bm25.get_scores(q)) if q and self._bm25 else np.zeros(len(self.chunks))

    def coverage(self, query: str, chunk_pos: int) -> float:
        """Share of the query's terms (idf-weighted) that the chunk contains. Terms the knowledge base has never seen
        count as maximally important, so an unknown word ('pets') lowers coverage instead of being ignored."""
        q = set(content_tokens(query))
        if not q or not self._idf:
            return 0.0
        top = max(self._idf.values())
        w = lambda t: max(self._idf.get(t, top), 0.05)
        return sum(w(t) for t in q if t in self._tokens[chunk_pos]) / sum(w(t) for t in q)

    def filter_mask(self, files: list[str] | None = None, where: dict | None = None) -> np.ndarray:
        """Boolean mask of the chunks a query is allowed to see. `where` examples: {"doc_type": "faq"},
        {"department": ["hr", "it"]}, {"updated_after": "2026-01-01"}. Unknown keys raise ValueError (a typo must not silently
        mean 'no filter')."""
        mask = np.ones(len(self.chunks), dtype=bool)
        if files:
            wanted = set(files)
            mask &= np.array([c.filename in wanted for c in self.chunks], dtype=bool)
        for key, want in (where or {}).items():
            if key in FILTER_FIELDS:
                allowed = {str(w).lower() for w in (want if isinstance(want, (list, tuple, set)) else [want])}
                mask &= np.array([str(c.meta.get(key, "")).lower() in allowed for c in self.chunks], dtype=bool)
            elif key in DATE_FIELDS:
                op, bound = DATE_FIELDS[key], str(want)
                mask &= np.array([bool(c.meta.get("updated")) and (c.meta["updated"] >= bound if op == ">=" else c.meta["updated"] <= bound)
                                  for c in self.chunks], dtype=bool)
            else:
                raise ValueError(f"Unknown filter '{key}'. Use: {', '.join(FILTER_FIELDS + tuple(DATE_FIELDS))}")
        return mask

    def metadata_values(self) -> dict:
        """What can be filtered on: {field: sorted distinct values} (for building a filter dropdown)."""
        return {f: sorted({str(c.meta[f]) for c in self.chunks if c.meta.get(f)}) for f in FILTER_FIELDS}

    def get_chunk(self, chunk_id: str) -> Chunk | None:
        return next((c for c in self.chunks if c.chunk_id == chunk_id), None)

    def documents(self) -> list[dict]:
        docs: dict[str, dict] = {}
        for c in self.chunks:
            d = docs.setdefault(c.doc_id, {"doc_id": c.doc_id, "filename": c.filename, "title": c.title,
                                           "chunks": 0, "pages": set(), **{k: v for k, v in c.meta.items()}})
            d["chunks"] += 1
            if c.page:
                d["pages"].add(c.page)
        return [{**d, "pages": sorted(d["pages"])} for d in sorted(docs.values(), key=lambda d: d["filename"])]

    # ---- persistence ------------------------------------------------------------------------------------------
    def save(self, folder: str, fp: str = "") -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "vectors.npy", self.vectors)
        (folder / "chunks.json").write_text(json.dumps([c.to_dict() for c in self.chunks]))
        (folder / "meta.json").write_text(json.dumps({"embedder": self.embedder.name, "dim": self.embedder.dim,
                                                       "fingerprint": fp, "chunk_size": self.chunk_size, "overlap": self.overlap,
                                                       "strategy": self.strategy, "metadata": self.metadata}))

    @classmethod
    def load(cls, folder: str, embedder, expected_fp: str | None = None) -> "KnowledgeIndex | None":
        folder = Path(folder)
        try:
            meta = json.loads((folder / "meta.json").read_text())
            if meta["embedder"] != embedder.name or meta["dim"] != embedder.dim:
                return None
            if expected_fp is not None and meta["fingerprint"] != expected_fp:
                return None
            idx = cls(embedder, meta["chunk_size"], meta["overlap"], meta.get("strategy", "heading"), meta.get("metadata", {}))
            idx.chunks = [Chunk.from_dict(d) for d in json.loads((folder / "chunks.json").read_text())]
            idx.vectors = np.load(folder / "vectors.npy")
            idx._rebuild()
            return idx
        except (FileNotFoundError, KeyError, json.JSONDecodeError):
            return None


def load_or_build(settings, embedder) -> KnowledgeIndex:
    """Use the saved index if the knowledge base, model and chunk settings are unchanged; otherwise rebuild and save."""
    fp = fingerprint(settings.kb_dir, embedder.name, settings.chunk_size, settings.chunk_overlap, settings.chunk_strategy)
    idx = KnowledgeIndex.load(settings.index_dir, embedder, fp)
    if idx is None:
        idx = KnowledgeIndex.build_from_dir(settings.kb_dir, embedder, settings.chunk_size, settings.chunk_overlap, settings.chunk_strategy)
        idx.save(settings.index_dir, fp)
    return idx
