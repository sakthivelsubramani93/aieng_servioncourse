# C# version (ASP.NET Core minimal API + Qdrant)

Same endpoints and JSON as the Python API, so `python/scripts/ingest_samples.py` works against both.

## Run

1. Start Qdrant (the C# client needs a real server, there is no embedded mode):
   ```bash
   docker compose up -d qdrant        # from the project root
   ```
2. Start the API (needs the .NET 8 SDK):
   ```bash
   cd csharp/RagApi
   dotnet run                         # listens on http://localhost:5000
   ```
3. Ingest and ask (from the project root):
   ```bash
   python python/scripts/ingest_samples.py http://localhost:5000
   ```
   or use curl:
   ```bash
   curl -F "file=@docs/acme_leave_policy.md" http://localhost:5000/documents
   curl -X POST http://localhost:5000/search -H "Content-Type: application/json" \
        -d '{"query":"How many days of annual leave?","top_k":3}'
   ```

## Real embeddings with Ollama

```bash
docker compose up -d && docker compose exec ollama ollama pull nomic-embed-text
Rag__EmbeddingProvider=ollama Rag__Collection=documents_ollama dotnet run
```
Settings live in `appsettings.json` under `Rag`; any of them can be overridden with `Rag__Name` environment variables.
Use a new `Rag__Collection` when you change embedding model, because vector sizes differ.

## Code map

| File | Role |
|---|---|
| `Program.cs` | endpoints, DI wiring, error-to-HTTP-status mapping |
| `DocumentLoader.cs` | load + clean (.txt .md .csv .pdf) |
| `Chunker.cs` | heading-aware chunking with overlap |
| `Embedders.cs` | `IEmbedder`, `OllamaEmbedder`, offline `HashEmbedder` |
| `VectorStore.cs` | Qdrant gRPC: create collection, upsert, search, filter, scroll, delete |
| `IngestionService.cs` | the pipeline that ties the steps together |
| `Generator.cs` | `/ask` answer step (extractive or Ollama chat) |

## Differences from the Python version
- `.docx` is not supported (add `DocumentFormat.OpenXml` if you need it).
- `/ask` supports `extractive` and `ollama`, not `anthropic`.
- The collection defaults to `documents_cs` so the two apps can share one Qdrant server without clashing.
