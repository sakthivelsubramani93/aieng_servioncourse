using System.Security.Cryptography;
using System.Text;
using Qdrant.Client;
using Qdrant.Client.Grpc;
using static Qdrant.Client.Grpc.Conditions;

namespace RagApi;

/// <summary>Qdrant integration (gRPC, port 6334): one collection, one point per chunk, chunk text stored as payload.</summary>
public sealed class VectorStore
{
    private readonly QdrantClient _client;
    private readonly string _collection;
    public string Mode { get; }
    public string Collection => _collection;

    public VectorStore(string host, int port, string collection)
    {
        _client = new QdrantClient(host, port);
        _collection = collection;
        Mode = $"{host}:{port}";
    }

    /// <summary>Deterministic ID: re-ingesting the same chunk overwrites it instead of duplicating it.</summary>
    public static Guid PointId(string docId, int chunkIndex) =>
        new(SHA1.HashData(Encoding.UTF8.GetBytes($"{docId}:{chunkIndex}")).AsSpan(0, 16));

    public Task<bool> ExistsAsync() => _client.CollectionExistsAsync(_collection);

    public async Task EnsureCollectionAsync(int dim)
    {
        if (await ExistsAsync())
        {
            var info = await _client.GetCollectionInfoAsync(_collection);
            var size = info.Config?.Params?.VectorsConfig?.Params?.Size;
            if (size is not null && (int)size.Value != dim)
                throw new InvalidOperationException(
                    $"Collection '{_collection}' has {size}-dim vectors but the current embedder produces {dim}. " +
                    "Use a different Rag:Collection (or delete the old one) when you switch embedding models.");
            return;
        }
        await _client.CreateCollectionAsync(_collection,
            new VectorParams { Size = (ulong)dim, Distance = Distance.Cosine });
        await _client.CreatePayloadIndexAsync(_collection, "doc_id", PayloadSchemaType.Keyword);
    }

    public async Task UpsertAsync(string docId, string filename, string contentHash, string ingestedAt,
                                  IReadOnlyList<Chunk> chunks, float[][] vectors)
    {
        var points = new List<PointStruct>();
        for (int i = 0; i < chunks.Count; i++)
        {
            var c = chunks[i];
            var p = new PointStruct { Id = PointId(docId, c.Index), Vectors = vectors[i] };
            p.Payload["doc_id"] = docId;
            p.Payload["filename"] = filename;
            p.Payload["chunk_index"] = (long)c.Index;
            p.Payload["heading"] = c.Heading;
            p.Payload["text"] = c.Text;
            p.Payload["content_hash"] = contentHash;
            p.Payload["ingested_at"] = ingestedAt;
            points.Add(p);
        }
        for (int i = 0; i < points.Count; i += 128)
            await _client.UpsertAsync(_collection, points.Skip(i).Take(128).ToList());
    }

    public async Task<List<Hit>> SearchAsync(float[] vector, int topK, float minScore, string? docId)
    {
        if (!await ExistsAsync()) return new List<Hit>();
        Filter? filter = docId is null ? null : new Filter { Must = { MatchKeyword("doc_id", docId) } };
        float? threshold = minScore > 0 ? minScore : null;

        var res = await _client.SearchAsync(_collection, vector, filter: filter, limit: (ulong)topK,
                                            payloadSelector: true, scoreThreshold: threshold);
        return res.Select(r => new Hit(
            r.Score,
            r.Payload["doc_id"].StringValue,
            r.Payload["filename"].StringValue,
            (int)r.Payload["chunk_index"].IntegerValue,
            r.Payload["heading"].StringValue,
            r.Payload["text"].StringValue)).ToList();
    }

    public async Task DeleteDocumentAsync(string docId)
    {
        if (!await ExistsAsync()) return;
        await _client.DeleteAsync(_collection, new Filter { Must = { MatchKeyword("doc_id", docId) } });
    }

    public async Task<List<DocInfo>> ListDocumentsAsync()
    {
        var docs = new Dictionary<string, (string Filename, string? At, int Count)>();
        if (!await ExistsAsync()) return new List<DocInfo>();

        PointId? offset = null;
        do
        {
            var page = await _client.ScrollAsync(_collection, limit: 256, offset: offset, payloadSelector: true);
            foreach (var p in page.Result)
            {
                var id = p.Payload["doc_id"].StringValue;
                docs.TryGetValue(id, out var cur);
                docs[id] = (p.Payload["filename"].StringValue, p.Payload["ingested_at"].StringValue, cur.Count + 1);
            }
            offset = page.NextPageOffset;
        } while (offset is not null);

        return docs.Select(kv => new DocInfo(kv.Key, kv.Value.Filename, kv.Value.At, kv.Value.Count))
                   .OrderBy(d => d.Filename).ToList();
    }

    public async Task<int> CountAsync() => await ExistsAsync() ? (int)await _client.CountAsync(_collection) : 0;
}
