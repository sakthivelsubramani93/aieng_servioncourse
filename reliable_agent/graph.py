"""LangGraph workflow: retriever agent -> answer agent -> (fallback)."""

import asyncio
import logging
import uuid
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .resilience import REQUEST_ID, InvalidResponse, Policy, ServiceFailed, TTLCache, call, event
from .services import LLM, Retriever

FALLBACK = (
    "I can't complete this request right now. Please try again later and quote your request ID."
)
NO_DATA = "I couldn't find information about that in the knowledge base."


class State(TypedDict, total=False):
    tenant: str
    question: str
    docs: list
    answer: str
    status: str  # ok | degraded | no_data | fallback
    error: str


class ReliableAgent:
    def __init__(
        self,
        retriever=None,
        primary=None,
        backup=None,
        policy=None,
        limiter=None,
        sleep=asyncio.sleep,
        deadline=45.0,
        cache=None,
    ):
        self.retriever = retriever or Retriever()
        self.primary = primary or LLM("primary")
        self.backup = backup or LLM("backup")
        self.policy, self.limiter, self.sleep = policy or Policy(), limiter, sleep
        self.deadline, self.cache = deadline, cache or TTLCache()
        g = StateGraph(State)
        g.add_node("retrieve", self.retrieve)
        g.add_node("respond", self.respond)
        g.add_node("fallback", self.fallback)
        g.add_edge(START, "retrieve")
        g.add_conditional_edges("retrieve", self.route, ["respond", "fallback", END])
        g.add_conditional_edges("respond", self.route_answer, ["fallback", END])
        g.add_edge("fallback", END)
        self.graph = g.compile()

    async def _call(self, name, fn):
        return await call(name, fn, self.policy, self.limiter, self.sleep)

    async def retrieve(self, s):
        key = ("docs", s["tenant"], s["question"])
        docs = self.cache.get(key)
        if docs is None:
            try:
                docs = await self._call(
                    "retrieve", lambda: self.retriever.search(s["tenant"], s["question"])
                )
            except ServiceFailed as e:
                return {"error": str(e)}
            self.cache.put(key, docs)
        else:
            event("cache_hit", operation="retrieve")
        if not docs:
            return {"docs": [], "answer": NO_DATA, "status": "no_data"}
        return {"docs": docs}

    async def respond(self, s):
        key = ("answer", s["tenant"], s["question"], tuple(s["docs"]))
        if (hit := self.cache.get(key)) is not None:
            event("cache_hit", operation="llm")
            return {"answer": hit, "status": "ok"}
        for llm, status in ((self.primary, "ok"), (self.backup, "degraded")):

            async def invoke(llm=llm):
                text = await llm.answer(s["question"], s["docs"])
                if not isinstance(text, str) or not text.strip():
                    raise InvalidResponse("empty")
                return text

            try:
                text = await self._call(f"llm:{llm.name}", invoke)
            except ServiceFailed as e:
                error = str(e)
                continue
            if status == "ok":  # never cache degraded answers
                self.cache.put(key, text)
            return {"answer": text, "status": status}
        return {"error": error}

    def route(self, s):
        return "fallback" if s.get("error") else END if s.get("status") == "no_data" else "respond"

    def route_answer(self, s):
        return "fallback" if s.get("error") else END

    async def fallback(self, s):
        event("fallback", logging.ERROR, cause=s.get("error"))
        return {"answer": FALLBACK, "status": "fallback"}

    async def run(self, question, tenant="acme"):
        rid = uuid.uuid4().hex
        token = REQUEST_ID.set(rid)
        try:
            question = " ".join(question.lower().split())
            if not question or len(question) > 500:
                return {
                    "request_id": rid,
                    "status": "rejected",
                    "answer": "Please send 1-500 characters.",
                }
            event("request_start", tenant=tenant)
            out = await asyncio.wait_for(
                self.graph.ainvoke({"tenant": tenant, "question": question}), self.deadline
            )
            status, answer = out["status"], out["answer"]
        except TimeoutError:
            event("fallback", logging.ERROR, cause="workflow_deadline")
            status, answer = "fallback", FALLBACK
        except Exception as e:  # last line of defence: log the type only
            event("fallback", logging.ERROR, cause=type(e).__name__)
            status, answer = "fallback", FALLBACK
        finally:
            REQUEST_ID.reset(token)
        return {"request_id": rid, "status": status, "answer": answer}
