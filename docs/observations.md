# Reliability observations

`retrieve -> respond (primary, then backup model) -> fallback`, all inside one workflow deadline.

- Short failures recover through retries, at the cost of latency: three retries add 7 s of waiting.
- Permanent errors skip retries, so bad credentials do not waste 7 s.
- Only successful, non-degraded answers are cached; keys include the tenant.
- Each attempt has a timeout and the whole request has a 45 s deadline, so the worst case is bounded.
- Retries are safe here because every operation is read-only. Writes need idempotency keys.

Next improvements: circuit breaker to stop calling a service that stays down, jitter in production, shared cache and rate limiter (both are per process), metrics for retry and fallback rates.

Timeouts cancel async calls only. Wrap blocking SDKs with their own timeout setting. If you use a real SDK that retries by itself, turn that off to avoid multiplied attempts, and map its errors to `TransientError`, `RateLimitError` or `PermanentError`.

LangGraph also has a built-in `RetryPolicy`; the retry logic is kept explicit here so delays, rate-limit hints and fallbacks can be tested directly.
