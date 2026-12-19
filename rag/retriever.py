"""
The retriever: given a question, return the most relevant chunks with the scores that explain WHY.

  mode "vector"   semantic search over embeddings (finds paraphrases)
  mode "keyword"  BM25 (finds exact terms, names, codes)
  mode "hybrid"   both, fused with Reciprocal Rank Fusion: score = sum over lists of 1 / (60 + rank). Robust because
                  it uses ranks, not raw scores, which live on different scales. (default)

Each hit also carries a `relevant` flag: the gate that decides whether a chunk is allowed into the prompt at all.
It passes if the cosine similarity is high enough OR the chunk covers most of the question's key terms.
"""
from dataclasses import dataclass

import numpy as np

RRF_K = 60


@dataclass
class Hit:
    chunk: object
    vector_score: float        # cosine similarity to the question
    keyword_score: float       # raw BM25 score
    fused_score: float         # the score used for ordering in this mode
    rank: int                  # 1 = best
    coverage: float            # idf-weighted share of question terms present in the chunk
    relevant: bool


class Retriever:
    def __init__(self, index, embedder, settings):
        self.index, self.embedder, self.s = index, embedder, settings

    def retrieve(self, query: str, k: int | None = None, mode: str = "hybrid", files: list[str] | None = None,
                 where: dict | None = None) -> list[Hit]:
        idx, n = self.index, len(self.index.chunks)
        if n == 0 or not query.strip():
            return []
        k = k or self.s.top_k
        cand = max(self.s.candidates, k)
        qvec = self.embedder.encode([query])[0]
        cosine = idx.vectors @ qvec                              # cosine similarity to every chunk (vectors are unit length)
        bm25 = idx.keyword_scores(query)

        allowed = idx.filter_mask(files, where)                  # file / metadata filters (raises ValueError on unknown keys)
        if not allowed.any():
            return []
        # Disallowed chunks are removed BEFORE ranking, so a narrow filter can never starve the candidate list.
        vec_rank = [int(i) for i in np.argsort(-np.where(allowed, cosine, -np.inf))[:cand] if allowed[i]]
        kw_rank = [int(i) for i in np.argsort(-np.where(allowed, bm25, -np.inf))[:cand] if allowed[i] and bm25[i] > 0]

        fused: dict[int, float] = {}
        if mode in ("vector", "hybrid"):
            for r, i in enumerate(vec_rank):
                fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
        if mode in ("keyword", "hybrid"):
            for r, i in enumerate(kw_rank):
                fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
        if mode not in ("vector", "keyword", "hybrid"):
            raise ValueError("mode must be vector, keyword or hybrid")

        hits = []
        for rank, (i, score) in enumerate(sorted(fused.items(), key=lambda kv: -kv[1])[:k], 1):
            cov = idx.coverage(query, i)
            relevant = bool(cosine[i] >= self.s.min_vector_score or cov >= self.s.min_coverage)
            hits.append(Hit(idx.chunks[i], float(cosine[i]), float(bm25[i]), float(score), rank, float(cov), relevant))
        return hits
