"""Scripted provider for tests and offline demos. Each call pops the next response;
an Exception instance in the list is raised instead (to simulate failures)."""
from __future__ import annotations

from ..base import LLMProvider, LLMResponse


class MockProvider(LLMProvider):
    name = "mock"

    def __init__(self, responses: list, model: str = "mock-1"):
        self.responses = list(responses)
        self.model = model
        self.calls: list[list[dict]] = []

    def complete(self, messages, *, schema=None, temperature=0.0, max_tokens=1024):
        self.calls.append([dict(m) for m in messages])
        if not self.responses:
            raise AssertionError("MockProvider ran out of scripted responses")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, model=self.model, provider=self.name,
                           input_tokens=0, output_tokens=0, latency_s=0.0)
