namespace RagApi;

// JSON is serialised in snake_case (see Program.cs), so these match the Python API field for field.

public record Chunk(int Index, string Heading, string Text)
{
    /// <summary>Text that gets embedded: the heading is prepended so section context is not lost.</summary>
    public string EmbedText => string.IsNullOrEmpty(Heading) ? Text : $"{Heading}\n{Text}";
}

public record TextIn(string Filename, string Text);
public record SearchIn(string Query, int TopK = 5, float MinScore = 0f, string? DocId = null);
public record AskIn(string Query, int TopK = 4, float MinScore = 0.15f, string? DocId = null);

public record Hit(float Score, string DocId, string Filename, int ChunkIndex, string Heading, string Text);
public record DocInfo(string DocId, string Filename, string? IngestedAt, int Chunks);

public record Timings(double LoadClean, double Chunk, double Embed, double Upsert);
public record IngestResult(string DocId, string Filename, int Chunks, int Characters,
                           bool ReplacedExisting, string Embedder, Timings TimingsMs);
