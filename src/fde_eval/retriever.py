"""Pure-Python BM25 retriever (deterministic -> perfect for regression baselines)."""
from __future__ import annotations

import math
from collections import Counter

from .kb import Chunk
from .text import content_terms


class BM25Retriever:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [content_terms(f"{c.title} {c.text}") for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avgdl = sum(len(d) for d in self.docs) / max(len(self.docs), 1)
        self.df: Counter = Counter()
        for d in self.docs:
            self.df.update(set(d))
        self.n = len(chunks)

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = 3) -> list[Chunk]:
        q = content_terms(query)
        scored = []
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf(t) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            if s > 0:
                scored.append((s, i))
        scored.sort(key=lambda x: (-x[0], x[1]))
        out = []
        for s, i in scored[:top_k]:
            c = self.chunks[i]
            out.append(Chunk(c.doc_id, c.chunk_id, c.title, c.text, round(s, 4)))
        return out
