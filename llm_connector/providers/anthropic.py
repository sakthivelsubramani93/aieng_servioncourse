"""Anthropic Messages API over plain HTTP (no SDK needed).
The schema is conveyed through the prompt; the connector validates the result."""
from __future__ import annotations

import os
import time

from ..base import LLMProvider, LLMResponse
from ..errors import ProviderError
from ..http import post_json


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, model: str | None = None, api_key: str | None = None, timeout: float = 120):
        # Model names change over time; override with ANTHROPIC_MODEL or the argument.
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.timeout = timeout

    def complete(self, messages, *, schema=None, temperature=0.0, max_tokens=1024):
        if not self.api_key:
            raise ProviderError("ANTHROPIC_API_KEY is not set", retryable=False)
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        chat = [m for m in messages if m["role"] != "system"]
        body = {"model": self.model, "max_tokens": max_tokens, "temperature": temperature,
                "messages": chat}
        if system:
            body["system"] = system
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
        t0 = time.perf_counter()
        data = post_json("https://api.anthropic.com/v1/messages", json=body,
                         headers=headers, timeout=self.timeout)
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage") or {}
        return LLMResponse(text=text, model=self.model, provider=self.name,
                           input_tokens=usage.get("input_tokens"),
                           output_tokens=usage.get("output_tokens"),
                           latency_s=time.perf_counter() - t0)
