"""Run each acceptance scenario and record expected vs actual."""
import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

rows = ["# Acceptance scenario results", "",
        "| ID | Scenario | Expected | Actual | Result |", "|---|---|---|---|---|"]
with tempfile.TemporaryDirectory() as tmp:
    client = TestClient(create_app(db_path=f"{tmp}/s.db"))
    for case in json.loads(Path("data/acceptance.json").read_text()):
        session = None
        for turn in case["turns"]:
            d = client.post("/v1/requirements",
                            json={"message": turn, "session_id": session}).json()
            session = d["session_id"]
        areas = [r["area"] for r in d["recommendations"]]
        ok = (d["status"] == case["status"] and set(areas) == set(case["areas"])
              and d["needs"]["agents"] == case.get("agents", d["needs"]["agents"])
              and case.get("warns", "") in " ".join(d["warnings"]).lower())
        rows.append(f"| {case['id']} | {case['name']} | {case['status']}: "
                    f"{', '.join(case['areas'])} | {d['status']}: {', '.join(areas)} | "
                    f"{'PASS' if ok else 'FAIL'} |")
Path("reports/acceptance_results.md").write_text("\n".join(rows) + "\n")
print("\n".join(rows))
