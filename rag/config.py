"""All settings come from environment variables (or keyword overrides), so one codebase runs on a laptop, Colab or a server."""
import os
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Retrieval gate thresholds differ per embedding model because cosine scores are not comparable across models.
# These are STARTING POINTS: tune them with `python scripts/run_eval.py` on your own questions.
DEFAULT_MIN_VECTOR_SCORE = {"sbert": 0.30, "hash": 0.25}


@dataclass(frozen=True)
class Settings:
    kb_dir: str
    index_dir: str
    embedder: str                 # "sbert" (real model) or "hash" (offline stand-in)
    sbert_model: str
    llm_provider: str             # "auto" | "anthropic" | "ollama" | "extractive"
    anthropic_model: str
    anthropic_api_key: str | None
    ollama_url: str
    ollama_model: str
    top_k: int                    # chunks that may enter the prompt
    candidates: int               # candidates fetched per retriever before fusion
    context_token_budget: int     # max tokens of retrieved context in the prompt
    min_vector_score: float       # relevance gate: cosine similarity at or above this counts as relevant
    min_coverage: float           # relevance gate: share of (idf-weighted) query terms found in the chunk
    chunk_size: int
    chunk_overlap: int
    chunk_strategy: str           # "heading" | "recursive" | "fixed" | "semantic"
    fallbacks: bool               # query-expansion and extractive fallbacks on/off

    @property
    def resolved_llm(self) -> str:
        if self.llm_provider == "auto":
            return "anthropic" if self.anthropic_api_key else "extractive"
        return self.llm_provider


def get_settings(**overrides) -> Settings:
    e = os.getenv
    embedder = e("EMBEDDER", "sbert").lower()
    s = Settings(
        kb_dir=e("KB_DIR", str(ROOT / "kb")),
        index_dir=e("INDEX_DIR", str(ROOT / ".index")),
        embedder=embedder,
        sbert_model=e("SBERT_MODEL", "all-MiniLM-L6-v2"),
        llm_provider=e("LLM_PROVIDER", "auto").lower(),
        anthropic_model=e("ANTHROPIC_MODEL", "claude-sonnet-5-5"),
        anthropic_api_key=e("ANTHROPIC_API_KEY") or None,
        ollama_url=e("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        ollama_model=e("OLLAMA_MODEL", "llama3.2"),
        top_k=int(e("TOP_K", "4")),
        candidates=int(e("CANDIDATES", "12")),
        context_token_budget=int(e("CONTEXT_TOKEN_BUDGET", "1200")),
        min_vector_score=float(e("MIN_VECTOR_SCORE", DEFAULT_MIN_VECTOR_SCORE.get(embedder, 0.30))),
        min_coverage=float(e("MIN_COVERAGE", "0.6")),
        chunk_size=int(e("CHUNK_SIZE", "700")),
        chunk_overlap=int(e("CHUNK_OVERLAP", "80")),
        chunk_strategy=e("CHUNK_STRATEGY", "heading").lower(),
        fallbacks=e("FALLBACKS", "1").lower() not in ("0", "false", "no", "off"),
    )
    return replace(s, **overrides) if overrides else s
