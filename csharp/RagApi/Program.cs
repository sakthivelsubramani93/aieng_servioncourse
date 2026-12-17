// Day 7 - RAG ingestion & retrieval API in C# (ASP.NET Core minimal API + Qdrant).
// Same endpoints and JSON shapes as the Python/FastAPI version, so scripts/ingest_samples.py works against both.
using System.Diagnostics;
using System.Text.Json;
using RagApi;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower);

// ---- settings: appsettings.json "Rag" section, overridable with env vars such as Rag__EmbeddingProvider=ollama
var rag = builder.Configuration.GetSection("Rag");
string Get(string key, string fallback) => rag[key] ?? fallback;
var ollamaUrl = Get("OllamaUrl", "http://localhost:11434");
var embeddingProvider = Get("EmbeddingProvider", "hash").ToLowerInvariant();
var llmProvider = Get("LlmProvider", "extractive").ToLowerInvariant();
var chatModel = Get("OllamaChatModel", "llama3.2");
var embedModel = Get("OllamaEmbedModel", "nomic-embed-text");

var ollamaHttp = new HttpClient { BaseAddress = new Uri(ollamaUrl), Timeout = TimeSpan.FromMinutes(3) };
IEmbedder embedder = embeddingProvider switch
{
    "ollama" => new OllamaEmbedder(ollamaHttp, embedModel),
    "hash" => new HashEmbedder(),
    _ => throw new InvalidOperationException($"Unknown Rag:EmbeddingProvider '{embeddingProvider}' (use 'hash' or 'ollama')")
};
var store = new VectorStore(Get("QdrantHost", "localhost"), int.Parse(Get("QdrantPort", "6334")), Get("Collection", "documents_cs"));
var ingestion = new IngestionService(embedder, store, int.Parse(Get("ChunkSize", "800")), int.Parse(Get("ChunkOverlap", "100")));
var generator = new Generator(llmProvider, ollamaHttp, chatModel);

var app = builder.Build();

// ---- maps pipeline exceptions to HTTP status codes (same codes as the Python API)
static async Task<IResult> Guard(Func<Task<IResult>> action)
{
    try { return await action(); }
    catch (NotSupportedException ex) { return Results.Json(new { Detail = ex.Message }, statusCode: 415); }
    catch (ArgumentException ex) { return Results.Json(new { Detail = ex.Message }, statusCode: 422); }
    catch (InvalidOperationException ex) { return Results.Json(new { Detail = ex.Message }, statusCode: 502); }
    catch (Grpc.Core.RpcException ex) { return Results.Json(new { Detail = $"Qdrant error: {ex.Status.Detail}. Is Qdrant running on the gRPC port (6334)?" }, statusCode: 502); }
}

static object HitJson(Hit h) => new
{
    Score = Math.Round(h.Score, 4), h.DocId, h.Filename, h.ChunkIndex, h.Heading, h.Text
};

app.MapGet("/health", () => Guard(async () => Results.Json(new
{
    Status = "ok",
    VectorDb = store.Mode,
    store.Collection,
    ChunksIndexed = await store.CountAsync(),
    Embedder = embedder.Name,
    Llm = generator.Mode
})));

// ------------------------------------------------------------------ ingestion
app.MapPost("/documents", (IFormFile file) => Guard(async () =>
{
    using var ms = new MemoryStream();
    await file.CopyToAsync(ms);
    var result = await ingestion.IngestBytesAsync(file.FileName, ms.ToArray());
    return Results.Json(result, statusCode: 201);
})).DisableAntiforgery();

app.MapPost("/documents/text", (TextIn body) => Guard(async () =>
    Results.Json(await ingestion.IngestTextAsync(body.Filename, body.Text), statusCode: 201)));

app.MapGet("/documents", () => Guard(async () => Results.Json(new { Documents = await store.ListDocumentsAsync() })));

app.MapDelete("/documents/{docId}", (string docId) => Guard(async () =>
{
    if (!(await store.ListDocumentsAsync()).Any(d => d.DocId == docId))
        return Results.Json(new { Detail = $"No document with id {docId}" }, statusCode: 404);
    await store.DeleteDocumentAsync(docId);
    return Results.Json(new { Deleted = docId });
}));

// ------------------------------------------------------------------ retrieval
app.MapPost("/search", (SearchIn body) => Guard(async () =>
{
    var sw = Stopwatch.StartNew();
    var topK = Math.Clamp(body.TopK, 1, 50);
    var hits = await store.SearchAsync(await embedder.EmbedQueryAsync(body.Query), topK, body.MinScore, body.DocId);
    return Results.Json(new { body.Query, TookMs = Math.Round(sw.Elapsed.TotalMilliseconds, 1), Results = hits.Select(HitJson) });
}));

app.MapPost("/ask", (AskIn body) => Guard(async () =>
{
    var topK = Math.Clamp(body.TopK, 1, 20);
    var hits = await store.SearchAsync(await embedder.EmbedQueryAsync(body.Query), topK, body.MinScore, body.DocId);
    var (answer, mode) = await generator.AnswerAsync(body.Query, hits);
    return Results.Json(new
    {
        body.Query,
        Answer = answer,
        Mode = mode,
        Sources = hits.Select((h, i) => new { Ref = i + 1, Score = Math.Round(h.Score, 4), h.DocId, h.Filename, h.ChunkIndex, h.Heading, h.Text })
    });
}));

app.Run();
