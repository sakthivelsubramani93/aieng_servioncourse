"""
FastAPI service: ingestion + retrieval endpoints on top of Qdrant.

Run:  uvicorn app.main:create_app --factory --reload      then open http://localhost:8000/docs
"""
import time

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .config import Settings, get_settings
from .embeddings import build_embedder
from .generation import Generator
from .loaders import UnsupportedFileType
from .pipeline import IngestionPipeline
from .vectorstore import VectorStore


class TextIn(BaseModel):
    filename: str = Field(examples=["notes.md"])
    text: str


class SearchIn(BaseModel):
    query: str
    top_k: int = Field(5, ge=1, le=50)
    min_score: float = Field(0.0, ge=0.0, le=1.0, description="drop hits scoring below this")
    doc_id: str | None = Field(None, description="restrict the search to one document")


class AskIn(SearchIn):
    top_k: int = Field(4, ge=1, le=20)
    min_score: float = Field(0.15, ge=0.0, le=1.0)


def _hit(h) -> dict:
    p = h.payload
    return {"score": round(h.score, 4), "doc_id": p["doc_id"], "filename": p["filename"],
            "chunk_index": p["chunk_index"], "heading": p["heading"], "text": p["text"]}


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or get_settings()
    embedder, store = build_embedder(s), VectorStore(s)
    pipeline, generator = IngestionPipeline(s, embedder, store), Generator(s)
    app = FastAPI(title="Day 7 - RAG ingestion & retrieval API", version="1.0.0")

    @app.get("/health")
    def health():
        return {"status": "ok", "vector_db": store.mode, "collection": s.collection, "chunks_indexed": store.count(),
                "embedder": embedder.name, "llm": generator.mode}

    # ------------------------------------------------------------------ ingestion
    @app.post("/documents", status_code=201, summary="Upload a file (.txt .md .pdf .docx .csv) and index it")
    async def upload(file: UploadFile = File(...)):
        data = await file.read()
        if len(data) > s.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"File larger than {s.max_upload_mb} MB")
        try:
            return pipeline.ingest_bytes(file.filename or "upload", data)
        except UnsupportedFileType as ex:
            raise HTTPException(415, str(ex))
        except ValueError as ex:
            raise HTTPException(422, str(ex))
        except RuntimeError as ex:
            raise HTTPException(502, str(ex))

    @app.post("/documents/text", status_code=201, summary="Index raw text")
    def upload_text(body: TextIn):
        try:
            return pipeline.ingest_text(body.filename, body.text)
        except ValueError as ex:
            raise HTTPException(422, str(ex))
        except RuntimeError as ex:
            raise HTTPException(502, str(ex))

    @app.get("/documents", summary="List indexed documents")
    def list_documents():
        return {"documents": store.list_documents()}

    @app.delete("/documents/{doc_id}", summary="Remove a document and all its chunks")
    def delete_document(doc_id: str):
        if not any(d["doc_id"] == doc_id for d in store.list_documents()):
            raise HTTPException(404, f"No document with id {doc_id}")
        store.delete_document(doc_id)
        return {"deleted": doc_id}

    # ------------------------------------------------------------------ retrieval
    @app.post("/search", summary="Semantic search: return the most relevant chunks")
    def search(body: SearchIn):
        t0 = time.perf_counter()
        try:
            hits = store.search(embedder.embed_query(body.query), body.top_k, body.min_score, body.doc_id)
        except RuntimeError as ex:
            raise HTTPException(502, str(ex))
        return {"query": body.query, "took_ms": round((time.perf_counter() - t0) * 1000, 1),
                "results": [_hit(h) for h in hits]}

    @app.post("/ask", summary="RAG: retrieve chunks, then answer from them with sources")
    def ask(body: AskIn):
        try:
            hits = store.search(embedder.embed_query(body.query), body.top_k, body.min_score, body.doc_id)
            answer, mode = generator.answer(body.query, hits)
        except RuntimeError as ex:
            raise HTTPException(502, str(ex))
        return {"query": body.query, "answer": answer, "mode": mode,
                "sources": [{"ref": i, **_hit(h)} for i, h in enumerate(hits, 1)]}

    return app
