"""All settings come from environment variables. No secret has a default."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    api_key: str = field(default="", repr=False)  # never printed
    tenant: str = "acme"
    log_level: str = "INFO"
    llm_timeout: float = 10.0
    rate_per_second: float = 5.0

    def __post_init__(self):
        if self.env not in ("development", "production"):
            raise ValueError("APP_ENV must be development or production")
        if self.env == "production" and len(self.api_key) < 16:
            raise ValueError("production requires APP_API_KEY with at least 16 characters")
        if self.llm_timeout <= 0 or self.rate_per_second <= 0:
            raise ValueError("LLM_TIMEOUT and RATE_LIMIT_PER_SECOND must be positive")


def load():
    e = os.environ
    return Settings(
        e.get("APP_ENV", "development"),
        e.get("APP_API_KEY", ""),
        e.get("APP_TENANT", "acme"),
        e.get("LOG_LEVEL", "INFO").upper(),
        float(e.get("LLM_TIMEOUT", "10")),
        float(e.get("RATE_LIMIT_PER_SECOND", "5")),
    )
