"""The common interface every provider implements (model abstraction)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_s: float = 0.0


class LLMProvider(ABC):
    """Turn a list of chat messages into text. Nothing else.

    Messages are plain dicts: {"role": "system"|"user"|"assistant", "content": str}.
    `schema` is an optional JSON Schema dict; providers that support native
    structured output use it, others ignore it (the connector still validates).
    """

    name: str = "base"
    model: str = ""

    @abstractmethod
    def complete(self, messages: list[dict], *, schema: dict | None = None,
                 temperature: float = 0.0, max_tokens: int = 1024) -> LLMResponse:
        ...
