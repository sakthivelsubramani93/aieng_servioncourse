"""
Pinecone = a MANAGED cloud vector database (serverless). You need an account and API key (free tier exists):
https://app.pinecone.io -> API keys, then  export PINECONE_API_KEY=...

Concepts: index (one per dimension/metric) -> namespaces (cheap partitions, e.g. per tenant) -> records
{id, values, metadata}. Queries can combine similarity with a metadata filter such as {"topic": {"$eq": "pets"}}.
Writes are eventually consistent: a freshly upserted record can take a few seconds to show up in queries.
"""
import os
import time


class PineconeStore:
    def __init__(self, index_name: str = "day8-demo", dim: int = 384, namespace: str = "docs", client=None,
                 cloud: str = "aws", region: str = "us-east-1"):
        if client is None:
            key = os.getenv("PINECONE_API_KEY")
            if not key:
                raise RuntimeError("PINECONE_API_KEY is not set (get a free key at https://app.pinecone.io)")
            from pinecone import Pinecone
            client = Pinecone(api_key=key)
        self.pc, self.name, self.namespace = client, index_name, namespace
        existing = [i["name"] if isinstance(i, dict) else i.name for i in self.pc.list_indexes()]
        if index_name not in existing:
            from pinecone import ServerlessSpec
            self.pc.create_index(name=index_name, dimension=dim, metric="cosine",
                                 spec=ServerlessSpec(cloud=cloud, region=region))
        while not self.pc.describe_index(index_name).status["ready"]:    # index creation takes a few seconds
            time.sleep(1)
        self.index = self.pc.Index(index_name)

    def upsert(self, ids: list[str], vectors, metadatas: list[dict], batch: int = 100) -> None:
        records = [{"id": i, "values": list(map(float, v)), "metadata": m} for i, v, m in zip(ids, vectors, metadatas)]
        for s in range(0, len(records), batch):
            self.index.upsert(vectors=records[s:s + batch], namespace=self.namespace)

    def search(self, query_vector, k: int = 5, filter: dict | None = None) -> list[tuple[float, dict]]:
        r = self.index.query(vector=list(map(float, query_vector)), top_k=k, include_metadata=True,
                             namespace=self.namespace, filter=filter)
        return [(float(m["score"]), {"id": m["id"], **(m.get("metadata") or {})}) for m in r["matches"]]

    def wait_until_count(self, n: int, timeout: float = 60) -> bool:
        """Poll until `n` records are visible (eventual consistency)."""
        end = time.time() + timeout
        while time.time() < end:
            stats = self.index.describe_index_stats()
            ns = (stats.get("namespaces") or {}).get(self.namespace, {})
            if ns.get("vector_count", 0) >= n:
                return True
            time.sleep(2)
        return False

    def delete_index(self) -> None:
        self.pc.delete_index(self.name)
