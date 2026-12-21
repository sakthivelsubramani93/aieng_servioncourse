"""Ollama client (used by LangGraph) + the validate-and-retry helper for structured output (Day 5 pattern).

CrewAI talks to the same Ollama server through its own LLM class (see multiagent/crew/build.py).
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Optional, TypeVar

import requests
from pydantic import BaseModel, ValidationError

from .json_utils import extract_json

log = logging.getLogger("multiagent")
T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = os.getenv("LLM_MODEL", "llama3.1:8b")


def default_host() -> str:
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    return host if host.startswith("http") else f"http://{host}"


@dataclass
class ChatResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass
class OllamaClient:
    model: str = DEFAULT_MODEL
    host: str = field(default_factory=default_host)
    embed_model: str = field(default_factory=lambda: os.getenv("EMBED_MODEL", "nomic-embed-text"))
    timeout: float = 300
    usage: dict = field(default_factory=lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})

    def chat(self, messages, *, schema: dict | None = None, temperature: float = 0.0,
             max_tokens: int = 1000) -> ChatResult:
        body = {"model": self.model, "messages": messages, "stream": False,
                "options": {"temperature": temperature, "num_predict": max_tokens,
                            "num_ctx": int(os.getenv("NUM_CTX", "8192"))}}
        if schema:
            body["format"] = schema                       # constrained JSON output
        r = requests.post(f"{self.host}/api/chat", json=body, timeout=self.timeout)
        r.raise_for_status()
        d = r.json()
        res = ChatResult(d["message"]["content"], d.get("prompt_eval_count", 0), d.get("eval_count", 0))
        self.usage["calls"] += 1
        self.usage["prompt_tokens"] += res.prompt_tokens
        self.usage["completion_tokens"] += res.completion_tokens
        return res

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = requests.post(f"{self.host}/api/embed", json={"model": self.embed_model, "input": texts},
                          timeout=self.timeout)
        r.raise_for_status()
        return r.json()["embeddings"]


class StructuredOutputError(Exception):
    def __init__(self, message: str, attempts: list):
        super().__init__(message)
        self.attempts = attempts


def structured(client, system: str, user: str, model_cls: type[T], *, max_attempts: int = 3,
               validator: Optional[Callable[[T], Optional[str]]] = None, max_tokens: int = 1200) -> T:
    """Ask for JSON matching `model_cls`; validate; on failure feed the error back and retry.
    `validator` runs extra semantic checks (e.g. citations) and returns an error string or None."""
    schema = model_cls.model_json_schema()
    messages = [{"role": "system", "content": system + "\n\nReply with ONE JSON object only, matching this "
                 "JSON Schema (no markdown, no commentary):\n" + json.dumps(schema)},
                {"role": "user", "content": user}]
    errors: list[str] = []
    for _ in range(max_attempts):
        raw = client.chat(messages, schema=schema, temperature=0.0, max_tokens=max_tokens).text
        try:
            obj = model_cls.model_validate(extract_json(raw))
            problem = validator(obj) if validator else None
        except (ValueError, ValidationError) as e:
            obj, problem = None, f"Invalid output: {str(e)[:500]}"
        if problem is None:
            return obj
        errors.append(problem)
        log.warning("structured output rejected: %s", problem)
        messages += [{"role": "assistant", "content": raw[:2000]},
                     {"role": "user", "content": f"{problem}\nReturn the corrected JSON object only."}]
    raise StructuredOutputError(f"No valid {model_cls.__name__} after {max_attempts} attempts: {errors[-1]}", errors)
