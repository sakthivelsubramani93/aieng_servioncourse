"""
End-to-end test of the API with an in-memory Qdrant. Run:  python tests/test_api.py   (or: pytest)
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QDRANT_PATH", ":memory:")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.chunking import chunk_text  # noqa: E402
from app.main import create_app  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent.parent / "docs"


def make_client():
    return TestClient(create_app())


def test_chunking_keeps_headings_and_overlap():
    text = "# Title\n\n## A\n" + " ".join(f"Sentence number {i} talks about apples." for i in range(60)) + "\n\n## B\nShort body for section B."
    chunks = chunk_text(text, size=300, overlap=60)
    assert {c.heading for c in chunks} == {"A", "B"}
    a = [c for c in chunks if c.heading == "A"]
    assert len(a) > 3 and all(len(c.text) < 300 + 60 + 50 for c in a)
    assert a[1].text.split()[0] in a[0].text           # overlap carried over from the previous chunk


def test_full_flow():
    c = make_client()
    assert c.get("/health").json()["chunks_indexed"] == 0

    # ingest all four file types
    for f in sorted(DOCS.iterdir()):
        r = c.post("/documents", files={"file": (f.name, f.read_bytes())})
        assert r.status_code == 201, (f.name, r.text)
        assert r.json()["chunks"] >= 2, r.json()
    docs = c.get("/documents").json()["documents"]
    assert [d["filename"] for d in docs] == ["acme_expense_policy.docx", "acme_it_security.pdf", "acme_leave_policy.md", "rag_overview.md"]

    # re-uploading replaces instead of duplicating
    before = c.get("/health").json()["chunks_indexed"]
    again = c.post("/documents", files={"file": ("acme_leave_policy.md", (DOCS / "acme_leave_policy.md").read_bytes())}).json()
    assert again["replaced_existing"] is True
    assert c.get("/health").json()["chunks_indexed"] == before

    # retrieval returns the right document for each question
    cases = {
        "How many days of annual leave do I get?": "acme_leave_policy.md",
        "How long must my password be?": "acme_it_security.pdf",
        "What is the hotel limit per night when travelling?": "acme_expense_policy.docx",
        "What is a vector database?": "rag_overview.md",
        "How many weeks of parental leave for primary caregivers?": "acme_leave_policy.md",
    }
    for q, expected in cases.items():
        res = c.post("/search", json={"query": q, "top_k": 3}).json()["results"]
        assert res and res[0]["filename"] == expected, (q, [(r["filename"], r["score"]) for r in res])

    # /ask answers with sources, and says "I don't know" when nothing matches
    a = c.post("/ask", json={"query": "How many days of annual leave do I get?"}).json()
    assert "24" in a["answer"] and a["sources"][0]["filename"] == "acme_leave_policy.md"
    miss = c.post("/ask", json={"query": "What is the capital of France?"}).json()
    assert miss["mode"] == "no-context" and miss["sources"] == []

    # filter by document, bad input, delete
    only = c.post("/search", json={"query": "leave", "doc_id": docs[0]["doc_id"], "top_k": 10}).json()["results"]
    assert {r["doc_id"] for r in only} == {docs[0]["doc_id"]}
    assert c.post("/documents", files={"file": ("x.exe", b"abc")}).status_code == 415
    assert c.post("/documents/text", json={"filename": "e.txt", "text": "   "}).status_code == 422
    assert c.delete(f"/documents/{docs[0]['doc_id']}").status_code == 200
    assert c.delete(f"/documents/{docs[0]['doc_id']}").status_code == 404
    assert len(c.get("/documents").json()["documents"]) == 3


if __name__ == "__main__":
    test_chunking_keeps_headings_and_overlap()
    test_full_flow()
    print("ALL TESTS PASSED")
