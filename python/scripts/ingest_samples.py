"""
Sample integration client: uploads every file in ../docs to a running API, then asks a few questions.
Works against BOTH the Python API (port 8000) and the C# API (port 5000), they share one contract.

    python scripts/ingest_samples.py                       # Python API
    python scripts/ingest_samples.py http://localhost:5000 # C# API
"""
import sys
from pathlib import Path

import httpx

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
DOCS = Path(__file__).resolve().parent.parent.parent / "docs"

QUESTIONS = [
    "How many days of annual leave do I get?",
    "How long must my password be?",
    "What is the hotel limit per night when travelling?",
    "What is a vector database?",
    "What is the capital of France?",          # not in the documents: should say it doesn't know
]

with httpx.Client(base_url=BASE, timeout=120) as c:
    print("health:", c.get("/health").json(), "\n")
    for f in sorted(DOCS.iterdir()):
        r = c.post("/documents", files={"file": (f.name, f.read_bytes())})
        r.raise_for_status()
        j = r.json()
        print(f"ingested {j['filename']:28} chunks={j['chunks']:<3} replaced={j['replaced_existing']}")
    print()
    for q in QUESTIONS:
        j = c.post("/ask", json={"query": q}).json()
        print(f"Q: {q}\nA: {j['answer']}   [{j['mode']}]")
        for s in j["sources"][:2]:
            print(f"   source [{s['ref']}] {s['filename']} > {s['heading'] or 'intro'} (score {s['score']})")
        print()
