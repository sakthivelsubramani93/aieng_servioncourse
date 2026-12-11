"""Small helpers for talking to a local Ollama server."""
from .client import ask, chat_raw, embed, cosine, wait_for_server, save_df, MODEL, EMBED_MODEL
from .safety import redact

__all__ = ["ask", "chat_raw", "embed", "cosine", "wait_for_server", "save_df",
           "redact", "MODEL", "EMBED_MODEL"]
