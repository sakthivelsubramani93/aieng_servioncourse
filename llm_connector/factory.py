"""Pick a provider by name, so application code never imports a specific one."""
from __future__ import annotations

import os

from .base import LLMProvider
from .connector import LLMConnector
from .providers import AnthropicProvider, MockProvider, OllamaProvider, OpenAICompatProvider

_REGISTRY = {
    "ollama": OllamaProvider,
    "openai": OpenAICompatProvider,
    "openai_compat": OpenAICompatProvider,
    "anthropic": AnthropicProvider,
    "mock": MockProvider,
}


def get_provider(name: str | None = None, **kwargs) -> LLMProvider:
    name = (name or os.getenv("LLM_PROVIDER", "ollama")).lower()
    if name not in _REGISTRY:
        raise ValueError(f"Unknown provider '{name}'. Choose from: {sorted(_REGISTRY)}")
    return _REGISTRY[name](**kwargs)


def get_connector(provider: str | None = None, *, max_attempts: int = 3, **provider_kwargs) -> LLMConnector:
    return LLMConnector(get_provider(provider, **provider_kwargs), max_attempts=max_attempts)
