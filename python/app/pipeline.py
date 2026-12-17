"""The ingestion pipeline: load -> clean -> chunk -> embed -> upsert into the vector database."""
import hashlib
import time
from datetime import datetime, timezone

from .chunking import chunk_text
from .loaders import load_text


def make_doc_id(filename: str) -> str:
    """Stable per filename, so uploading 'policy.md' again UPDATES the document instead of duplicating it."""
    return "doc_" + hashlib.sha1(filename.strip().lower().encode()).hexdigest()[:12]


class IngestionPipeline:
    def __init__(self, settings, embedder, store):
        self.s, self.embedder, self.store = settings, embedder, store

    def ingest_bytes(self, filename: str, data: bytes) -> dict:
        t0 = time.perf_counter()
        text = load_text(filename, data)                                   # 1. load + clean
        return self._ingest(filename, text, hashlib.sha256(data).hexdigest()[:16], t0)

    def ingest_text(self, filename: str, text: str) -> dict:
        from .loaders import clean_text
        t0 = time.perf_counter()
        text = clean_text(text)
        return self._ingest(filename, text, hashlib.sha256(text.encode()).hexdigest()[:16], t0)

    def _ingest(self, filename: str, text: str, content_hash: str, t0: float) -> dict:
        if not text:
            raise ValueError("No extractable text found in the document (is it a scanned PDF?).")
        t1 = time.perf_counter()
        chunks = chunk_text(text, self.s.chunk_size, self.s.chunk_overlap)  # 2. chunk
        if not chunks:
            raise ValueError("Document produced no chunks.")
        t2 = time.perf_counter()
        vectors = []                                                        # 3. embed (in batches)
        for i in range(0, len(chunks), 32):
            vectors += self.embedder.embed_documents([c.embed_text for c in chunks[i:i + 32]])
        t3 = time.perf_counter()

        doc_id = make_doc_id(filename)
        self.store.ensure_collection(len(vectors[0]))
        before = sum(1 for d in self.store.list_documents() if d["doc_id"] == doc_id)
        self.store.delete_document(doc_id)                                  # 4. replace old version, then upsert
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        payloads = [{"doc_id": doc_id, "filename": filename, "chunk_index": c.index, "heading": c.heading,
                     "text": c.text, "content_hash": content_hash, "ingested_at": now} for c in chunks]
        self.store.upsert(doc_id, payloads, vectors)
        t4 = time.perf_counter()
        ms = lambda a, b: round((b - a) * 1000, 1)
        return {"doc_id": doc_id, "filename": filename, "chunks": len(chunks), "characters": len(text),
                "replaced_existing": bool(before), "embedder": self.embedder.name,
                "timings_ms": {"load_clean": ms(t0, t1), "chunk": ms(t1, t2), "embed": ms(t2, t3), "upsert": ms(t3, t4)}}
