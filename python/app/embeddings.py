"""
Embeddings turn text into vectors so that similar meaning = nearby vectors.

Two providers:
  * OllamaEmbedder - real neural embeddings from a local Ollama server (nomic-embed-text). Use this for real work.
  * HashEmbedder   - deterministic, offline, zero-setup "hashing trick" bag-of-words vectors. It matches shared
                     WORDS, not meaning, so it is only a stand-in that lets the whole pipeline run anywhere.
                     (The C# project implements the identical algorithm.)
"""
import math
import re
from collections import Counter

import httpx

STOPWORDS = set("""a an the is are was were be been to of in on for and or if it its this that these those
i you we they my your our can do does did how what when where which who whom will would should about
with from at by as not no me us there so than then also any have has had why get got please help""".split())


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokenize(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def fnv1a(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


class HashEmbedder:
    name = "hash"

    def __init__(self, dim: int = 384):
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        toks = tokenize(text)
        feats = Counter(toks)
        feats.update(Counter(f"{a}_{b}" for a, b in zip(toks, toks[1:])))   # bigrams capture a bit of word order
        vec = [0.0] * self.dim
        for f, count in feats.items():
            h = fnv1a(f)
            weight = (1.0 + math.log(count)) * (0.5 if "_" in f else 1.0)
            vec[h % self.dim] += weight if ((h >> 16) & 1) == 0 else -weight
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class OllamaEmbedder:
    def __init__(self, url: str, model: str):
        self.url, self.model = url, model
        self.name = f"ollama:{model}"
        # nomic-embed-text was trained with task prefixes; they measurably improve retrieval
        self._doc_prefix = "search_document: " if model.startswith("nomic") else ""
        self._query_prefix = "search_query: " if model.startswith("nomic") else ""

    def _call(self, inputs: list[str]) -> list[list[float]]:
        try:
            r = httpx.post(f"{self.url}/api/embed", json={"model": self.model, "input": inputs}, timeout=120)
            r.raise_for_status()
        except httpx.HTTPError as ex:
            raise RuntimeError(
                f"Ollama embedding call failed ({ex}). Is Ollama running at {self.url} and "
                f"did you run `ollama pull {self.model}`?") from ex
        return r.json()["embeddings"]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._call([self._doc_prefix + t for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._call([self._query_prefix + text])[0]


def build_embedder(settings):
    if settings.embedding_provider == "ollama":
        return OllamaEmbedder(settings.ollama_url, settings.ollama_embed_model)
    if settings.embedding_provider == "hash":
        return HashEmbedder()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER '{settings.embedding_provider}' (use 'hash' or 'ollama')")
