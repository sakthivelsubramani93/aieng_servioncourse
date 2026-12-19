"""
FastAPI service: the RAG endpoint (v1).

  uvicorn rag.api:create_app --factory --port 8000      then open http://localhost:8000/docs
"""
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import build_pipeline
from .config import Settings, get_settings
from .generator import GenerationError
from .index import fingerprint
from .loaders import UnsupportedFileType, doc_id_for
from .pipeline import VERSION, RAGPipeline
from .ui import PAGE

Mode = Literal["vector", "keyword", "hybrid"]


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000, examples=["How many days of annual leave do full-time employees get?"])
    top_k: int | None = Field(None, ge=1, le=10, description="max chunks allowed into the prompt (default from settings)")
    mode: Mode = Field("hybrid", description="retrieval mode: vector | keyword | hybrid")
    files: list[str] | None = Field(None, description="restrict retrieval to these file names")
    filters: dict[str, str | list[str]] | None = Field(
        None, description='metadata filters, e.g. {"doc_type": "faq"}, {"department": ["hr","it"]}, {"updated_after": "2026-01-01"}')
    fallback: bool = Field(True, description="allow fallbacks (query expansion, strict retry, extractive answer)")
    debug: bool = Field(False, description="include the exact prompt sent to the model and every retrieved hit")


class RetrieveIn(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(5, ge=1, le=20)
    mode: Mode = "hybrid"
    files: list[str] | None = None
    filters: dict[str, str | list[str]] | None = None


def create_app(settings: Settings | None = None, pipeline: RAGPipeline | None = None) -> FastAPI:
    s = settings or get_settings()
    rag = pipeline or build_pipeline(s)
    app = FastAPI(title="RAG API v1 (retrieve, filter, ground, cite, refuse)", version=VERSION)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home():
        return PAGE

    @app.get("/filters", summary="Which metadata values can be used in `filters`")
    def filters():
        return {**rag.index.metadata_values(), "date_filters": ["updated_after", "updated_before"]}

    @app.get("/health")
    def health():
        return {"status": "ok", "version": VERSION, "chunk_strategy": rag.index.strategy, "fallbacks": rag.enable_fallbacks, "embedder": rag.embedder.name, "llm": rag.generator.provider,
                "documents": len(rag.index.documents()), "chunks": len(rag.index.chunks)}

    @app.get("/sources", summary="List the documents in the knowledge base")
    def sources():
        return {"documents": rag.index.documents()}

    @app.get("/chunks/{chunk_id}", summary="Open the full source passage behind a citation (so users can verify it)")
    def chunk(chunk_id: str):
        c = rag.index.get_chunk(chunk_id)
        if not c:
            raise HTTPException(404, f"No chunk with id {chunk_id}")
        same = [x for x in rag.index.chunks if x.doc_id == c.doc_id]
        prev_c = next((x for x in same if x.position == c.position - 1), None)
        next_c = next((x for x in same if x.position == c.position + 1), None)
        return {**c.to_dict(), "previous_chunk_id": prev_c.chunk_id if prev_c else None,
                "next_chunk_id": next_c.chunk_id if next_c else None}

    @app.post("/ingest", status_code=201, summary="Upload a document (.md .txt .pdf .docx) into the knowledge base")
    async def ingest(file: UploadFile = File(...), doc_type: str | None = Form(None), department: str | None = Form(None),
                     audience: str | None = Form(None), updated: str | None = Form(None, description="ISO date, e.g. 2026-12-01")):
        name = file.filename or "upload"
        meta = {k: v for k, v in (("doc_type", doc_type), ("department", department), ("audience", audience), ("updated", updated)) if v}
        try:
            chunks = rag.index.add_document(name, await file.read(), meta)
        except UnsupportedFileType as ex:
            raise HTTPException(415, str(ex))
        except ValueError as ex:
            raise HTTPException(422, str(ex))
        rag.index.save(s.index_dir, fingerprint(s.kb_dir, rag.embedder.name, s.chunk_size, s.chunk_overlap, s.chunk_strategy))
        return {"doc_id": doc_id_for(name), "filename": name, "chunks": len(chunks),
                "pages": sorted({c.page for c in chunks if c.page})}

    @app.delete("/sources/{doc_id}", summary="Remove a document from the knowledge base")
    def delete_source(doc_id: str):
        if rag.index.remove_document(doc_id) == 0:
            raise HTTPException(404, f"No document with id {doc_id}")
        rag.index.save(s.index_dir, fingerprint(s.kb_dir, rag.embedder.name, s.chunk_size, s.chunk_overlap, s.chunk_strategy))
        return {"deleted": doc_id}

    @app.post("/retrieve", summary="Retrieval only: the ranked chunks and the scores behind them (no LLM call)")
    def retrieve(body: RetrieveIn):
        try:
            return rag.retrieve(body.query, body.top_k, body.mode, body.files, body.filters)
        except ValueError as ex:
            raise HTTPException(422, str(ex))

    @app.post("/ask", summary="Full RAG: retrieve, assemble context, generate a grounded answer with citations")
    def ask(body: AskIn):
        try:
            return rag.ask(body.question, top_k=body.top_k, mode=body.mode, files=body.files, where=body.filters,
                           fallback=body.fallback, debug=body.debug)
        except ValueError as ex:                               # unknown filter key
            raise HTTPException(422, str(ex))
        except GenerationError as ex:
            raise HTTPException(502, str(ex))

    return app
