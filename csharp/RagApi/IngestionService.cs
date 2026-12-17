using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;

namespace RagApi;

/// <summary>The ingestion pipeline: load -> clean -> chunk -> embed -> upsert into the vector database.</summary>
public sealed class IngestionService
{
    private readonly IEmbedder _embedder;
    private readonly VectorStore _store;
    private readonly int _chunkSize, _overlap;

    public IngestionService(IEmbedder embedder, VectorStore store, int chunkSize, int overlap)
        => (_embedder, _store, _chunkSize, _overlap) = (embedder, store, chunkSize, overlap);

    /// <summary>Stable per filename, so uploading 'policy.md' again UPDATES the document instead of duplicating it.</summary>
    public static string MakeDocId(string filename) =>
        "doc_" + Convert.ToHexString(SHA1.HashData(Encoding.UTF8.GetBytes(filename.Trim().ToLowerInvariant())))
                        .ToLowerInvariant()[..12];

    public Task<IngestResult> IngestBytesAsync(string filename, byte[] data)
    {
        var sw = Stopwatch.StartNew();
        var text = DocumentLoader.Load(filename, data);                       // 1. load + clean
        return IngestAsync(filename, text, Hash(data), sw);
    }

    public Task<IngestResult> IngestTextAsync(string filename, string text)
    {
        var sw = Stopwatch.StartNew();
        text = DocumentLoader.Clean(text);
        return IngestAsync(filename, text, Hash(Encoding.UTF8.GetBytes(text)), sw);
    }

    private static string Hash(byte[] data) => Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant()[..16];

    private async Task<IngestResult> IngestAsync(string filename, string text, string contentHash, Stopwatch sw)
    {
        if (string.IsNullOrWhiteSpace(text))
            throw new ArgumentException("No extractable text found in the document (is it a scanned PDF?).");
        double t1 = sw.Elapsed.TotalMilliseconds;

        var chunks = Chunker.ChunkText(text, _chunkSize, _overlap);          // 2. chunk
        if (chunks.Count == 0) throw new ArgumentException("Document produced no chunks.");
        double t2 = sw.Elapsed.TotalMilliseconds;

        var vectors = new List<float[]>();                                    // 3. embed (in batches)
        for (int i = 0; i < chunks.Count; i += 32)
            vectors.AddRange(await _embedder.EmbedDocumentsAsync(
                chunks.Skip(i).Take(32).Select(c => c.EmbedText).ToList()));
        double t3 = sw.Elapsed.TotalMilliseconds;

        var docId = MakeDocId(filename);
        await _store.EnsureCollectionAsync(vectors[0].Length);
        bool replaced = (await _store.ListDocumentsAsync()).Any(d => d.DocId == docId);
        await _store.DeleteDocumentAsync(docId);                              // 4. replace old version, then upsert
        var now = DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'+00:00'");
        await _store.UpsertAsync(docId, filename, contentHash, now, chunks, vectors.ToArray());
        double t4 = sw.Elapsed.TotalMilliseconds;

        double R(double v) => Math.Round(v, 1);
        return new IngestResult(docId, filename, chunks.Count, text.Length, replaced, _embedder.Name,
                                new Timings(R(t1), R(t2 - t1), R(t3 - t2), R(t4 - t3)));
    }
}
