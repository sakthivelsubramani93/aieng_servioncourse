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
INGESTION_VERSION = 2


def fingerprint(kb_dir: str, embedder_name: str, chunk_size: int, overlap: int) -> str:
    """Changes whenever a knowledge-base file, the embedding model, the chunking settings or the ingestion code version change."""
    h = hashlib.sha256(f"{INGESTION_VERSION}|{embedder_name}|{chunk_size}|{overlap}".encode())
    for p in sorted(Path(kb_dir).glob("*")):
        if p.suffix.lower() in SUPPORTED:
            h.update(p.name.encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


class KnowledgeIndex:
    def __init__(self, embedder, chunk_size: int = 700, overlap: int = 80):
        self.embedder, self.chunk_size, self.overlap = embedder, chunk_size, overlap
        self.chunks: list[Chunk] = []
        self.vectors = np.zeros((0, embedder.dim), dtype="float32")
        self._faiss = None
        self._bm25 = None
        self._idf: dict[str, float] = {}
        self._tokens: list[set[str]] = []

    # ---- building ---------------------------------------------------------------------------------------------
    def add_document(self, filename: str, data: bytes) -> list[Chunk]:
        """Add (or replace) one document. Returns its chunks."""
        new = chunk_document(filename, load_pages(filename, data), self.chunk_size, self.overlap)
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
    def build_from_dir(cls, kb_dir: str, embedder, chunk_size: int = 700, overlap: int = 80) -> "KnowledgeIndex":
        idx = cls(embedder, chunk_size, overlap)
        files = [p for p in sorted(Path(kb_dir).glob("*")) if p.suffix.lower() in SUPPORTED]
        if not files:
            raise FileNotFoundError(f"No supported documents ({', '.join(sorted(SUPPORTED))}) found in {kb_dir}")
        all_chunks = []
        for p in files:
            all_chunks += chunk_document(p.name, load_pages(p.name, p.read_bytes()), chunk_size, overlap)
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

    def get_chunk(self, chunk_id: str) -> Chunk | None:
        return next((c for c in self.chunks if c.chunk_id == chunk_id), None)

    def documents(self) -> list[dict]:
        docs: dict[str, dict] = {}
        for c in self.chunks:
            d = docs.setdefault(c.doc_id, {"doc_id": c.doc_id, "filename": c.filename, "title": c.title,
                                           "chunks": 0, "pages": set()})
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
                                                       "fingerprint": fp, "chunk_size": self.chunk_size, "overlap": self.overlap}))

    @classmethod
    def load(cls, folder: str, embedder, expected_fp: str | None = None) -> "KnowledgeIndex | None":
        folder = Path(folder)
        try:
            meta = json.loads((folder / "meta.json").read_text())
            if meta["embedder"] != embedder.name or meta["dim"] != embedder.dim:
                return None
            if expected_fp is not None and meta["fingerprint"] != expected_fp:
                return None
            idx = cls(embedder, meta["chunk_size"], meta["overlap"])
            idx.chunks = [Chunk.from_dict(d) for d in json.loads((folder / "chunks.json").read_text())]
            idx.vectors = np.load(folder / "vectors.npy")
            idx._rebuild()
            return idx
        except (FileNotFoundError, KeyError, json.JSONDecodeError):
            return None


def load_or_build(settings, embedder) -> KnowledgeIndex:
    """Use the saved index if the knowledge base, model and chunk settings are unchanged; otherwise rebuild and save."""
    fp = fingerprint(settings.kb_dir, embedder.name, settings.chunk_size, settings.chunk_overlap)
    idx = KnowledgeIndex.load(settings.index_dir, embedder, fp)
    if idx is None:
        idx = KnowledgeIndex.build_from_dir(settings.kb_dir, embedder, settings.chunk_size, settings.chunk_overlap)
        idx.save(settings.index_dir, fp)
    return idx
