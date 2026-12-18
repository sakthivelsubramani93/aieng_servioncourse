"""
Calls a running RAG API the way a front end would.

    uvicorn rag.api:create_app --factory --port 8000        # terminal 1
    python scripts/api_client_demo.py                       # terminal 2   (optional argument: base URL)
"""
import json
import sys

import httpx

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def show(title, obj, maxlen=1400):
    text = json.dumps(obj, indent=2)
    print(f"\n=== {title}\n{text if len(text) <= maxlen else text[:maxlen] + chr(10) + '  ...(truncated)'}")


with httpx.Client(base_url=BASE, timeout=120) as api:
    show("GET /health", api.get("/health").json())
    show("GET /sources (first 2)", {"documents": api.get("/sources").json()["documents"][:2]})

    show("POST /retrieve  (retrieval only: no LLM, shows the scores)",
         api.post("/retrieve", json={"query": "annual leave days", "top_k": 2}).json())

    ans = api.post("/ask", json={"question": "How long is customer data kept after a contract ends?"}).json()
    show("POST /ask  (answer + citations + grounding check)", ans, 3200)

    cid = next(c["chunk_id"] for c in ans["citations"] if c["cited_in_answer"])
    show(f"GET /chunks/{cid}  (the user clicks a citation and reads the full source passage)", api.get(f"/chunks/{cid}").json())

    show("POST /ask  (nothing relevant -> refuses, no LLM call)",
         api.post("/ask", json={"question": "What is the capital of France?"}).json(), 900)

    doc = b"# Pet Policy\n\n## Dogs in the office\nWell-behaved dogs are welcome in the office on Fridays. Owners must register the dog with facilities.\n"
    show("POST /ingest  (add a new document at runtime)", api.post("/ingest", files={"file": ("pet_policy.md", doc)}).json())
    show("POST /ask  (now answerable, with the new source)",
         api.post("/ask", json={"question": "Can I bring my dog to the office on Fridays?"}).json(), 1800)
    show("POST /ask with debug=true (first 600 chars of the prompt)",
         {"user_prompt": api.post("/ask", json={"question": "What equipment do new hires receive?", "debug": True}).json()["debug"]["user_prompt"][:600]})
    show("Errors are explicit", {"too short": api.post("/ask", json={"question": "hi"}).status_code,
                                 "bad file type": api.post("/ingest", files={"file": ("x.exe", b"abc")}).status_code,
                                 "unknown chunk": api.get("/chunks/nope").status_code})
