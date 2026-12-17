using System.Net.Http.Json;
using System.Text;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace RagApi;

/// <summary>
/// Embeddings turn text into vectors so that similar meaning = nearby vectors.
/// OllamaEmbedder = real neural embeddings. HashEmbedder = offline "hashing trick" stand-in that matches shared
/// WORDS (not meaning); it follows the same algorithm as the Python project.
/// </summary>
public interface IEmbedder
{
    string Name { get; }
    Task<float[][]> EmbedDocumentsAsync(IReadOnlyList<string> texts);
    Task<float[]> EmbedQueryAsync(string text);
}

public sealed class HashEmbedder : IEmbedder
{
    private static readonly HashSet<string> Stop = new((
        "a an the is are was were be been to of in on for and or if it its this that these those " +
        "i you we they my your our can do does did how what when where which who whom will would should about " +
        "with from at by as not no me us there so than then also any have has had why get got please help")
        .Split(' ', StringSplitOptions.RemoveEmptyEntries));

    private readonly int _dim;
    public string Name => "hash";
    public HashEmbedder(int dim = 384) => _dim = dim;

    public static string Stem(string w)
    {
        foreach (var suf in new[] { "ing", "ed", "es", "s" })
            if (w.Length > 4 && w.EndsWith(suf, StringComparison.Ordinal)) return w[..^suf.Length];
        return w;
    }

    public static List<string> Tokenize(string text) =>
        Regex.Matches(text.ToLowerInvariant(), "[a-z0-9]+")
             .Select(m => m.Value).Where(w => !Stop.Contains(w)).Select(Stem).ToList();

    private static uint Fnv1a(string s)
    {
        uint h = 0x811C9DC5;
        foreach (var b in Encoding.UTF8.GetBytes(s)) { h ^= b; h = unchecked(h * 0x01000193); }
        return h;
    }

    private float[] Embed(string text)
    {
        var toks = Tokenize(text);
        var feats = new Dictionary<string, int>();
        foreach (var t in toks) feats[t] = feats.GetValueOrDefault(t) + 1;
        for (int i = 0; i + 1 < toks.Count; i++)                      // bigrams capture a bit of word order
        {
            var bg = toks[i] + "_" + toks[i + 1];
            feats[bg] = feats.GetValueOrDefault(bg) + 1;
        }

        var vec = new double[_dim];
        foreach (var (f, count) in feats)
        {
            uint h = Fnv1a(f);
            double w = (1.0 + Math.Log(count)) * (f.Contains('_') ? 0.5 : 1.0);
            vec[(int)(h % (uint)_dim)] += ((h >> 16) & 1) == 0 ? w : -w;
        }
        double norm = Math.Sqrt(vec.Sum(x => x * x));
        if (norm == 0) norm = 1;
        return vec.Select(x => (float)(x / norm)).ToArray();
    }

    public Task<float[][]> EmbedDocumentsAsync(IReadOnlyList<string> texts) =>
        Task.FromResult(texts.Select(Embed).ToArray());

    public Task<float[]> EmbedQueryAsync(string text) => Task.FromResult(Embed(text));
}

public sealed class OllamaEmbedder : IEmbedder
{
    private sealed record EmbedResponse([property: JsonPropertyName("embeddings")] float[][] Embeddings);

    private readonly HttpClient _http;     // BaseAddress = Ollama URL
    private readonly string _model, _docPrefix, _queryPrefix;
    public string Name => $"ollama:{_model}";

    public OllamaEmbedder(HttpClient http, string model)
    {
        _http = http;
        _model = model;
        // nomic-embed-text was trained with task prefixes; they measurably improve retrieval
        _docPrefix = model.StartsWith("nomic") ? "search_document: " : "";
        _queryPrefix = model.StartsWith("nomic") ? "search_query: " : "";
    }

    private async Task<float[][]> CallAsync(IEnumerable<string> input)
    {
        try
        {
            var resp = await _http.PostAsJsonAsync("/api/embed", new { model = _model, input = input.ToArray() });
            resp.EnsureSuccessStatusCode();
            var body = await resp.Content.ReadFromJsonAsync<EmbedResponse>();
            return body!.Embeddings;
        }
        catch (HttpRequestException ex)
        {
            throw new InvalidOperationException(
                $"Ollama embedding call failed ({ex.Message}). Is Ollama running and did you run `ollama pull {_model}`?", ex);
        }
    }

    public Task<float[][]> EmbedDocumentsAsync(IReadOnlyList<string> texts) =>
        CallAsync(texts.Select(t => _docPrefix + t));

    public async Task<float[]> EmbedQueryAsync(string text) =>
        (await CallAsync(new[] { _queryPrefix + text }))[0];
}
