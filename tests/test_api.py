import unittest

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY = "k" * 24
ASK = {"question": "annual leave"}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(create_app(Settings(api_key=KEY, log_level="CRITICAL")))

    def test_health(self):
        self.assertEqual(self.c.get("/health").json()["status"], "ok")

    def test_answer_has_request_id(self):
        r = self.c.post("/ask", json=ASK, headers={"X-API-Key": KEY})
        self.assertEqual(r.headers["X-Request-ID"], r.json()["request_id"])
        self.assertIn("20 days", r.json()["answer"])

    def test_auth_required(self):
        self.assertEqual(self.c.post("/ask", json=ASK).status_code, 401)

    def test_invalid_body(self):
        self.assertEqual(self.c.post("/ask", json={"question": ""}).status_code, 422)

    def test_production_requires_key(self):
        with self.assertRaises(ValueError):
            Settings(env="production")

    def test_production_hides_docs(self):
        c = TestClient(create_app(Settings(env="production", api_key=KEY)))
        self.assertEqual(c.get("/docs").status_code, 404)

    def test_key_not_in_repr(self):
        self.assertNotIn(KEY, repr(Settings(api_key=KEY)))


if __name__ == "__main__":
    unittest.main()
