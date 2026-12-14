"""Any OpenAI-compatible Chat Completions API: OpenAI, Groq, Together, vLLM, LM Studio,
and Ollama's /v1 endpoint. Change `base_url` to switch."""
from __future__ import annotations

import os
import time

from ..base import LLMProvider, LLMResponse
from ..errors import ProviderError
from ..http import post_json


class OpenAICompatProvider(LLMProvider):
    name = "openai"

    def __init__(self, model: str | None = None, base_url: str | None = None,
                 api_key: str | None = None, response_format: str = "json_object",
                 token_param: str = "max_tokens", timeout: float = 120):
        """response_format: "json_object" (widely supported), "json_schema" (strict servers), or "none".
        token_param: some newer OpenAI models want "max_completion_tokens"."""
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.response_format = response_format
        self.token_param = token_param
        self.timeout = timeout

    def complete(self, messages, *, schema=None, temperature=0.0, max_tokens=1024):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        elif "api.openai.com" in self.base_url:
            raise ProviderError("OPENAI_API_KEY is not set", retryable=False)

        body = {"model": self.model, "messages": messages, "temperature": temperature,
                self.token_param: max_tokens}
        if self.response_format == "json_object":
            body["response_format"] = {"type": "json_object"}
        elif self.response_format == "json_schema" and schema:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "output", "schema": schema}}

        t0 = time.perf_counter()
        data = post_json(f"{self.base_url}/chat/completions", json=body,
                         headers=headers, timeout=self.timeout)
        usage = data.get("usage") or {}
        return LLMResponse(
            text=data["choices"][0]["message"]["content"] or "", model=self.model,
            provider=self.name, input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"), latency_s=time.perf_counter() - t0)
