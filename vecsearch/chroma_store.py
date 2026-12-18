"""
Chroma = an embedded vector DATABASE: stores vectors + documents + metadata, supports filters, updates and deletes,
persists to disk. We always pass our own embeddings, so Chroma never downloads its default embedding model.
"""
import chromadb


class ChromaStore:
    def __init__(self, name: str = "day8_docs", persist_path: str | None = None, reset: bool = True):
        # PersistentClient keeps data in a folder; EphemeralClient lives in memory only
        self.client = chromadb.PersistentClient(path=persist_path) if persist_path else chromadb.EphemeralClient()
        if reset:
            try:
                self.client.delete_collection(name)
            except Exception:
                pass
        # cosine space so that  similarity = 1 - distance  (Chroma's default is squared L2)
        self.col = self.client.get_or_create_collection(name, configuration={"hnsw": {"space": "cosine"}})

    def add(self, ids: list[str], vectors, documents: list[str], metadatas: list[dict]) -> None:
        self.col.add(ids=ids, embeddings=[list(map(float, v)) for v in vectors], documents=documents, metadatas=metadatas)

    def search(self, query_vector, k: int = 5, where: dict | None = None) -> list[tuple[float, dict]]:
        r = self.col.query(query_embeddings=[list(map(float, query_vector))], n_results=k, where=where,
                           include=["documents", "metadatas", "distances"])
        return [(1.0 - dist, {"id": i, "text": doc, **meta})
                for i, doc, meta, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])]

    def update_text(self, doc_id: str, vector, text: str) -> None:
        self.col.update(ids=[doc_id], embeddings=[list(map(float, vector))], documents=[text])

    def delete(self, ids: list[str] | None = None, where: dict | None = None) -> None:
        self.col.delete(ids=ids, where=where)

    def count(self) -> int:
        return self.col.count()
