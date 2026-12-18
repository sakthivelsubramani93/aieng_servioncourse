"""
Embedders: text -> unit-length float32 vectors.

  sbert (default)  Sentence Transformers `all-MiniLM-L6-v2` (384 dims, ~90 MB, downloads from Hugging Face on first use)
  hash             offline stand-in that matches shared WORDS, not meaning. For tests and offline plumbing checks only:
                   it will NOT show semantic behaviour such as "puppy itching" ~ "fleas, dry skin".

Choose with the EMBEDDER env var (sbert | hash) and SBERT_MODEL for another model. There is deliberately no silent
fallback: if the real model cannot load you get an error that says why, instead of quietly worse results.
"""
import hashlib
import math
import os
import re
from collections import Counter
from pathlib import Path

import numpy as np

STOPWORDS = set("""a an the is are was were be been to of in on for and or if it its this that these those i you we they
my your our can do does did how what when where which who will would should about with from at by as not no""".split())


def _tokens(text: str) -> list[str]:
    toks = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOPWORDS:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if len(w) > 4 and w.endswith(suf):
                w = w[: -len(suf)]
                break
        toks.append(w)
    return toks


def _fnv1a(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


class HashEmbedder:
    def __init__(self, dim: int = 384):
        self.name, self.dim = "hash", dim

    def _one(self, text: str) -> np.ndarray:
        toks = _tokens(text)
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
        return np.stack([self._one(t) for t in texts]) if len(texts) else np.zeros((0, self.dim), "float32")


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
                "Offline? Use EMBEDDER=hash for a no-download stand-in (plumbing only, no semantic understanding).") from ex
        self.name = model_name
        get_dim = getattr(self.model, "get_embedding_dimension", None) or self.model.get_sentence_embedding_dimension
        self.dim = int(get_dim())

    def encode(self, texts, batch_size: int = 64) -> np.ndarray:
        return self.model.encode(list(texts), batch_size=batch_size, normalize_embeddings=True,
                                 convert_to_numpy=True, show_progress_bar=False).astype("float32")


def get_embedder(kind: str | None = None, model: str | None = None):
    kind = (kind or os.getenv("EMBEDDER", "sbert")).lower()
    if kind == "hash":
        return HashEmbedder()
    if kind == "sbert":
        return SBERTEmbedder(model or os.getenv("SBERT_MODEL", "all-MiniLM-L6-v2"))
    raise ValueError(f"Unknown EMBEDDER '{kind}' (use 'sbert' or 'hash')")


def encode_cached(embedder, texts: list[str], cache_dir: str | Path = ".cache") -> np.ndarray:
    """Embedding is the slow step; cache vectors on disk keyed by model name + exact texts."""
    key = hashlib.sha1((embedder.name + "\n" + "\n".join(texts)).encode()).hexdigest()[:16]
    path = Path(cache_dir) / f"emb_{key}.npy"
    if path.exists():
        return np.load(path)
    vecs = embedder.encode(texts)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, vecs)
    return vecs
