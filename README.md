# Day 7 - RAG & Document Ingestion Pipeline (Python + C#)

A working RAG backend: upload documents, they are chunked, embedded and stored in **Qdrant**; then ask questions and get
answers with sources. Built twice with the same API contract: **Python (FastAPI)** and **C# (ASP.NET Core)**.

```
fde-day7-rag-ingestion/
├── python/            FastAPI app + tests + sample client        <- start here
├── csharp/            ASP.NET Core minimal API (see csharp/README.md)
├── notebook/          fde_day7_rag_ingestion.ipynb  -> upload to Google Colab
├── docs/              4 sample documents (.md .md .pdf .docx)
├── docker-compose.yml Qdrant server + Ollama (optional, for the full setup)
├── sample_outputs.txt Real output of the sample client (copy of python/sample_outputs.txt)
└── .env.example       every setting explained
```

## Deliverables checklist

| Deliverable | Where |
|---|---|
| Document ingestion pipeline | `python/app/pipeline.py` (+ `loaders.py`, `chunking.py`, `embeddings.py`); C#: `IngestionService.cs` |
| Retrieval API endpoints | `python/app/main.py` (`/search`, `/ask`, `/documents`...); C#: `Program.cs` |
| Sample integration with a vector database | `python/app/vectorstore.py` (Qdrant); C#: `VectorStore.cs`; client: `python/scripts/ingest_samples.py` |

## Quick start (Python, 2 minutes, no Docker, no API keys)

```bash
cd python
./run.sh                                  # Windows: run.bat   (creates a venv, installs, starts the API)
# open http://localhost:8000/docs         <- Swagger UI: upload files and try every endpoint
# in a second terminal:
python scripts/ingest_samples.py          # ingests ../docs and asks 5 questions
python tests/test_api.py                  # end-to-end tests
```
Without `QDRANT_URL`, Qdrant runs **embedded** (data in `python/qdrant_data/`), so no server is needed.

## Architecture

```
INGESTION   file ──► load & clean ──► chunk ──► embed ──► upsert into Qdrant
            .pdf       strip junk,     by heading,  text→vector   id + vector + payload
            .docx      fix hyphens     ~800 chars,  (batches      (text, filename, heading,
            .md .txt                   100 overlap   of 32)        chunk_index, content_hash)

RETRIEVAL   question ──► embed (same model!) ──► Qdrant cosine search (+ optional doc filter, min score)
                                                        │
                       /search  returns the top chunks ◄┤
                       /ask     puts them in a prompt ──┴──► LLM or extractive answer ──► answer + [1] [2] sources
```

| Concept from today | Where you can see it |
|---|---|
| Tokens / context window | `CHUNK_SIZE` and `top_k` decide how much text reaches the prompt (the context window is the budget) |
| Embeddings | `embeddings.py`: `OllamaEmbedder` (neural) and `HashEmbedder` (offline stand-in) |
| Vector database | `vectorstore.py`: collection, cosine distance, points, payload filters, scroll, delete |
| Inference | `generation.py`: Ollama / Claude / extractive |
| Ingestion pipeline | `pipeline.py`: load -> chunk -> embed -> upsert, with per-stage timings in the response |
| Idempotency | doc id = hash of filename and chunk id = uuid5(doc, index): re-uploading **replaces** instead of duplicating |

## API (identical in Python and C#)

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | status, vector DB, embedder, chunks indexed |
| POST | `/documents` | upload a file (multipart field `file`) and index it |
| POST | `/documents/text` | index raw text: `{"filename": "notes.md", "text": "..."}` |
| GET | `/documents` | list indexed documents with chunk counts |
| DELETE | `/documents/{doc_id}` | remove a document and all its chunks |
| POST | `/search` | `{"query", "top_k": 5, "min_score": 0, "doc_id": null}` -> ranked chunks with scores |
| POST | `/ask` | same inputs -> `{"answer", "mode", "sources": [...]}`; says "I don't have information" when nothing relevant is found |

```bash
curl -F "file=@docs/acme_leave_policy.md" localhost:8000/documents
curl -X POST localhost:8000/search -H "Content-Type: application/json" \
     -d '{"query":"How many days of annual leave?","top_k":3}'
curl -X POST localhost:8000/ask -H "Content-Type: application/json" \
     -d '{"query":"How many weeks of parental leave for primary caregivers?"}'
```
Errors: `415` unsupported file type, `422` empty/unreadable document, `404` unknown doc id, `502` Qdrant/Ollama/LLM unreachable (the message says what to start).

## Full setup: real Qdrant server + real embeddings (Ollama)

```bash
docker compose up -d
docker compose exec ollama ollama pull nomic-embed-text      # embeddings (768-dim)
docker compose exec ollama ollama pull llama3.2              # optional chat model for /ask

cd python
QDRANT_URL=http://localhost:6333 QDRANT_COLLECTION=documents_ollama \
EMBEDDING_PROVIDER=ollama LLM_PROVIDER=ollama \
uvicorn app.main:create_app --factory --port 8000
```
Dashboard to see your points: http://localhost:6333/dashboard. Use a **new collection name** whenever you change the embedding model (vector sizes differ; the API tells you if you forget).
`LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` uses Claude for the answer step (Python API).

## Google Colab
Upload `notebook/fde_day7_rag_ingestion.ipynb` at colab.research.google.com and choose Runtime > Run all. It is self-contained: it writes the app and sample documents, ingests them into in-memory Qdrant, searches, answers, starts the FastAPI server inside Colab and calls it over HTTP, and has experiments on chunk size and an optional Claude cell.

## C#
See `csharp/README.md`. It needs the .NET 8 SDK and a running Qdrant (`docker compose up -d qdrant`), then `dotnet run` and `python python/scripts/ingest_samples.py http://localhost:5000`.

## Known limitations (read this before judging the answers)

- **The default embedder is a stand-in.** `HashEmbedder` matches shared *words*, not *meaning*, so the whole project runs anywhere with zero setup. It is good enough for the demo questions but fails on paraphrases. In `sample_outputs.txt` the question "How many days until passwords expire?" retrieves the sick-leave chunk, while the PDF says passwords expire every 180 days. Switching to `EMBEDDING_PROVIDER=ollama` is the real fix, and a good experiment for today: run the same questions both ways.
- PDFs carry no heading markup, so PDF chunks have no `heading` field (the heading text stays inside the chunk). Scanned PDFs have no text layer and are rejected with a 422 (they need OCR).
- Retrieval is dense-only. Production systems usually add hybrid search (BM25 + vectors) and a reranker, and handle auth, upload limits and background ingestion for large files.
- The C# code was **not compiled or run** in the environment where this project was prepared (no .NET SDK was available). It mirrors the tested Python code and was reviewed against the Qdrant and ASP.NET APIs, but expect to fix a small compile error or two on first build.
