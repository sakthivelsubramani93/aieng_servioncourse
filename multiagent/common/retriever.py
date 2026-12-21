"""Context retrieval: lexical (TF-IDF), semantic (embeddings) or hybrid (rank fusion).

- `lexical` needs no model at all, so retrieval can be tested and demoed offline.
- `semantic` uses the LLM client's embed() (Ollama + nomic-embed-text).
- `hybrid` fuses both rankings with Reciprocal Rank Fusion and falls back to lexical if embeddings fail.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .knowledge import Chunk

log = logging.getLogger("multiagent")

STOPWORDS = set("""a an the and or of to in on for with is are was were be been it its this that these those
do does did can could should would will i you we they my your our how what which who when where why if
at by from as about into than then so not no""".split())


def tokenize(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOPWORDS or (len(w) == 1 and w.isalpha()):   # drop stray letters like the "s" in "CEO's"
            continue
        if w.endswith("ies") and len(w) > 4:
            w = w[:-3] + "y"
        elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
            w = w[:-1]
        out.append(w)
    return out


@dataclass
class Hit:
    chunk: Chunk
    score: float                    # final ranking score
    lexical: float = 0.0            # TF-IDF cosine
    semantic: float | None = None   # embedding cosine (None if not computed)

    def is_relevant(self, min_lexical: float = 0.10, min_semantic: float = 0.55) -> bool:
        return self.lexical >= min_lexical or (self.semantic is not None and self.semantic >= min_semantic)


class TfidfIndex:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        docs = [Counter(tokenize(c.indexed_text())) for c in chunks]
        n = len(docs)
        df = Counter(t for d in docs for t in d)
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self.vecs = [self._weigh(d) for d in docs]

    def _weigh(self, counts: Counter) -> dict:
        v = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def scores(self, query: str) -> list[float]:
        q = self._weigh(Counter(t for t in tokenize(query) if t in self.idf))
        return [sum(w * d.get(t, 0.0) for t, w in q.items()) for d in self.vecs]


class EmbeddingIndex:
    def __init__(self, chunks: list[Chunk], llm, cache_dir: str | Path | None = ".cache"):
        self.chunks, self.llm = chunks, llm
        self.cache_path = Path(cache_dir) / "embeddings.json" if cache_dir else None
        cache = {}
        if self.cache_path and self.cache_path.exists():
            try:
                cache = json.loads(self.cache_path.read_text())
            except Exception:
                cache = {}
        model = getattr(llm, "embed_model", "embed")
        keys = [hashlib.sha1(f"{model}|{c.indexed_text()}".encode()).hexdigest() for c in chunks]
        missing = [i for i, k in enumerate(keys) if k not in cache]
        if missing:
            vecs = llm.embed([chunks[i].indexed_text() for i in missing])
            for i, v in zip(missing, vecs):
                cache[keys[i]] = v
            if self.cache_path:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(json.dumps(cache))
        m = np.array([cache[k] for k in keys], dtype=float)
        self.matrix = m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-12)

    def scores(self, query: str) -> list[float]:
        q = np.array(self.llm.embed([query])[0], dtype=float)
        q /= np.linalg.norm(q) + 1e-12
        return (self.matrix @ q).tolist()


class HybridRetriever:
    def __init__(self, chunks: list[Chunk], llm=None, mode: str = "hybrid",
                 cache_dir: str | Path | None = ".cache", rrf_k: int = 60):
        if mode not in ("lexical", "semantic", "hybrid"):
            raise ValueError("mode must be lexical, semantic or hybrid")
        self.chunks, self.mode, self.rrf_k = chunks, mode, rrf_k
        self.lex = TfidfIndex(chunks)
        self.sem = None
        if mode in ("semantic", "hybrid"):
            try:
                self.sem = EmbeddingIndex(chunks, llm, cache_dir)
            except Exception as e:
                if mode == "semantic":
                    raise
                log.warning("Embeddings unavailable (%s); falling back to lexical retrieval", e)
                self.mode = "lexical"

    def search(self, query: str, k: int = 5) -> list[Hit]:
        lex = self.lex.scores(query)
        sem = None
        if self.sem is not None:
            try:
                sem = self.sem.scores(query)
            except Exception as e:
                if self.mode == "semantic":
                    raise
                log.warning("Embedding query failed (%s); using lexical only", e)

        def ranks(scores):
            order = np.argsort(scores)[::-1]
            r = np.empty(len(scores), dtype=int)
            r[order] = np.arange(1, len(scores) + 1)
            return r

        if self.mode == "lexical" or sem is None:
            final = lex
        elif self.mode == "semantic":
            final = sem
        else:
            rl, rs = ranks(lex), ranks(sem)
            final = [1 / (self.rrf_k + a) + 1 / (self.rrf_k + b) for a, b in zip(rl, rs)]

        top = np.argsort(final)[::-1][:k]
        return [Hit(self.chunks[i], float(final[i]), float(lex[i]),
                    float(sem[i]) if sem is not None else None) for i in top]
