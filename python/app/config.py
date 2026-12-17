"""All settings come from environment variables, so the same code runs on a laptop, Colab or Docker."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    # --- vector database (Qdrant) ---
    qdrant_url: str | None      # e.g. http://localhost:6333 ; None = embedded local mode (no server needed)
    qdrant_path: str            # folder for embedded mode, or ":memory:"
    collection: str
    # --- embeddings ---
    embedding_provider: str     # "hash" (offline demo) or "ollama" (real semantic embeddings)
    ollama_url: str
    ollama_embed_model: str
    # --- generation (/ask) ---
    llm_provider: str           # "extractive" (no LLM), "ollama" or "anthropic"
    ollama_chat_model: str
    anthropic_model: str
    anthropic_api_key: str | None
    # --- chunking ---
    chunk_size: int
    chunk_overlap: int
    max_upload_mb: int


def get_settings() -> Settings:
    e = os.getenv
    default_path = str(Path(__file__).resolve().parent.parent / "qdrant_data")
    return Settings(
        qdrant_url=e("QDRANT_URL") or None,
        qdrant_path=e("QDRANT_PATH", default_path),
        collection=e("QDRANT_COLLECTION", "documents"),
        embedding_provider=e("EMBEDDING_PROVIDER", "hash").lower(),
        ollama_url=e("OLLAMA_URL", "http://localhost:11434").rstrip("/"),
        ollama_embed_model=e("OLLAMA_EMBED_MODEL", "nomic-embed-text"),
        llm_provider=e("LLM_PROVIDER", "extractive").lower(),
        ollama_chat_model=e("OLLAMA_CHAT_MODEL", "llama3.2"),
        anthropic_model=e("ANTHROPIC_MODEL", "claude-sonnet-5-5"),
        anthropic_api_key=e("ANTHROPIC_API_KEY") or None,
        chunk_size=int(e("CHUNK_SIZE", "800")),
        chunk_overlap=int(e("CHUNK_OVERLAP", "100")),
        max_upload_mb=int(e("MAX_UPLOAD_MB", "20")),
    )
