"""Local, free, open-weight models via Ollama (uses native JSON-schema constrained output)."""
from __future__ import annotations

import os
import time

from ..base import LLMProvider, LLMResponse
from ..http import post_json


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 300):
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.host = host if host.startswith("http") else f"http://{host}"
        self.timeout = timeout

    def complete(self, messages, *, schema=None, temperature=0.0, max_tokens=1024):
        body = {"model": self.model, "messages": messages, "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens}}
        if schema:
            body["format"] = schema          # constrained decoding to the schema
        t0 = time.perf_counter()
        data = post_json(f"{self.host}/api/chat", json=body, timeout=self.timeout)
        return LLMResponse(
            text=data["message"]["content"], model=self.model, provider=self.name,
            input_tokens=data.get("prompt_eval_count"), output_tokens=data.get("eval_count"),
            latency_s=time.perf_counter() - t0)
