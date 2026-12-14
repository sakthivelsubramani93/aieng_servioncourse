"""LLMConnector: provider-independent, schema-validated JSON with automatic retries."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from .base import LLMProvider
from .errors import ProviderError, StructuredOutputError
from .json_utils import extract_json

log = logging.getLogger("llm_connector")
T = TypeVar("T", bound=BaseModel)

DEFAULT_SYSTEM = (
    "You are a precise data-extraction engine. Reply with ONE JSON object that conforms "
    "to the JSON Schema below. Output JSON only: no markdown fences, no commentary. "
    "Use null for unknown optional fields; never invent facts that are not in the input."
)


@dataclass
class Attempt:
    number: int
    raw: str | None
    error: str | None          # None means this attempt succeeded
    latency_s: float


@dataclass
class GenerationResult(Generic[T]):
    data: T
    provider: str
    model: str
    attempts: list[Attempt] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def retries_used(self) -> int:
        return len(self.attempts) - 1


def _format_validation_error(e: ValidationError) -> str:
    return "\n".join(f"- {'.'.join(str(p) for p in err['loc']) or '(root)'}: {err['msg']}"
                     for err in e.errors())


class LLMConnector:
    def __init__(self, provider: LLMProvider, *, max_attempts: int = 3,
                 backoff_s: float = 1.0, sleep: Callable[[float], None] = time.sleep):
        self.provider = provider
        self.max_attempts = max_attempts
        self.backoff_s = backoff_s
        self._sleep = sleep

    # ---- public API -------------------------------------------------------
    def generate(self, prompt: str, schema: type[T], **kw) -> T:
        """Return a validated instance of `schema`, or raise."""
        return self.generate_with_meta(prompt, schema, **kw).data

    def generate_with_meta(self, prompt: str, schema: type[T], *, system: str | None = None,
                           temperature: float = 0.0, max_tokens: int = 1024) -> GenerationResult[T]:
        json_schema = schema.model_json_schema()
        messages = self._build_messages(prompt, system, json_schema)
        attempts: list[Attempt] = []
        tin = tout = 0

        for n in range(1, self.max_attempts + 1):
            last = n == self.max_attempts
            t0 = time.perf_counter()

            # 1) call the provider
            try:
                resp = self.provider.complete(messages, schema=json_schema,
                                              temperature=temperature, max_tokens=max_tokens)
            except ProviderError as e:
                attempts.append(Attempt(n, None, f"provider error: {e}", time.perf_counter() - t0))
                if not e.retryable:
                    raise
                if last:
                    raise StructuredOutputError(
                        f"Provider kept failing after {n} attempts: {e}", attempts) from e
                delay = self.backoff_s * 2 ** (n - 1)
                log.warning("attempt %d: provider error (%s); retrying in %.1fs", n, e, delay)
                self._sleep(delay)
                continue

            tin += resp.input_tokens or 0
            tout += resp.output_tokens or 0

            # 2) parse + 3) validate
            error = None
            try:
                obj = extract_json(resp.text)
                parsed = schema.model_validate(obj)
            except ValueError as e:           # includes json errors and pydantic ValidationError
                error = (_format_validation_error(e) if isinstance(e, ValidationError)
                         else f"Output was not valid JSON: {e}")
            else:
                attempts.append(Attempt(n, resp.text, None, resp.latency_s))
                return GenerationResult(parsed, resp.provider, resp.model, attempts, tin, tout)

            attempts.append(Attempt(n, resp.text, error, resp.latency_s))
            log.warning("attempt %d failed validation:\n%s", n, error)
            if last:
                raise StructuredOutputError(
                    f"No valid output after {n} attempts. Last error:\n{error}", attempts)

            # 4) retry with the error fed back to the model (self-repair)
            messages = messages + [
                {"role": "assistant", "content": resp.text[:2000]},
                {"role": "user", "content": (
                    "Your previous reply was rejected for these reasons:\n"
                    f"{error}\n\nReturn ONLY the corrected JSON object that satisfies the schema.")},
            ]

        raise AssertionError("unreachable")

    # ---- helpers ----------------------------------------------------------
    @staticmethod
    def _build_messages(prompt: str, system: str | None, json_schema: dict) -> list[dict]:
        sys_text = (system or DEFAULT_SYSTEM) + "\n\nJSON Schema:\n" + json.dumps(json_schema, indent=2)
        return [{"role": "system", "content": sys_text}, {"role": "user", "content": prompt}]
