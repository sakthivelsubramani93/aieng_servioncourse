"""
FAISS = a similarity-search LIBRARY, not a database: it indexes vectors in memory and returns the nearest ones.
It has no metadata filtering, updates or server; you keep the documents yourself (here: a parallel `payloads` list)
and map FAISS's integer positions back to them.

Vectors are unit length, so inner product (IP) == cosine similarity. Index kinds:
  flat  exact brute force. Always correct. Fine up to ~1M vectors.
  hnsw  graph-based approximate search. Very fast and accurate, uses extra memory, no training step.
  ivf   clusters vectors, searches only the `nprobe` nearest clusters. Needs training on a sample first.
"""
import json
from pathlib import Path

import faiss
import numpy as np


def _prep(x: np.ndarray) -> np.ndarray:
    x = np.ascontiguousarray(x, dtype="float32")
    if x.ndim == 1:
        x = x[None, :]
    if not np.allclose(np.linalg.norm(x, axis=1), 1.0, atol=1e-3):
        x = x.copy()
        faiss.normalize_L2(x)            # cosine similarity needs unit vectors
    return x


class FaissIndex:
    def __init__(self, dim: int, kind: str = "flat", *, m: int = 32, ef_construction: int = 100, ef_search: int = 64,
                 nlist: int = 100, nprobe: int = 8):
        self.dim, self.kind = dim, kind
        self.payloads: list[dict] = []
        if kind == "flat":
            self.index = faiss.IndexFlatIP(dim)
        elif kind == "hnsw":
            self.index = faiss.IndexHNSWFlat(dim, m, faiss.METRIC_INNER_PRODUCT)
            self.index.hnsw.efConstruction = ef_construction
            self.index.hnsw.efSearch = ef_search
        elif kind == "ivf":
            self.index = faiss.IndexIVFFlat(faiss.IndexFlatIP(dim), dim, nlist, faiss.METRIC_INNER_PRODUCT)
            self.index.nprobe = nprobe
        else:
            raise ValueError("kind must be flat, hnsw or ivf")

    # --- build ---------------------------------------------------------------
    def add(self, vectors: np.ndarray, payloads: list[dict] | None = None) -> None:
        x = _prep(vectors)
        if not self.index.is_trained:
            self.index.train(x)                           # IVF learns its cluster centroids here
        self.index.add(x)
        self.payloads += payloads if payloads is not None else [{} for _ in range(len(x))]
        assert self.index.ntotal == len(self.payloads)

    # --- query ---------------------------------------------------------------
    def search(self, query: np.ndarray, k: int = 5, min_score: float | None = None) -> list[tuple[float, dict]]:
        scores, ids = self.index.search(_prep(query), k)
        return [(float(s), self.payloads[i]) for s, i in zip(scores[0], ids[0])
                if i != -1 and (min_score is None or s >= min_score)]

    def search_batch(self, queries: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        return self.index.search(_prep(queries), k)       # raw (scores, ids) arrays, for benchmarks

    def set_search_effort(self, value: int) -> None:
        """Accuracy/speed knob: efSearch for HNSW, nprobe for IVF. Higher = more accurate and slower."""
        if self.kind == "hnsw":
            self.index.hnsw.efSearch = value
        elif self.kind == "ivf":
            self.index.nprobe = value

    def __len__(self) -> int:
        return self.index.ntotal

    # --- persistence: FAISS stores only vectors, so we save the payloads next to the index file -----------------
    def save(self, folder: str | Path) -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(folder / "index.faiss"))
        (folder / "payloads.json").write_text(json.dumps({"kind": self.kind, "dim": self.dim, "payloads": self.payloads}))

    @classmethod
    def load(cls, folder: str | Path) -> "FaissIndex":
        folder = Path(folder)
        meta = json.loads((folder / "payloads.json").read_text())
        obj = cls.__new__(cls)
        obj.dim, obj.kind, obj.payloads = meta["dim"], meta["kind"], meta["payloads"]
        obj.index = faiss.read_index(str(folder / "index.faiss"))
        return obj
