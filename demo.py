"""Run the sample scenarios and write reports/demo_results.md"""
import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app

with tempfile.TemporaryDirectory() as tmp:
    client = TestClient(create_app(db_path=f"{tmp}/s.db"))
    lines = ["# Demo scenario results"]
    for scenario in json.loads(Path("data/scenarios.json").read_text()):
        lines += ["", f"## {scenario['name']}"]
        session = None
        for turn in scenario["turns"]:
            r = client.post("/v1/requirements", json={"message": turn, "session_id": session})
            d = r.json()
            session = d.get("session_id")
            lines += [f"- **Input:** {turn}", f"  - HTTP {r.status_code}, "
                      f"{d.get('status', d.get('detail'))}"]
            if d.get("recommendations"):
                lines.append("  - Areas: " + ", ".join(x["area"] for x in d["recommendations"]))
            lines += [f"  - Note: {n}" for n in d.get("questions", []) + d.get("warnings", [])]
    Path("docs/openapi.json").write_text(json.dumps(client.app.openapi(), indent=1))
Path("reports/demo_results.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
