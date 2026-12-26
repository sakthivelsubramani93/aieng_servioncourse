"""Simulated retrieval tool and LLM with scripted failures."""

import asyncio

from .resilience import PermanentError, RateLimitError, TransientError


class Flaky:
    """script is consumed one entry per call: ok, down, slow, 429, auth, empty, crash."""

    def __init__(self, script=()):
        self.script, self.calls = list(script), 0

    async def behave(self):
        self.calls += 1
        step = self.script.pop(0) if self.script else "ok"
        if step == "down":
            raise TransientError("unavailable")
        if step == "429":
            raise RateLimitError(retry_after=2)
        if step == "auth":
            raise PermanentError("bad credentials")
        if step == "crash":
            raise RuntimeError("internal detail: db=10.0.0.5")
        if step == "slow":
            await asyncio.sleep(60)
        return step


DOCS = {
    "acme": ["Annual leave is 20 days per year.", "Laptop issues go to the IT helpdesk."],
    "globex": ["Annual leave is 25 days per year."],
}


class Retriever(Flaky):
    async def search(self, tenant, question):
        await self.behave()
        words = {w for w in question.lower().split() if len(w) > 3}
        return [d for d in DOCS.get(tenant, []) if any(w in d.lower() for w in words)]


class LLM(Flaky):
    def __init__(self, name, script=()):
        super().__init__(script)
        self.name = name

    async def answer(self, question, docs):
        if await self.behave() == "empty":
            return ""
        return f"[{self.name}] " + " ".join(docs)
