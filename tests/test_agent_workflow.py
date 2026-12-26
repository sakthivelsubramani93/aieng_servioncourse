import logging
import unittest

from reliable_agent.graph import FALLBACK, ReliableAgent
from reliable_agent.resilience import Policy, RateLimiter, TTLCache, log
from reliable_agent.services import LLM, Retriever


class ReliabilityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.delays = []
        log.handlers, log.propagate = [logging.NullHandler()], False
        log.setLevel(logging.INFO)

    def agent(self, r=(), p=(), b=(), **kw):
        async def sleep(seconds):
            self.delays.append(seconds)

        kw.setdefault("policy", Policy(timeout=0.05))
        return ReliableAgent(Retriever(r), LLM("primary", p), LLM("backup", b), sleep=sleep, **kw)

    async def status(self, agent, expected, question="annual leave"):
        out = await agent.run(question)
        self.assertEqual(out["status"], expected)
        return out

    async def test_retry_with_backoff_1_2_4(self):
        a = self.agent(p=["down"] * 3)
        await self.status(a, "ok")
        self.assertEqual(self.delays, [1.0, 2.0, 4.0])
        self.assertEqual(a.primary.calls, 4)

    async def test_tool_retry(self):
        await self.status(self.agent(r=["down"]), "ok")

    async def test_timeout_recovers(self):
        await self.status(self.agent(p=["slow"]), "ok")

    async def test_rate_limit_honours_retry_after(self):
        await self.status(self.agent(p=["429"]), "ok")
        self.assertEqual(self.delays, [2])

    async def test_long_retry_after_goes_to_backup(self):
        a = self.agent(p=["429"], policy=Policy(max_delay=1))
        await self.status(a, "degraded")
        self.assertEqual(self.delays, [])

    async def test_permanent_error_not_retried(self):
        a = self.agent(p=["auth"])
        await self.status(a, "degraded")
        self.assertEqual(a.primary.calls, 1)

    async def test_invalid_response_retried(self):
        await self.status(self.agent(p=["empty"]), "ok")

    async def test_deterministic_fallback(self):
        out = await self.status(self.agent(p=["down"] * 4, b=["down"] * 4), "fallback")
        self.assertEqual(out["answer"], FALLBACK)

    async def test_crash_does_not_leak_details(self):
        with self.assertLogs(log, "ERROR") as logs:
            out = await self.status(self.agent(r=["crash"]), "fallback")
        self.assertNotIn("10.0.0.5", out["answer"] + str(logs.output))
        self.assertIn(out["request_id"], logs.output[0])

    async def test_workflow_deadline(self):
        await self.status(
            self.agent(p=["slow"], policy=Policy(timeout=30), deadline=0.1), "fallback"
        )

    async def test_cache_and_tenant_separation(self):
        a = self.agent()
        first, second = await a.run("annual leave"), await a.run("Annual   leave")
        self.assertEqual((a.retriever.calls, a.primary.calls), (1, 1))
        self.assertNotEqual(first["request_id"], second["request_id"])
        self.assertIn("25 days", (await a.run("annual leave", "globex"))["answer"])

    async def test_degraded_answer_not_cached(self):
        a = self.agent(p=["auth"])
        await self.status(a, "degraded")
        await self.status(a, "ok")

    async def test_cache_expires(self):
        now = [0]
        cache = TTLCache(ttl=10, clock=lambda: now[0])
        cache.put("k", "v")
        now[0] = 11
        self.assertIsNone(cache.get("k"))

    async def test_client_rate_limiter_waits(self):
        now, waits = [0.0], []

        async def sleep(s):
            waits.append(s)
            now[0] += s

        limiter = RateLimiter(rate=2, burst=1, clock=lambda: now[0], sleep=sleep)
        await limiter.acquire()
        await limiter.acquire()
        self.assertEqual(waits, [0.5])

    async def test_no_data_and_invalid_input(self):
        await self.status(self.agent(), "no_data", "quantum physics")
        await self.status(self.agent(), "rejected", "  ")


if __name__ == "__main__":
    unittest.main()
