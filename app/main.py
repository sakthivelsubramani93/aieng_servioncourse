import hmac
import logging
import sys

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

from reliable_agent.graph import ReliableAgent
from reliable_agent.resilience import Policy, RateLimiter, log

from .config import load


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def create_app(settings=None):
    s = settings or load()  # fails fast on bad configuration
    handler = logging.StreamHandler(sys.stdout)  # containers log to stdout
    log.handlers, log.propagate = [handler], False
    log.setLevel(s.log_level)
    agent = ReliableAgent(
        policy=Policy(timeout=s.llm_timeout), limiter=RateLimiter(rate=s.rate_per_second)
    )
    dev = s.env == "development"
    app = FastAPI(
        title="RAG agent",
        docs_url="/docs" if dev else None,
        redoc_url=None,
        openapi_url="/openapi.json" if dev else None,
    )

    @app.get("/health")
    def health():
        return {"status": "ok", "environment": s.env}

    @app.post("/ask")
    async def ask(body: Ask, response: Response, x_api_key: str = Header(default="")):
        if s.api_key and not hmac.compare_digest(x_api_key.encode(), s.api_key.encode()):
            raise HTTPException(401, "invalid or missing API key")
        out = await agent.run(body.question, s.tenant)  # tenant is server-side, not client input
        response.headers["X-Request-ID"] = out["request_id"]
        if out["status"] == "fallback":
            response.status_code = 503
        return out

    return app
