import asyncio
import tempfile
import unittest

import httpx

from app.main import create_app


class ConcurrencyTests(unittest.TestCase):
    def test_parallel_turns_on_one_session_are_not_lost(self):
        async def scenario(db):
            transport = httpx.ASGITransport(app=create_app(db_path=db))
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
                first = (await c.post("/v1/requirements", json={"message": "voice"})).json()
                sid = first["session_id"]
                await asyncio.gather(
                    *(
                        c.post("/v1/requirements", json={"message": m, "session_id": sid})
                        for m in ("chat", "email")
                    )
                )
                return (await c.get(f"/v1/sessions/{sid}")).json()

        with tempfile.TemporaryDirectory() as tmp:
            session = asyncio.run(scenario(f"{tmp}/s.db"))
        self.assertEqual(len(session["history"]), 3)
        self.assertEqual(set(session["needs"]["channels"]), {"voice", "chat", "email"})
