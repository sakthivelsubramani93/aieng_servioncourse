"""Retry, exponential backoff, timeout, rate limiting, TTL cache and structured logging."""

import asyncio
import json
import logging
import random
import time
from contextvars import ContextVar
from dataclasses import dataclass

REQUEST_ID = ContextVar("request_id", default="-")
log = logging.getLogger("reliable_agent")


def event(name, level=logging.INFO, **fields):
    """JSON log line. Only pass safe metadata: never prompts, secrets or exception messages."""
    log.log(level, json.dumps({"request_id": REQUEST_ID.get(), "event": name, **fields}))


class TransientError(Exception):
    """Worth retrying: network failure, 5xx."""


class PermanentError(Exception):
    """Never retried: bad request, bad credentials."""


class InvalidResponse(TransientError):
    """The service answered with unusable data."""


class RateLimitError(TransientError):
    def __init__(self, retry_after=None):
        super().__init__("rate limited")
        self.retry_after = retry_after


class ServiceFailed(Exception):
    def __init__(self, operation, reason):
        super().__init__(f"{operation}: {reason}")
        self.operation, self.reason = operation, reason


@dataclass
class Policy:
    attempts: int = 4  # 1 call + 3 retries, waiting 1, 2, 4 seconds
    base_delay: float = 1.0
    max_delay: float = 8.0
    timeout: float = 10.0  # per attempt
    jitter: float = 0.0  # set around 0.2 in production to spread retries


class RateLimiter:
    """Client-side token bucket: waits before a call would exceed the quota."""

    def __init__(self, rate=5.0, burst=5, clock=time.monotonic, sleep=asyncio.sleep):
        self.rate, self.burst, self.clock, self.sleep = rate, burst, clock, sleep
        self.tokens, self.last = float(burst), clock()

    async def acquire(self):
        while True:
            now = self.clock()
            self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
            self.last = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            await self.sleep((1 - self.tokens) / self.rate)


async def call(operation, fn, policy, limiter=None, sleep=asyncio.sleep):
    """Run async fn() with retries. Use only for idempotent (read-only) operations."""
    for attempt in range(1, policy.attempts + 1):
        if limiter:
            await limiter.acquire()
        try:
            result = await asyncio.wait_for(fn(), policy.timeout)
            event("call_ok", operation=operation, attempt=attempt)
            return result
        except PermanentError as e:
            event("call_failed", logging.ERROR, operation=operation, error=type(e).__name__)
            raise ServiceFailed(operation, "permanent") from e
        except (TimeoutError, TransientError, ConnectionError) as e:
            reason = (
                "timeout"
                if isinstance(e, asyncio.TimeoutError)
                else "rate_limit"
                if isinstance(e, RateLimitError)
                else type(e).__name__
            )
            event(
                "attempt_failed",
                logging.WARNING,
                operation=operation,
                attempt=attempt,
                error=reason,
            )
            if attempt == policy.attempts:
                raise ServiceFailed(operation, reason) from e
            delay = min(policy.base_delay * 2 ** (attempt - 1), policy.max_delay)
            hint = getattr(e, "retry_after", None)
            if hint is not None:
                if hint > policy.max_delay:  # not worth blocking the user
                    raise ServiceFailed(operation, reason) from e
                delay = max(delay, hint)
            delay += random.uniform(0, policy.jitter * delay)
            event("backoff", operation=operation, seconds=round(delay, 2))
            await sleep(delay)


class TTLCache:
    def __init__(self, ttl=300, max_items=256, clock=time.monotonic):
        self.ttl, self.max_items, self.clock, self.items = ttl, max_items, clock, {}

    def get(self, key):
        hit = self.items.get(key)
        if hit and self.clock() - hit[0] < self.ttl:
            return hit[1]
        self.items.pop(key, None)
        return None

    def put(self, key, value):
        if len(self.items) >= self.max_items:
            self.items.pop(next(iter(self.items)))
        self.items[key] = (self.clock(), value)
