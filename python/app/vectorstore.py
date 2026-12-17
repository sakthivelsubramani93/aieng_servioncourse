"""Qdrant integration: one collection, one point per chunk, with the chunk text stored as payload."""
import uuid
from collections import defaultdict

from qdrant_client import QdrantClient, models

_NS = uuid.UUID("6f0c2d3e-1b7a-4c55-9d0e-3a1f5b7c9d11")


def point_id(doc_id: str, chunk_index: int) -> str:
    """Deterministic ID: re-ingesting the same chunk overwrites it instead of creating a duplicate."""
    return str(uuid.uuid5(_NS, f"{doc_id}:{chunk_index}"))


class VectorStore:
    def __init__(self, settings):
        self.collection = settings.collection
        self.is_server = bool(settings.qdrant_url)
        if settings.qdrant_url:
            self.client = QdrantClient(url=settings.qdrant_url)          # real Qdrant server (Docker / cloud)
        elif settings.qdrant_path == ":memory:":
            self.client = QdrantClient(location=":memory:")              # tests / notebooks
        else:
            self.client = QdrantClient(path=settings.qdrant_path)        # embedded, persisted on disk
        self.mode = settings.qdrant_url or ("memory" if settings.qdrant_path == ":memory:" else f"local:{settings.qdrant_path}")

    def exists(self) -> bool:
        return self.client.collection_exists(self.collection)

    def ensure_collection(self, dim: int) -> None:
        if self.exists():
            size = self.client.get_collection(self.collection).config.params.vectors.size
            if size != dim:
                raise RuntimeError(
                    f"Collection '{self.collection}' has {size}-dim vectors but the current embedder produces {dim}. "
                    f"Use a different QDRANT_COLLECTION (or delete the old one) when you switch embedding models.")
            return
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )
        if self.is_server:   # payload indexes speed up filtered search on a real server; local mode ignores them
            self.client.create_payload_index(self.collection, "doc_id", models.PayloadSchemaType.KEYWORD)

    def upsert(self, doc_id: str, payloads: list[dict], vectors: list[list[float]]) -> None:
        points = [
            models.PointStruct(id=point_id(doc_id, p["chunk_index"]), vector=v, payload=p)
            for p, v in zip(payloads, vectors)
        ]
        for i in range(0, len(points), 128):
            self.client.upsert(self.collection, points=points[i:i + 128])

    def search(self, vector: list[float], top_k: int, min_score: float = 0.0, doc_id: str | None = None):
        if not self.exists():
            return []
        flt = None
        if doc_id:
            flt = models.Filter(must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))])
        res = self.client.query_points(
            self.collection, query=vector, limit=top_k, query_filter=flt,
            with_payload=True, score_threshold=min_score if min_score > 0 else None,
        )
        return res.points

    def delete_document(self, doc_id: str) -> None:
        if not self.exists():
            return
        self.client.delete(
            self.collection,
            points_selector=models.FilterSelector(filter=models.Filter(
                must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))])),
        )

    def list_documents(self) -> list[dict]:
        if not self.exists():
            return []
        docs: dict[str, dict] = defaultdict(lambda: {"chunks": 0})
        offset = None
        while True:
            points, offset = self.client.scroll(self.collection, limit=256, offset=offset, with_payload=True)
            for p in points:
                d = docs[p.payload["doc_id"]]
                d["chunks"] += 1
                d.update(doc_id=p.payload["doc_id"], filename=p.payload["filename"],
                         ingested_at=p.payload.get("ingested_at"))
            if offset is None:
                break
        return sorted(docs.values(), key=lambda d: d["filename"])

    def count(self) -> int:
        return self.client.count(self.collection, exact=True).count if self.exists() else 0
