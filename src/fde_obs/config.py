"""Central configuration + LLM factory."""
from __future__ import annotations

import os
from dataclasses import dataclass

try:  # optional .env support
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

DEFAULT_MODELS = {"openai": "gpt-4o-mini", "google": "gemini-2.5-flash"}
BAD_MODEL_NAME = "nonexistent-model-xyz"  # used by the `llm_error` scenario


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    temperature: float
    retrieval_timeout_s: float
    max_retries: int

    @classmethod
    def from_env(cls) -> "Settings":
        provider = os.getenv("LLM_PROVIDER", "openai").lower().strip()
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"LLM_PROVIDER must be one of {list(DEFAULT_MODELS)}, got '{provider}'")
        return cls(
            provider=provider,
            model=os.getenv("LLM_MODEL") or DEFAULT_MODELS[provider],
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
            retrieval_timeout_s=float(os.getenv("RETRIEVAL_TIMEOUT_S", "2.0")),
            max_retries=int(os.getenv("RETRIEVAL_MAX_RETRIES", "2")),
        )


def get_llm(model_override: str | None = None):
    """Return a chat model for the configured provider."""
    s = Settings.from_env()
    model = model_override or s.model
    if s.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model, temperature=s.temperature)
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=model, temperature=s.temperature)
