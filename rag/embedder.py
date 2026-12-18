"""
Embedders: text -> unit-length float32 vectors.

  sbert (default)  Sentence Transformers all-MiniLM-L6-v2: 384 dims, ~90 MB, downloaded from Hugging Face on first use.
  hash             offline stand-in that matches shared WORDS, not meaning. For tests and offline plumbing only.

There is deliberately no silent fallback: if the real model cannot load you get an error that says why.
"""
import math
import re
from collections import Counter

import numpy as np

from .textutil import content_tokens


def _fnv1a(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


class HashEmbedder:
    def __init__(self, dim: int = 384):
        self.name, self.dim = "hash", dim

    def _one(self, text: str) -> np.ndarray:
        toks = content_tokens(text)
        feats = Counter(toks)
        feats.update(Counter(f"{a}_{b}" for a, b in zip(toks, toks[1:])))
        v = np.zeros(self.dim, dtype="float64")
        for f, c in feats.items():
            h = _fnv1a(f)
            w = (1 + math.log(c)) * (0.5 if "_" in f else 1.0)
            v[h % self.dim] += w if ((h >> 16) & 1) == 0 else -w
        n = np.linalg.norm(v)
        return (v / n if n else v).astype("float32")

    def encode(self, texts, batch_size: int = 64) -> np.ndarray:
        texts = list(texts)
        return np.stack([self._one(t) for t in texts]) if texts else np.zeros((0, self.dim), "float32")


class SBERTEmbedder:
    def __init__(self, model_name: str):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as ex:
            raise RuntimeError("sentence-transformers is not installed: pip install sentence-transformers") from ex
        try:
            self.model = SentenceTransformer(model_name)
        except Exception as ex:
            raise RuntimeError(
                f"Could not load '{model_name}': {ex}\n"
                "The first run downloads the model (~90 MB) from Hugging Face, so it needs internet access. "
                "Offline? Use EMBEDDER=hash (plumbing only, no semantic understanding).") from ex
        self.name = model_name
        get_dim = getattr(self.model, "get_embedding_dimension", None) or self.model.get_sentence_embedding_dimension
        self.dim = int(get_dim())

    def encode(self, texts, batch_size: int = 64) -> np.ndarray:
        return self.model.encode(list(texts), batch_size=batch_size, normalize_embeddings=True,
                                 convert_to_numpy=True, show_progress_bar=False).astype("float32")


def build_embedder(settings):
    if settings.embedder == "hash":
        return HashEmbedder()
    if settings.embedder == "sbert":
        return SBERTEmbedder(settings.sbert_model)
    raise ValueError(f"Unknown EMBEDDER '{settings.embedder}' (use 'sbert' or 'hash')")
