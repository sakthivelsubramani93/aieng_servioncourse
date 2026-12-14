"""Exception types used by the connector."""
from __future__ import annotations


class LLMConnectorError(Exception):
    """Base class for all connector errors."""


class ProviderError(LLMConnectorError):
    """The provider call failed (network, auth, rate limit, bad request...)."""

    def __init__(self, message: str, *, retryable: bool = False, status: int | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.status = status


class StructuredOutputError(LLMConnectorError):
    """All attempts were used and no valid, schema-conforming output was produced."""

    def __init__(self, message: str, attempts: list):
        super().__init__(message)
        self.attempts = attempts
