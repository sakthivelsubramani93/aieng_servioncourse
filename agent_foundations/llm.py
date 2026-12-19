"""LLM clients: local Ollama (free, open-weight) and a scripted client for tests/offline demos."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import requests


@dataclass
class ChatResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class OllamaClient:
    def __init__(self, model: str | None = None, embed_model: str | None = None,
                 host: str | None = None, timeout: float = 300):
        self.model = model or os.getenv("LLM_MODEL", "llama3.2:3b")
        self.embed_model = embed_model or os.getenv("EMBED_MODEL", "nomic-embed-text")
        host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.host = host if host.startswith("http") else f"http://{host}"
        self.timeout = timeout

    def chat(self, messages, *, schema: dict | None = None, temperature: float = 0.0,
             max_tokens: int = 700) -> ChatResult:
        body = {"model": self.model, "messages": messages, "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens}}
        if schema:
            body["format"] = schema               # constrained JSON output
        r = requests.post(f"{self.host}/api/chat", json=body, timeout=self.timeout)
        r.raise_for_status()
        d = r.json()
        return ChatResult(d["message"]["content"], d.get("prompt_eval_count", 0), d.get("eval_count", 0))

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = requests.post(f"{self.host}/api/embed",
                          json={"model": self.embed_model, "input": texts}, timeout=self.timeout)
        r.raise_for_status()
        return r.json()["embeddings"]


@dataclass
class ScriptedClient:
    """Deterministic stand-in: each chat() pops the next scripted string (or raises an Exception)."""
    responses: list
    model: str = "scripted"
    calls: list = field(default_factory=list)

    def chat(self, messages, *, schema=None, temperature=0.0, max_tokens=700) -> ChatResult:
        self.calls.append({"messages": [dict(m) for m in messages], "schema": schema})
        if not self.responses:
            raise AssertionError("ScriptedClient ran out of responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return ChatResult(item, 20, 10)

    def embed(self, texts):
        raise NotImplementedError("ScriptedClient has no embedding model")
