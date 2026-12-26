"""Exercise a running API. Standard library only. Usage: smoke_test.py [base_url]"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
KEY = os.environ.get("APP_API_KEY", "")


def request(path, body=None, key=KEY):
    req = urllib.request.Request(
        BASE + path,
        json.dumps(body).encode() if body else None,
        {"Content-Type": "application/json", "X-API-Key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


checks = [
    ("health", request("/health"), 200, "ok"),
    ("answer", request("/ask", {"question": "annual leave"}), 200, "20 days"),
    ("no data", request("/ask", {"question": "quantum physics"}), 200, "no_data"),
    ("empty question", request("/ask", {"question": ""}), 422, "question"),
]
if KEY:
    checks.append(
        ("wrong key", request("/ask", {"question": "annual leave"}, "wrong"), 401, "API key")
    )
failed = 0
for name, (status, body), want, text in checks:
    ok = status == want and text in json.dumps(body)
    failed += not ok
    print("PASS" if ok else "FAIL", name, status, json.dumps(body)[:160])
sys.exit(bool(failed))
